"""Channel-agnostic report parsing and deterministic analysis."""

from __future__ import annotations

import csv
import io
import itertools
import re
from zipfile import BadZipFile
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Iterable

from openpyxl import load_workbook


BUCKETS = ("current", "1_30", "31_60", "61_90", "over_90")
BUCKET_LABELS = {
    "current": "Current",
    "1_30": "1–30 days",
    "31_60": "31–60 days",
    "61_90": "61–90 days",
    "over_90": "Over 90 days",
}
RISK_WEIGHTS = {
    "current": Decimal("0"),
    "1_30": Decimal("0.25"),
    "31_60": Decimal("0.50"),
    "61_90": Decimal("0.75"),
    "over_90": Decimal("1"),
}
ALIASES = {
    "ledger_name": {
        "ledger", "ledger name", "customer", "customer name", "account",
        "account name", "party", "party name", "name",
    },
    "party_name": {"group", "customer group", "business", "business name"},
    "total": {
        "total", "total outstanding", "outstanding", "balance", "closing balance",
        "pending", "amount due",
    },
    "debit": {"debit", "debit balance", "dr"},
    "credit": {"credit", "credit balance", "cr"},
    "current": {"current", "not due", "not overdue", "0 days", "current amount"},
    "1_30": {"1 30", "1 to 30", "1-30", "1 30 days", "0 30", "0-30", "0 30 days", "up to 30 days"},
    "31_60": {"31 60", "31 to 60", "31-60", "30 60", "30-60", "31 60 days"},
    "61_90": {"61 90", "61 to 90", "61-90", "60 90", "60-90", "61 90 days"},
    "over_90": {
        "over 90", "over 90 days", "90+", "90 plus", "above 90", "above 90 days", "greater than 90",
        ">90", "91 and above",
    },
}


@dataclass(frozen=True)
class Ledger:
    ledger_name: str
    party_name: str
    total: Decimal
    current: Decimal
    days_1_30: Decimal
    days_31_60: Decimal
    days_61_90: Decimal
    over_90: Decimal
    ageing_available: bool = True

    def as_json(self) -> dict:
        return {
            "ledger_name": self.ledger_name,
            "party_name": self.party_name,
            "total": float(self.total),
            "ageing_available": self.ageing_available,
            "buckets": {
                "current": float(self.current),
                "1_30": float(self.days_1_30),
                "31_60": float(self.days_31_60),
                "61_90": float(self.days_61_90),
                "over_90": float(self.over_90),
            },
        }

    @classmethod
    def from_json(cls, row: dict) -> "Ledger":
        buckets = row["buckets"]
        return cls(
            ledger_name=row["ledger_name"],
            party_name=row.get("party_name", ""),
            total=Decimal(str(row["total"])),
            current=Decimal(str(buckets["current"])),
            days_1_30=Decimal(str(buckets["1_30"])),
            days_31_60=Decimal(str(buckets["31_60"])),
            days_61_90=Decimal(str(buckets["61_90"])),
            over_90=Decimal(str(buckets["over_90"])),
            ageing_available=row.get("ageing_available", True),
        )

    def bucket_values(self) -> dict[str, Decimal]:
        return {
            "current": self.current,
            "1_30": self.days_1_30,
            "31_60": self.days_31_60,
            "61_90": self.days_61_90,
            "over_90": self.over_90,
        }


def _normalise_header(value: object) -> str:
    text = str(value or "").strip().lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _parse_amount(value: object, row_number: int, column: str) -> Decimal:
    if value is None or str(value).strip() == "":
        return Decimal("0")
    if isinstance(value, (int, float, Decimal)):
        text = str(value)
    else:
        text = str(value).strip().replace(",", "").replace("₹", "").replace("Rs.", "").replace("Rs", "").strip()
    is_negative = text.startswith("(") and text.endswith(")")
    if is_negative:
        text = text[1:-1].strip()
    text = re.sub(r"\s*(?:dr|cr)\s*$", "", text, flags=re.IGNORECASE).strip()
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Row {row_number}: {column} must be a number, got {value!r}.") from exc
    if not amount.is_finite():
        raise ValueError(f"Row {row_number}: {column} must be a finite number.")
    return -amount if is_negative else amount


def _column_map(headers: Iterable[object]) -> dict[str, int]:
    normalized = [_normalise_header(item) for item in headers]
    mapping: dict[str, int] = {}
    for field, names in ALIASES.items():
        for index, header in enumerate(normalized):
            if header in names:
                mapping[field] = index
                break
    if "ledger_name" not in mapping:
        raise ValueError("Could not find a customer or ledger name column. Use a header such as 'Ledger Name'.")
    if (
        "total" not in mapping
        and not any(bucket in mapping for bucket in BUCKETS)
        and not {"debit", "credit"}.issubset(mapping)
    ):
        raise ValueError("Could not find an outstanding amount column. Include a total or ageing bucket amounts.")
    return mapping


def _reject_stock_report_from_receivables_import(headers: Iterable[object]) -> None:
    normalized = {_normalise_header(item) for item in headers}
    has_movement_type = bool(normalized & {"movement type", "type", "action"})
    has_date = bool(normalized & {"date", "movement date", "transaction date"})
    has_quantity = bool(normalized & {"quantity", "qty"})
    if has_movement_type and has_date and has_quantity:
        raise ValueError(
            "This looks like a stock movement file. Import it from Stock movements → Import movements, "
            "not the receivables Import report."
        )


