import io
from decimal import Decimal

from openpyxl import Workbook
import pytest

from app.core import Ledger, analyse, generate_business_insights, parse_financial_statement_upload, parse_upload


def ledger(name, total, current, days_1_30, days_31_60, days_61_90, over_90, party=None):
    return Ledger(
        ledger_name=name,
        party_name=party or name,
        total=Decimal(str(total)),
        current=Decimal(str(current)),
        days_1_30=Decimal(str(days_1_30)),
        days_31_60=Decimal(str(days_31_60)),
        days_61_90=Decimal(str(days_61_90)),
        over_90=Decimal(str(over_90)),
    )


def test_imports_csv_and_maps_ageing_buckets():
    csv_data = (
        "Ledger Name,Total Outstanding,Current,1-30,31-60,61-90,Over 90\n"
        "Vishnu Salem,1000,0,0,0,0,1000\n"
    ).encode()

    rows = parse_upload("debtors.csv", csv_data)

    assert len(rows) == 1
    assert rows[0].ledger_name == "Vishnu Salem"
    assert rows[0].over_90 == Decimal("1000")


def test_rejects_non_reconciling_ageing_totals():
    csv_data = (
        "Ledger Name,Total Outstanding,Current,1-30,31-60,61-90,Over 90\n"
        "Account A,200,100,0,0,0,50\n"
    ).encode()

    with pytest.raises(ValueError, match="does not match"):
        parse_upload("debtors.csv", csv_data)


def test_rejects_blank_ageing_buckets_for_nonzero_balance():
    csv_data = (
        "Ledger Name,Total Outstanding,Current,1-30,31-60,61-90,Over 90\n"
        "Account A,200,,,,,\n"
    ).encode()

    with pytest.raises(ValueError, match="does not match"):
        parse_upload("debtors.csv", csv_data)


def test_total_only_upload_does_not_claim_ageing_data():
    rows = parse_upload("debtors.csv", b"Ledger Name,Total Outstanding\nAccount A,1250\n")

    result = analyse(rows)

    assert result["ageing_available"] is False
    assert result["summary"]["overdue_total"] is None
    assert result["priority"][0]["risk_score"] is None


def test_total_only_cash_ledger_does_not_compare_missing_overdue_data():
    rows = parse_upload("debtors.csv", b"Ledger Name,Total Outstanding\nCash Account,1250\n")

    result = analyse(rows)

    assert result["ageing_available"] is False
    assert result["anomalies"] == []


def test_imports_excel_workbook():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Ledger Name", "Total Outstanding", "Over 90"])
    sheet.append(["Account A", 250, 250])
    content = io.BytesIO()
    workbook.save(content)

    rows = parse_upload("debtors.xlsx", content.getvalue())

    assert rows[0].total == Decimal("250")
    assert rows[0].over_90 == Decimal("250")


def test_excel_import_skips_report_preamble_and_repeated_headers():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Acme Traders"])
    sheet.append(["12 Market Road, Chennai 600001"])
    sheet.append(["Outstanding Receivables as at 31 March 2026"])
    sheet.append(["Ledger Name", "Total Outstanding", "Over 90"])
    sheet.append(["Ledger Name", "Total Outstanding", "Over 90"])
    sheet.append(["Account A", 250, 250])
    content = io.BytesIO()
    workbook.save(content)

    rows = parse_upload("debtors.xlsx", content.getvalue())

    assert [row.ledger_name for row in rows] == ["Account A"]
    assert rows[0].total == Decimal("250")


def test_imports_pending_bills_excel_with_debit_and_credit_columns():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Business name"])
    sheet.append([None, "Pending Bills"])
    sheet.append([None, "Debit", "Credit"])
    sheet.append(["Account A", 250, 0])
    sheet.append(["Account B", 100, 25])
    sheet.append(["Total", 350, 25])
    content = io.BytesIO()
    workbook.save(content)

    rows = parse_upload("pending-bills.xlsx", content.getvalue())

    assert [row.ledger_name for row in rows] == ["Account A", "Account B"]
    assert [row.total for row in rows] == [Decimal("250"), Decimal("75")]
    assert all(not row.ageing_available for row in rows)