def _read_rows(
    headers: Iterable[object],
    rows: Iterable[Iterable[object]],
    account_type: str = "debtor",
) -> list[Ledger]:
    header_values = list(headers)
    mapping = _column_map(header_values)
    bucket_fields = {bucket: bucket for bucket in BUCKETS}
    ageing_available = any(bucket in mapping for bucket in BUCKETS)
    result: list[Ledger] = []
    for row_number, row_data in enumerate(rows, start=2):
        row = list(row_data)
        def cell(field: str):
            index = mapping.get(field)
            return row[index] if index is not None and index < len(row) else None

        name = str(cell("ledger_name") or "").strip()
        if not name:
            continue
        normalized_name = _normalise_header(name)
        if normalized_name in {"total", "grand total", "net total"}:
            continue
        if normalized_name in ALIASES["ledger_name"]:
            continue
        bucket_values = {
            bucket: _parse_amount(cell(bucket_fields[bucket]), row_number, BUCKET_LABELS[bucket])
            for bucket in BUCKETS
        }
        provided_buckets = any(
            mapping.get(bucket) is not None and cell(bucket) not in (None, "")
            for bucket in BUCKETS
        )
        bucket_total = sum(bucket_values.values(), Decimal("0"))
        if mapping.get("total") is not None:
            total = _parse_amount(cell("total"), row_number, "Total outstanding")
        elif {"debit", "credit"}.issubset(mapping):
            debit = _parse_amount(cell("debit"), row_number, "Debit")
            credit = _parse_amount(cell("credit"), row_number, "Credit")
            total = credit - debit if account_type == "creditor" else debit - credit
        else:
            total = bucket_total
        if ageing_available and abs(bucket_total - total) > Decimal("0.01"):
            raise ValueError(
                f"Row {row_number}: ageing buckets total {bucket_total} does not match "
                f"outstanding {total}. Check the export before importing."
            )
        party = str(cell("party_name") or "").strip()
        result.append(
            Ledger(
                ledger_name=name,
                party_name=party or name,
                total=total,
                current=bucket_values["current"],
                days_1_30=bucket_values["1_30"],
                days_31_60=bucket_values["31_60"],
                days_61_90=bucket_values["61_90"],
                over_90=bucket_values["over_90"],
                ageing_available=ageing_available,
            )
        )
    if not result:
        raise ValueError("No customer rows found in the uploaded file.")
    names = [row.ledger_name.casefold() for row in result]
    if len(names) != len(set(names)):
        raise ValueError("The file contains duplicate ledger names. Combine duplicate rows before importing.")
    return result


def _header_data_score(rows: list[tuple], header_index: int) -> tuple[int, int] | None:
    try:
        mapping = _column_map(rows[header_index])
    except ValueError:
        return None

    amount_fields = [field for field in ("total", "debit", "credit", *BUCKETS) if field in mapping]
    valid_rows = 0
    for row_number, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        name_index = mapping["ledger_name"]
        name = str(row[name_index] or "").strip() if name_index < len(row) else ""
        if not name or _normalise_header(name) in {"total", "grand total", "net total"}:
            continue
        numeric_cells = 0
        for field in amount_fields:
            index = mapping[field]
            value = row[index] if index < len(row) else None
            if value in (None, ""):
                continue
            try:
                _parse_amount(value, row_number, field)
            except ValueError:
                continue
            numeric_cells += 1
        if numeric_cells:
            valid_rows += 1
    return valid_rows, len(mapping)


def _parse_tally_group_outstandings(rows: list[tuple], account_type: str) -> list[Ledger] | None:
    normalized_rows = [
        [_normalise_header(value) for value in row]
        for row in rows
    ]
    header_index = next(
        (
            index for index, row in enumerate(normalized_rows[:-1])
            if "pending bills" in row
            and any("90" in value for value in row)
            and "on account" in row
        ),
        None,
    )
    if header_index is None:
        return None
    amount_headers = normalized_rows[header_index + 1]
    if len(amount_headers) < 13 or amount_headers[0] not in {"", "particulars"}:
        return None
    pairs = []
    for column in range(1, 13, 2):
        if amount_headers[column] not in {"debit", "dr"} or amount_headers[column + 1] not in {"credit", "cr"}:
            return None
        pairs.append((column, column + 1))

    def net(row: tuple, pair: tuple[int, int], row_number: int) -> Decimal:
        debit_index, credit_index = pair
        debit = _parse_amount(row[debit_index] if debit_index < len(row) else None, row_number, "Debit")
        credit = _parse_amount(row[credit_index] if credit_index < len(row) else None, row_number, "Credit")
        return credit - debit if account_type == "creditor" else debit - credit

    result = []
    for row_number, row in enumerate(rows[header_index + 2 :], start=header_index + 3):
        name = str(row[0] or "").strip() if row else ""
        if not name or _normalise_header(name) in {"total", "grand total", "net total"}:
            continue
        balances = [net(row, pair, row_number) for pair in pairs]
        total = balances[0]
        buckets = {
            "current": balances[1] + balances[5],
            "1_30": Decimal("0"),
            "31_60": balances[2],
            "61_90": balances[3],
            "over_90": balances[4],
        }
        if abs(sum(buckets.values(), Decimal("0")) - total) > Decimal("0.01"):
            raise ValueError(
                f"Row {row_number}: Tally ageing buckets do not reconcile to the pending-bills balance."
            )
        result.append(Ledger(
            ledger_name=name,
            party_name=name,
            total=total,
            current=buckets["current"],
            days_1_30=buckets["1_30"],
            days_31_60=buckets["31_60"],
            days_61_90=buckets["61_90"],
            over_90=buckets["over_90"],
            ageing_available=True,
        ))
    if not result:
        raise ValueError("No customer rows found in the Tally Group Outstandings report.")
    names = [row.ledger_name.casefold() for row in result]
    if len(names) != len(set(names)):
        raise ValueError("The Tally report contains duplicate ledger names.")
    return result