def test_imports_tally_group_outstandings_as_payables_with_ageing():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Business"])
    sheet.append(["Sundry Creditors", "Group Outstandings"])
    sheet.append(["1-Apr-26 to 7-Oct-26"])
    sheet.append([None, "Pending Bills", None, "(< 29 days)", None, "29 to 60 days", None, "60 to 90 days", None, "(> 90 days)", None, "On Account"])
    sheet.append([None, "Debit", "Credit", "Debit", "Credit", "Debit", "Credit", "Debit", "Credit", "Debit", "Credit", "Debit", "Credit"])
    sheet.append(["Supplier A", 0, 300, 0, 90, 0, 60, 0, 50, 0, 100, 0, 0])
    sheet.append(["Total", 0, 300, 0, 90, 0, 60, 0, 50, 0, 100, 0, 0])
    content = io.BytesIO()
    workbook.save(content)

    rows = parse_upload("creditors.xlsx", content.getvalue(), "creditor")

    assert len(rows) == 1
    assert rows[0].ledger_name == "Supplier A"
    assert rows[0].total == Decimal("300")
    assert rows[0].over_90 == Decimal("100")
    assert rows[0].ageing_available


def test_parses_tally_balance_sheet_liquidity_subtotals():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Balance Sheet"])
    sheet.append(["1-Apr-26 to 7-Oct-26"])
    sheet.append(["Liabilities", None, None, "Assets", None, None])
    sheet.append(["Current Liabilities", None, 200, "Current Assets", None, 500])
    sheet.append(["Sundry Creditors", 200, None, "Closing Stock", 300, None])
    content = io.BytesIO()
    workbook.save(content)

    report = parse_financial_statement_upload("BSheet.xlsx", content.getvalue(), "balance_sheet")

    assert report["metrics"]["current_assets"] == 500
    assert report["metrics"]["current_liabilities"] == 200
    assert report["metrics"]["current_ratio"] == 2.5
    assert report["metrics"]["working_capital"] == 300


def test_balance_sheet_import_ignores_company_address_and_report_preamble():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["SAI AUTO SPARES"])
    sheet.append(["NO.90/4-B, DD ROAD"])
    sheet.append(["SALEM"])
    sheet.append(["99949 03606"])
    sheet.append(["Balance Sheet"])
    sheet.append(["1-Apr-26 to 7-Oct-26"])
    sheet.append([None, "SAI AUTO SPARES", None, None, "SAI AUTO SPARES"])
    sheet.append(["Liabilities", None, None, "Assets", None, None])
    sheet.append(["Capital Account", None, 1000, "Fixed Assets", None, 500])
    sheet.append(["Owner Capital", 1000, None, "Equipment", 500, None])
    sheet.append(["Unused Ledger", None, 0, "Unused Asset", None, 0])
    sheet.append(["Total", None, 1000, "Total", None, 500])
    content = io.BytesIO()
    workbook.save(content)

    report = parse_financial_statement_upload("BSheet.xlsx", content.getvalue(), "balance_sheet")

    assert {item["name"] for item in report["items"]} == {
        "Capital Account", "Fixed Assets", "Owner Capital", "Equipment", "Total",
    }
    assert all(item["name"] not in {"SAI AUTO SPARES", "SALEM", "99949 03606", "Balance Sheet"} for item in report["items"])
    assert len(report["items"]) == 6


def test_parses_tally_profit_loss_margins_and_net_loss():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Profit & Loss A/c"])
    sheet.append(["1-Apr-26 to 7-Oct-26"])
    sheet.append(["Particulars", "Period", None, "Particulars", "Period", None])
    sheet.append(["Gross Profit c/o", None, 300, "Sales Accounts", None, 1000])
    sheet.append([None, None, None, "Nett Loss", None, 50])
    content = io.BytesIO()
    workbook.save(content)

    report = parse_financial_statement_upload("PandL.xlsx", content.getvalue(), "profit_loss")

    assert report["metrics"]["sales"] == 1000
    assert report["metrics"]["gross_profit"] == 300
    assert report["metrics"]["gross_margin_pct"] == 30
    assert report["metrics"]["net_profit"] == -50
    assert report["metrics"]["net_margin_pct"] == -5