def parse_upload(filename: str, content: bytes, account_type: str = "debtor") -> list[Ledger]:
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension == "csv":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("CSV files must use UTF-8 encoding.") from exc
        sample = text[:4096]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(io.StringIO(text), dialect)
        try:
            headers = next(reader)
        except StopIteration as exc:
            raise ValueError("The uploaded CSV is empty.") from exc
        _reject_stock_report_from_receivables_import(headers)
        return _read_rows(headers, reader)
    if extension in {"xlsx", "xlsm"}:
        try:
            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except (OSError, ValueError, BadZipFile) as exc:
            raise ValueError("The Excel workbook could not be opened. Check that it is a valid .xlsx file.") from exc
        try:
            sheet = workbook.active
            rows = list(sheet.iter_rows(values_only=True))
            tally_rows = _parse_tally_group_outstandings(rows, account_type)
            if tally_rows is not None:
                return tally_rows
            values = iter(rows)
            prefix = list(itertools.islice(values, 30))
            for index in range(1, len(prefix)):
                previous_row = prefix[index - 1]
                header_row = prefix[index]
                previous_text = {_normalise_header(value) for value in previous_row if value is not None}
                if "pending bills" not in previous_text:
                    continue
                normalized = [_normalise_header(value) for value in header_row]
                debit_column = next((i for i, value in enumerate(normalized) if value in ALIASES["debit"]), None)
                credit_column = next((i for i, value in enumerate(normalized) if value in ALIASES["credit"]), None)
                if debit_column is None or credit_column is None or _normalise_header(header_row[0]):
                    continue
                synthetic_headers = list(header_row)
                synthetic_headers[0] = "Ledger Name"
                return _read_rows(synthetic_headers, itertools.chain(prefix[index + 1 :], values), account_type)
            candidates = [
                (score, index)
                for index in range(min(len(rows), 50))
                if (score := _header_data_score(rows, index)) is not None and score[0] > 0
            ]
            if not candidates:
                raise ValueError(
                    "Could not find a report header followed by ledger rows with numeric balances. "
                    "Check that the workbook contains a ledger-name and amount column."
                )
            _, header_index = max(candidates, key=lambda candidate: (candidate[0], -candidate[1]))
            headers = rows[header_index]
            _reject_stock_report_from_receivables_import(headers)
            return _read_rows(headers, rows[header_index + 1 :], account_type)
        finally:
            workbook.close()
    raise ValueError("Unsupported file type. Upload a .csv, .xlsx, or .xlsm file.")


def parse_financial_statement_upload(filename: str, content: bytes, report_type: str) -> dict:
    if report_type not in {"balance_sheet", "profit_loss"}:
        raise ValueError("Unsupported financial statement type.")
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in {"xlsx", "xlsm"}:
        raise ValueError("Financial statements must be uploaded as an Excel .xlsx or .xlsm workbook.")
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except (OSError, ValueError, BadZipFile) as exc:
        raise ValueError("The Excel workbook could not be opened. Check that it is a valid .xlsx file.") from exc
    try:
        rows = list(workbook.active.iter_rows(values_only=True))
    finally:
        workbook.close()

    title_terms = ("balance sheet",) if report_type == "balance_sheet" else ("profit & loss", "profit and loss")
    title = next(
        (
            str(value).strip()
            for row in rows[:20]
            for value in row
            if isinstance(value, str) and any(term in value.casefold() for term in title_terms)
        ),
        None,
    )
    if title is None:
        expected = "Balance Sheet" if report_type == "balance_sheet" else "Profit & Loss"
        raise ValueError(f"Could not find a Tally {expected} report in this workbook.")
    period = next(
        (
            str(value).strip()
            for row in rows[:20]
            for value in row
            if isinstance(value, str)
            and re.search(r"\d{1,2}[-/][A-Za-z]{3}[-/]\d{2,4}\s+to\s+\d{1,2}[-/][A-Za-z]{3}[-/]\d{2,4}", value)
        ),
        "",
    )

    items: list[dict] = []
    metrics: dict[str, float | None] = {}
    if report_type == "balance_sheet":
        section_header = next(
            (
                index
                for index, row in enumerate(rows)
                if any(_normalise_header(value) == "liabilities" for value in row)
                and any(_normalise_header(value) == "assets" for value in row)
            ),
            None,
        )
        if section_header is None:
            raise ValueError("Could not find the Liabilities and Assets columns in this Balance Sheet.")
        header = rows[section_header]
        liabilities_column = next(i for i, value in enumerate(header) if _normalise_header(value) == "liabilities")
        assets_column = next(i for i, value in enumerate(header) if _normalise_header(value) == "assets")
        sections = (
            ("liabilities", liabilities_column),
            ("assets", assets_column),
        )
        for row_number, row in enumerate(rows[section_header + 1 :], start=section_header + 2):
            for section, label_index in sections:
                detail_index = label_index + 1
                total_index = label_index + 2
                label = str(row[label_index]).strip() if len(row) > label_index and row[label_index] is not None else ""
                normalized = _normalise_header(label)
                if not label:
                    continue
                detail_cell = row[detail_index] if len(row) > detail_index else None
                total_cell = row[total_index] if len(row) > total_index else None
                amount_cell = total_cell if total_cell not in (None, "") else detail_cell
                if amount_cell in (None, ""):
                    continue
                amount = _parse_amount(amount_cell, row_number, label)
                if normalized in {"current assets", "current liabilities"}:
                    metrics[normalized.replace(" ", "_")] = float(amount)
                if normalized == "total":
                    metrics[f"total_{section}"] = float(amount)
                if amount == 0:
                    continue
                items.append({"section": section, "name": label, "amount": float(amount)})
        current_assets = metrics.get("current_assets")
        current_liabilities = metrics.get("current_liabilities")
        metrics["current_ratio"] = (
            round(current_assets / current_liabilities, 4)
            if current_assets is not None and current_liabilities not in (None, 0)
            else None
        )
        metrics["working_capital"] = (
            round(current_assets - current_liabilities, 2)
            if current_assets is not None and current_liabilities is not None
            else None
        )
    else:
        particulars_header = next(
            (
                index
                for index, row in enumerate(rows)
                if sum(_normalise_header(value) == "particulars" for value in row) >= 2
            ),
            None,
        )
        if particulars_header is None:
            raise ValueError("Could not find both Particulars columns in this Profit & Loss report.")
        particulars_columns = [
            i for i, value in enumerate(rows[particulars_header])
            if _normalise_header(value) == "particulars"
        ][:2]
        for row_number, row in enumerate(rows[particulars_header + 1 :], start=particulars_header + 2):
            for section, label_index in zip(("expenses", "income"), particulars_columns):
                detail_index = label_index + 1
                total_index = label_index + 2
                label = str(row[label_index]).strip() if len(row) > label_index and row[label_index] is not None else ""
                if not label:
                    continue
                detail_cell = row[detail_index] if len(row) > detail_index else None
                total_cell = row[total_index] if len(row) > total_index else None
                amount_cell = total_cell if total_cell not in (None, "") else detail_cell
                if amount_cell in (None, ""):
                    continue
                amount = _parse_amount(amount_cell, row_number, label)
                normalized = _normalise_header(label)
                if normalized == "sales accounts":
                    metrics["sales"] = float(amount)
                if normalized in {"gross profit c o", "gross profit b f"}:
                    metrics["gross_profit"] = float(amount)
                if normalized in {"net profit", "net loss", "nett profit", "nett loss"}:
                    metrics["net_profit"] = float(-amount if normalized in {"net loss", "nett loss"} else amount)
                if amount == 0:
                    continue
                items.append({"section": section, "name": label, "amount": float(amount)})
        sales = metrics.get("sales")
        gross_profit = metrics.get("gross_profit")
        net_profit = metrics.get("net_profit")
        metrics["gross_margin_pct"] = (
            round(gross_profit / sales * 100, 4) if sales not in (None, 0) and gross_profit is not None else None
        )
        metrics["net_margin_pct"] = (
            round(net_profit / sales * 100, 4) if sales not in (None, 0) and net_profit is not None else None
        )

    if not items:
        raise ValueError("No financial statement rows could be read from this workbook.")
    return {
        "report_type": report_type,
        "report_title": title,
        "report_period": period,
        "items": items,
        "metrics": metrics,
    }