def test_groups_ledgers_and_calculates_concentration():
    rows = [
        ledger("Sri Raja Rajeswari - A", 590, 590, 0, 0, 0, 0, "Sri Raja Rajeswari"),
        ledger("Sri Raja Rajeswari - B", 0, 0, 0, 0, 0, 0, "Sri Raja Rajeswari"),
        ledger("Other Customer", 410, 410, 0, 0, 0, 0),
    ]

    result = analyse(rows)

    concentration = next(row for row in result["customers"] if row["party_name"] == "Sri Raja Rajeswari")
    assert concentration["concentration_pct"] == 59.0
    assert concentration["ledgers"] == 2


def test_small_fully_overdue_ledger_ranks_above_large_current_ledger():
    rows = [
        ledger("Vishnu Salem", 100, 0, 0, 0, 0, 100),
        ledger("Large Mostly Current", 10000, 9500, 500, 0, 0, 0),
    ]

    result = analyse(rows)

    assert result["priority"][0]["ledger_name"] == "Vishnu Salem"
    assert result["priority"][0]["risk_score"] == 100.0


def test_cash_ledger_with_aged_balance_is_flagged():
    result = analyse([
        ledger("CASH SALES", 500, 0, 0, 0, 0, 500),
        ledger("Regular Customer", 500, 0, 0, 0, 0, 500),
    ])

    assert [item["ledger_name"] for item in result["anomalies"]] == ["CASH SALES"]


def test_group_override_combines_ledger_accounts():
    result = analyse(
        [ledger("Account A", 100, 0, 0, 0, 0, 100), ledger("Account B", 200, 200, 0, 0, 0, 0)],
        {"Account A": "Combined Customer", "Account B": "Combined Customer"},
    )

    assert len(result["customers"]) == 1
    assert result["customers"][0]["total"] == 300.0


def test_business_insights_link_recommendations_to_imported_evidence():
    insights = generate_business_insights(
        {
            "snapshot": {"id": 1},
            "analysis": {
                "summary": {"overdue_total": 1250},
                "priority": [{"ledger_name": "Customer A", "overdue": 1250}],
                "customers": [{"party_name": "Customer A", "concentration_pct": 62.5, "total": 1250}],
            },
        },
        {
            "snapshot": {"id": 2},
            "analysis": {"summary": {"overdue_total": 400}},
        },
        {
            "inventory_ageing": {"summary": {"over_90_value": 8000, "negative_stock_quantity": 0}},
            "summary": {"deadstock_count": 0, "movement_count": 0},
        },
        {},
    )

    by_id = {item["id"]: item for item in insights["insights"]}
    assert insights["available_sources"] == 3
    assert by_id["receivables_overdue"]["evidence_amount"]["value"] == 1250
    assert by_id["customer_concentration"]["evidence"].startswith("Customer A represents 62.5%")
    assert by_id["payables_overdue"]["evidence_amount"]["value"] == 400
    assert by_id["aged_inventory_value"]["evidence_amount"]["label"].startswith("book value")


def test_business_insights_does_not_call_missing_reports_all_clear():
    insights = generate_business_insights({}, {}, {}, {})

    assert insights["insights"] == []
    assert insights["available_sources"] == 0
    assert not any(insights["source_status"].values())


def test_business_insights_handles_stock_without_inventory_ageing():
    insights = generate_business_insights(
        {},
        {},
        {
            "inventory_ageing": None,
            "summary": {"deadstock_count": 0, "movement_count": 0},
            "deadstock_days": 90,
        },
        {},
    )

    assert insights["insights"] == []
    assert insights["source_status"]["inventory_ageing"] is False


def test_business_insights_reports_margin_trend_and_configured_alert():
    insights = generate_business_insights(
        {},
        {},
        {},
        {
            "profit_loss": {
                "trend_available": True,
                "history": [
                    {"metrics": {"gross_margin_pct": 24.0}},
                    {"metrics": {"gross_margin_pct": 18.5}},
                ],
                "alerts": [{"metric_key": "gross_margin_pct", "message": "Gross margin is below threshold."}],
            },
        },
    )

    by_id = {item["id"]: item for item in insights["insights"]}
    assert by_id["gross_margin_decline"]["priority"] == "high"
    assert by_id["ratio_profit_loss_gross_margin_pct"]["source"] == "profit_loss"