def analyse(ledgers: list[Ledger], group_overrides: dict[str, str] | None = None) -> dict:
    overrides = group_overrides or {}
    ageing_available = all(ledger.ageing_available for ledger in ledgers)
    grouped: dict[str, dict] = {}
    bucket_totals = {bucket: Decimal("0") for bucket in BUCKETS}
    total_receivables = sum((max(row.total, Decimal("0")) for row in ledgers), Decimal("0"))
    for ledger in ledgers:
        party = overrides.get(ledger.ledger_name, "").strip() or ledger.party_name or ledger.ledger_name
        group = grouped.setdefault(party, {"party_name": party, "total": Decimal("0"), "ledgers": 0, "risk_numerator": Decimal("0")})
        group["total"] += ledger.total
        group["ledgers"] += 1
        for bucket, amount in ledger.bucket_values().items():
            bucket_totals[bucket] += amount
        risk_numerator = sum(
            (max(amount, Decimal("0")) * RISK_WEIGHTS[bucket] for bucket, amount in ledger.bucket_values().items()),
            Decimal("0"),
        )
        group["risk_numerator"] += risk_numerator

    customers = []
    for group in grouped.values():
        total = group["total"]
        concentration = float(max(total, Decimal("0")) / total_receivables * 100) if total_receivables > 0 else 0.0
        score = (float(group["risk_numerator"] / total * 100) if total > 0 else 0.0) if ageing_available else None
        customers.append({
            "party_name": group["party_name"],
            "total": float(total),
            "ledgers": group["ledgers"],
            "concentration_pct": round(concentration, 2),
            "risk_score": round(min(score, 100.0), 1) if score is not None else None,
        })
    ledger_rows = []
    anomalies = []
    for ledger in ledgers:
        party = overrides.get(ledger.ledger_name, "").strip() or ledger.party_name or ledger.ledger_name
        values = ledger.bucket_values()
        risk_numerator = sum(
            (max(amount, Decimal("0")) * RISK_WEIGHTS[bucket] for bucket, amount in values.items()),
            Decimal("0"),
        )
        score = (float(risk_numerator / ledger.total * 100) if ledger.total > 0 else 0.0) if ageing_available else None
        row = ledger.as_json()
        row.update({
            "party_name": party,
            "risk_score": round(min(score, 100.0), 1) if score is not None else None,
            "overdue": float(sum((values[bucket] for bucket in BUCKETS[1:]), Decimal("0"))) if ageing_available else None,
        })
        ledger_rows.append(row)
        if (
            ageing_available
            and "cash" in ledger.ledger_name.casefold()
            and row["overdue"] is not None
            and row["overdue"] > 0
        ):
            anomalies.append({
                "ledger_name": ledger.ledger_name,
                "message": "Cash ledger has an aged balance",
                "overdue": row["overdue"],
            })

    ledger_rows.sort(key=lambda row: (
        -(row["risk_score"] or 0),
        -row["total"],
        row["ledger_name"].casefold(),
    ))
    customers.sort(key=lambda row: (-row["concentration_pct"], row["party_name"].casefold()))
    risk_priority = sorted(ledger_rows, key=lambda row: (
        -(row["risk_score"] or 0),
        -(row["overdue"] or 0),
        row["ledger_name"].casefold(),
    ))
    return {
        "summary": {
            "total_receivables": float(total_receivables),
            "customer_count": len(customers),
            "ledger_count": len(ledgers),
            "over_90_total": float(bucket_totals["over_90"]) if ageing_available else None,
            "overdue_total": float(sum((bucket_totals[bucket] for bucket in BUCKETS[1:]), Decimal("0"))) if ageing_available else None,
        },
        "ageing_available": ageing_available,
        "ageing": [
            {"key": bucket, "label": BUCKET_LABELS[bucket], "amount": float(bucket_totals[bucket])}
            for bucket in BUCKETS
        ],
        "customers": customers,
        "priority": risk_priority,
        "anomalies": anomalies,
        "ledgers": ledger_rows,
    }


def generate_business_insights(
    receivables: dict,
    payables: dict,
    stock: dict,
    financial_reports: dict[str, dict],
) -> dict:
    insights: list[dict] = []

    def add(
        key: str,
        title: str,
        evidence: str,
        action: str,
        priority: str,
        source: str,
        amount: float | None = None,
        amount_label: str | None = None,
    ) -> None:
        insight = {
            "id": key,
            "title": title,
            "evidence": evidence,
            "suggested_action": action,
            "priority": priority,
            "source": source,
        }
        if amount is not None and amount_label:
            insight["evidence_amount"] = {"value": round(amount, 2), "label": amount_label}
        insights.append(insight)

    debtor_analysis = receivables.get("analysis")
    if debtor_analysis:
        summary = debtor_analysis["summary"]
        overdue = summary.get("overdue_total")
        if overdue is not None and overdue > 0:
            urgent = [
                row for row in debtor_analysis["priority"]
                if row.get("overdue") is not None and row["overdue"] > 0
            ][:3]
            lead = ", ".join(row["ledger_name"] for row in urgent)
            evidence = f"₹{overdue:,.0f} is in overdue buckets."
            if lead:
                evidence += f" Highest-priority accounts include {lead}."
            add(
                "receivables_overdue",
                "Review overdue collections",
                evidence,
                "Contact the highest age-risk overdue accounts and record expected payment dates.",
                "high" if overdue >= 100000 else "medium",
                "receivables",
                overdue,
                "overdue balance for collection review",
            )
        customers = debtor_analysis.get("customers", [])
        if customers and customers[0]["concentration_pct"] >= 50:
            customer = customers[0]
            add(
                "customer_concentration",
                "Reduce single-customer exposure",
                f"{customer['party_name']} represents {customer['concentration_pct']:.1f}% of receivables.",
                "Review this customer's credit limit and avoid increasing exposure until the balance is reviewed.",
                "high",
                "receivables",
                customer["total"],
                "receivables with the largest customer group",
            )

    creditor_analysis = payables.get("analysis")
    if creditor_analysis:
        overdue = creditor_analysis["summary"].get("overdue_total")
        if overdue is not None and overdue > 0:
            add(
                "payables_overdue",
                "Plan overdue supplier payments",
                f"₹{overdue:,.0f} is in supplier overdue buckets.",
                "Review supplier due dates and agree a payment sequence with key suppliers.",
                "medium",
                "payables",
                overdue,
                "supplier balance requiring payment-plan review",
            )

    stock_summary = (stock.get("inventory_ageing") or {}).get("summary") if stock else None
    if stock_summary:
        aged_value = stock_summary.get("over_90_value", 0)
        if aged_value > 0:
            add(
                "aged_inventory_value",
                "Review capital tied up in aged inventory",
                f"The imported Tally ageing report values stock over 90 days at ₹{aged_value:,.0f}.",
                "Review these items for returns, targeted clearance, or purchasing pauses before reordering.",
                "medium",
                "inventory_ageing",
                aged_value,
                "book value of stock aged over 90 days (not forecast savings)",
            )
        negative_quantity = stock_summary.get("negative_stock_quantity", 0)
        if negative_quantity > 0:
            add(
                "negative_inventory",
                "Reconcile negative stock quantities",
                f"The Tally inventory report contains {negative_quantity:,.2f} units of negative stock.",
                "Check recent receipts, dispatches, and unit conversions before making replenishment decisions.",
                "high",
                "inventory_ageing",
                negative_quantity,
                "negative stock quantity to reconcile",
            )
    deadstock_count = (stock.get("summary") or {}).get("deadstock_count", 0) if stock else 0
    if deadstock_count > 0:
        add(
            "customer_held_deadstock",
            "Follow up on inactive customer-held stock",
            f"{deadstock_count} customer/item balances exceeded the configured {stock['deadstock_days']}-day inactivity limit.",
            "Confirm whether the goods were sold, returned, or remain at the customer; arrange a return or stock reconciliation where needed.",
            "medium",
            "customer_stock",
        )

    profit_loss = financial_reports.get("profit_loss", {})
    trend = profit_loss.get("history", [])
    if profit_loss.get("trend_available") and len(trend) >= 2:
        previous, latest = trend[-2], trend[-1]
        previous_margin = previous.get("metrics", {}).get("gross_margin_pct")
        latest_margin = latest.get("metrics", {}).get("gross_margin_pct")
        if previous_margin is not None and latest_margin is not None and latest_margin < previous_margin:
            add(
                "gross_margin_decline",
                "Investigate the gross-margin decline",
                f"Gross margin moved from {previous_margin:.2f}% to {latest_margin:.2f}% between distinct imported periods.",
                "Compare price changes, purchase costs, discounting, and product mix for the two periods.",
                "high" if previous_margin - latest_margin >= 5 else "medium",
                "profit_loss",
            )

    for report_type, report in financial_reports.items():
        for alert in report.get("alerts", []):
            insights.append({
                "id": f"ratio_{report_type}_{alert['metric_key']}",
                "title": "Review a financial ratio threshold",
                "evidence": alert["message"],
                "suggested_action": "Review the source statement and the configured threshold before making a financial decision.",
                "priority": "high",
                "source": report_type,
            })

    source_status = {
        "receivables": receivables.get("snapshot") is not None,
        "payables": payables.get("snapshot") is not None,
        "inventory_ageing": bool(stock.get("inventory_ageing")) if stock else False,
        "customer_stock": bool((stock.get("summary") or {}).get("movement_count", 0)) if stock else False,
        "balance_sheet": financial_reports.get("balance_sheet", {}).get("snapshot") is not None,
        "profit_loss": financial_reports.get("profit_loss", {}).get("snapshot") is not None,
    }
    priority_order = {"high": 0, "medium": 1, "low": 2}
    insights.sort(key=lambda item: (priority_order[item["priority"]], item["id"]))
    return {
        "insights": insights,
        "source_status": source_status,
        "available_sources": sum(source_status.values()),
    }


STOCK_BUCKET_LABELS = {
    "0_30": "0–30 days",
    "31_60": "31–60 days",
    "61_90": "61–90 days",
    "over_90": "90+ days",
}
STOCK_MOVEMENT_TYPES = {
    "issue": "issue",
    "issued": "issue",
    "dispatch": "issue",
    "consumption": "consumption",
    "consumed": "consumption",
    "sale": "consumption",
    "sold": "consumption",
    "usage": "consumption",
    "used": "consumption",
    "return": "return",
    "returned": "return",
}
STOCK_ALIASES = {
    "movement_date": {"date", "movement date", "transaction date"},
    "customer_name": {"customer", "customer name", "party", "party name"},
    "item_name": {"item", "item name", "stock item", "product", "product name"},
    "item_code": {"item code", "sku", "product code", "stock code"},
    "movement_type": {"movement type", "type", "action"},
    "quantity": {"quantity", "qty"},
    "unit": {"unit", "uom", "unit of measure"},
    "reference": {"reference", "voucher number", "document", "document number"},
    "notes": {"notes", "remarks", "description"},
}


@dataclass(frozen=True)
class StockMovement:
    movement_date: date
    customer_name: str
    item_name: str
    movement_type: str
    quantity: Decimal
    unit: str
    item_code: str = ""
    reference: str = ""
    notes: str = ""
    id: int = 0

    def as_json(self) -> dict:
        return {
            "id": self.id,
            "movement_date": self.movement_date.isoformat(),
            "customer_name": self.customer_name,
            "item_name": self.item_name,
            "item_code": self.item_code,
            "movement_type": self.movement_type,
            "quantity": float(self.quantity),
            "unit": self.unit,
            "reference": self.reference,
            "notes": self.notes,
        }


@dataclass(frozen=True)
class StockAgeingItem:
    item_name: str
    total_quantity: Decimal
    under_60_quantity: Decimal
    under_60_value: Decimal
    days_60_90_quantity: Decimal
    days_60_90_value: Decimal
    over_90_quantity: Decimal
    over_90_value: Decimal
    negative_stock_quantity: Decimal

    def as_json(self) -> dict:
        return {
            "item_name": self.item_name,
            "total_quantity": float(self.total_quantity),
            "under_60_quantity": float(self.under_60_quantity),
            "under_60_value": float(self.under_60_value),
            "days_60_90_quantity": float(self.days_60_90_quantity),
            "days_60_90_value": float(self.days_60_90_value),
            "over_90_quantity": float(self.over_90_quantity),
            "over_90_value": float(self.over_90_value),
            "negative_stock_quantity": float(self.negative_stock_quantity),
        }


def _is_stock_ageing_header(title_row: Iterable[object], quantity_row: Iterable[object]) -> bool:
    title_headers = [_normalise_header(value) for value in title_row]
    quantity_headers = [_normalise_header(value) for value in quantity_row]
    return (
        any(value in {"particulars", "item", "item name", "stock item"} for value in title_headers)
        and any(value == "total" for value in title_headers)
        and any(value == "negative stock" for value in title_headers)
        and sum(value == "quantity" for value in quantity_headers) >= 4
    )


def _parse_stock_report_number(value: object, row_number: int, column: str) -> Decimal:
    if value is None or str(value).strip() == "":
        return Decimal("0")
    try:
        number = Decimal(str(value).strip().replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError(f"Row {row_number}: {column} must be a number.") from exc
    if not number.is_finite():
        raise ValueError(f"Row {row_number}: {column} must be finite.")
    return number


def parse_stock_ageing_upload(filename: str, content: bytes) -> dict:
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in {"xlsx", "xlsm"}:
        raise ValueError("Tally stock-ageing reports must be uploaded as .xlsx or .xlsm files.")
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except (OSError, ValueError, BadZipFile) as exc:
        raise ValueError("The Excel workbook could not be opened. Check that it is a valid .xlsx file.") from exc
    try:
        sheet = workbook.active
        rows = sheet.iter_rows(values_only=True)
        prefix = list(itertools.islice(rows, 40))
        header_index = next(
            (
                index
                for index in range(len(prefix) - 1)
                if _is_stock_ageing_header(prefix[index], prefix[index + 1])
            ),
            None,
        )
        if header_index is None:
            raise ValueError(
                "Could not find a Tally Stock Ageing Analysis table. Expected Particulars, "
                "Total, ageing-bucket, and Negative Stock quantity headers."
            )

        report_title = "Stock Ageing Analysis"
        report_period = ""
        for row in prefix[:header_index]:
            for value in row:
                if isinstance(value, str) and "stock ageing analysis" in value.casefold():
                    report_title = value.strip()
        for row in prefix[:header_index]:
            for value in row:
                if isinstance(value, str) and re.search(r"\d{1,2}[-/ ]\w{3}[-/ ]\d{2,4}.*\bto\b", value, re.IGNORECASE):
                    report_period = value.strip()
                    break
            if report_period:
                break

        items: list[StockAgeingItem] = []
        for row_number, row in enumerate(itertools.chain(prefix[header_index + 2 :], rows), start=header_index + 3):
            item_name = str(row[0] or "").strip() if row else ""
            if not item_name:
                continue
            if _normalise_header(item_name) in {"total", "grand total", "net total"}:
                continue
            values = list(row) + [None] * max(0, 10 - len(row))
            items.append(
                StockAgeingItem(
                    item_name=item_name,
                    total_quantity=_parse_stock_report_number(values[2], row_number, "Total quantity"),
                    under_60_quantity=_parse_stock_report_number(values[3], row_number, "Under 60 days quantity"),
                    under_60_value=_parse_stock_report_number(values[4], row_number, "Under 60 days value"),
                    days_60_90_quantity=_parse_stock_report_number(values[5], row_number, "60 to 90 days quantity"),
                    days_60_90_value=_parse_stock_report_number(values[6], row_number, "60 to 90 days value"),
                    over_90_quantity=_parse_stock_report_number(values[7], row_number, "Over 90 days quantity"),
                    over_90_value=_parse_stock_report_number(values[8], row_number, "Over 90 days value"),
                    negative_stock_quantity=_parse_stock_report_number(values[9], row_number, "Negative stock quantity"),
                )
            )
        if not items:
            raise ValueError("No stock-item rows found in the Tally Stock Ageing Analysis report.")
        return {
            "report_title": report_title,
            "report_period": report_period,
            "items": items,
        }
    finally:
        workbook.close()


def _stock_column_map(headers: Iterable[object]) -> dict[str, int]:
    normalized = [_normalise_header(item) for item in headers]
    mapping: dict[str, int] = {}
    for field, names in STOCK_ALIASES.items():
        for index, header in enumerate(normalized):
            if header in names:
                mapping[field] = index
                break
    required = ("movement_date", "customer_name", "item_name", "movement_type", "quantity", "unit")
    missing = [field.replace("_", " ") for field in required if field not in mapping]
    if missing:
        raise ValueError(f"Stock movement file is missing required columns: {', '.join(missing)}.")
    return mapping


def _parse_stock_date(value: object, row_number: int) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    for date_format in (None, "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return date.fromisoformat(text) if date_format is None else datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    raise ValueError(f"Row {row_number}: Date must be a valid date, preferably YYYY-MM-DD.")


def _parse_stock_quantity(value: object, row_number: int) -> Decimal:
    try:
        quantity = Decimal(str(value).strip().replace(",", ""))
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError(f"Row {row_number}: Quantity must be a number.") from exc
    if not quantity.is_finite() or quantity <= 0:
        raise ValueError(f"Row {row_number}: Quantity must be a positive finite number.")
    return quantity


def _read_stock_rows(headers: Iterable[object], rows: Iterable[Iterable[object]]) -> list[StockMovement]:
    header_values = list(headers)
    mapping = _stock_column_map(header_values)
    result: list[StockMovement] = []
    for row_number, row_data in enumerate(rows, start=2):
        row = list(row_data)

        def cell(field: str):
            index = mapping.get(field)
            return row[index] if index is not None and index < len(row) else None

        if not any(value is not None and str(value).strip() for value in row):
            continue
        customer = str(cell("customer_name") or "").strip()
        item = str(cell("item_name") or "").strip()
        if not customer or not item:
            raise ValueError(f"Row {row_number}: Customer and Item Name are required.")
        movement_type = _normalise_header(cell("movement_type"))
        if movement_type not in STOCK_MOVEMENT_TYPES:
            raise ValueError(f"Row {row_number}: Movement Type must be Issue, Consumption, or Return.")
        unit = str(cell("unit") or "").strip()
        if not unit:
            raise ValueError(f"Row {row_number}: Unit is required.")
        result.append(
            StockMovement(
                movement_date=_parse_stock_date(cell("movement_date"), row_number),
                customer_name=customer,
                item_name=item,
                item_code=str(cell("item_code") or "").strip(),
                movement_type=STOCK_MOVEMENT_TYPES[movement_type],
                quantity=_parse_stock_quantity(cell("quantity"), row_number),
                unit=unit,
                reference=str(cell("reference") or "").strip(),
                notes=str(cell("notes") or "").strip(),
            )
        )
    if not result:
        raise ValueError("No stock movement rows found in the uploaded file.")
    return result


def parse_stock_upload(filename: str, content: bytes) -> list[StockMovement]:
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension == "csv":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("CSV files must use UTF-8 encoding.") from exc
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(io.StringIO(text), dialect)
        try:
            headers = next(reader)
        except StopIteration as exc:
            raise ValueError("The uploaded CSV is empty.") from exc
        return _read_stock_rows(headers, reader)
    if extension in {"xlsx", "xlsm"}:
        try:
            workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except (OSError, ValueError) as exc:
            raise ValueError("The Excel workbook could not be opened. Check that it is a valid .xlsx file.") from exc
        try:
            rows = workbook.active.iter_rows(values_only=True)
            try:
                headers = next(rows)
            except StopIteration as exc:
                raise ValueError("The uploaded workbook is empty.") from exc
            return _read_stock_rows(headers, rows)
        finally:
            workbook.close()
    raise ValueError("Unsupported file type. Upload a .csv, .xlsx, or .xlsm stock movement file.")


def stock_positions(
    movements: list[StockMovement],
    as_of: date,
    deadstock_days: int,
) -> list[dict]:
    grouped: dict[tuple[str, str], list[StockMovement]] = {}
    for movement in sorted(movements, key=lambda item: (item.movement_date, item.id)):
        item_key = movement.item_code.casefold() if movement.item_code else movement.item_name.casefold()
        key = (movement.customer_name.casefold(), item_key)
        grouped.setdefault(key, []).append(movement)

    positions = []
    for events in grouped.values():
        first = events[0]
        unit = first.unit.casefold()
        lots: list[list[object]] = []
        balance = Decimal("0")
        for event in events:
            if event.unit.casefold() != unit:
                raise ValueError(
                    f"Customer {event.customer_name}, item {event.item_name}: units must match across movements."
                )
            if event.movement_type == "issue":
                lots.append([event.movement_date, event.quantity])
                balance += event.quantity
            else:
                remaining = event.quantity
                if remaining > balance:
                    raise ValueError(
                        f"Row for {event.customer_name}, item {event.item_name} on "
                        f"{event.movement_date.isoformat()} exceeds the quantity held by the customer."
                    )
                for lot in lots:
                    available = lot[1]
                    reduction = min(available, remaining)
                    lot[1] = available - reduction
                    remaining -= reduction
                    if remaining == 0:
                        break
                balance -= event.quantity

        last_activity = events[-1].movement_date
        buckets = {key: Decimal("0") for key in STOCK_BUCKET_LABELS}
        for issued_on, quantity in lots:
            if quantity <= 0:
                continue
            age_days = max(0, (as_of - issued_on).days)
            bucket = "0_30" if age_days <= 30 else "31_60" if age_days <= 60 else "61_90" if age_days <= 90 else "over_90"
            buckets[bucket] += quantity
        if balance <= 0:
            continue
        inactive_days = max(0, (as_of - last_activity).days)
        positions.append({
            "customer_name": events[-1].customer_name,
            "item_name": events[-1].item_name,
            "item_code": events[-1].item_code,
            "unit": events[-1].unit,
            "quantity": float(balance),
            "ageing": {key: float(value) for key, value in buckets.items()},
            "last_activity": last_activity.isoformat(),
            "inactive_days": inactive_days,
            "is_deadstock": inactive_days >= deadstock_days,
        })
    positions.sort(key=lambda item: (
        not item["is_deadstock"],
        -item["inactive_days"],
        item["customer_name"].casefold(),
        item["item_name"].casefold(),
    ))
    return positions
