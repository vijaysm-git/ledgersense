from __future__ import annotations

import hashlib
import hmac
import ipaddress
import math
import os

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..adapters.tally.connector import TallyClient, TallyErrorResponse, TallyTimeout, TallyUnreachable
from ..adapters.tally.guard import CompanyIdentityMissing, CompanyMismatch, validate_company
from ..adapters.tally.parse_ledgers import parse_debtor_ledgers
from ..adapters.tally.xml_templates import debtor_ledgers_request
from ..core import Ledger, analyse, generate_business_insights, parse_financial_statement_upload, parse_stock_ageing_upload, parse_stock_upload, parse_upload
from ..storage import (
    DuplicateStockImportError,
    DuplicateFinancialImportError,
    delete_latest_stock_ageing_report,
    delete_latest_financial_report,
    delete_latest_snapshot,
    financial_ratio_thresholds,
    financial_report_history,
    get_groups,
    init_db,
    latest_snapshot,
    save_financial_report,
    save_snapshot,
    save_stock_ageing_report,
    save_stock_movements,
    set_financial_ratio_threshold,
    set_deadstock_days,
    set_group,
    stock_movement_history,
    snapshot_history,
    stock_dashboard,
    stock_inventory_report,
    record_import_audit,
)
from ..security import request_identity


app = FastAPI(title="LedgerSense MVP", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    validate_startup_configuration()
    init_db()


def validate_startup_configuration() -> None:
    api_token = os.environ.get("LEDGERSENSE_API_TOKEN", "")
    if len(api_token) < 32 or not api_token.isascii() or any(character.isspace() for character in api_token):
        raise RuntimeError("LEDGERSENSE_API_TOKEN must be configured with at least 32 characters.")
    if not (os.environ.get("SUPABASE_URL") or os.environ.get("DATABASE_URL")):
        raise RuntimeError("Configure SUPABASE_URL or DATABASE_URL before starting the API.")


@app.middleware("http")
async def require_api_authentication(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.url.path != "/api/health":
        configured_token = os.environ.get("LEDGERSENSE_API_TOKEN", "")
        supplied = request.headers.get("authorization", "")
        scheme, _, credential = supplied.partition(" ")
        if (
            len(configured_token) < 32
            or scheme.lower() != "bearer"
            or not hmac.compare_digest(credential.encode("utf-8"), configured_token.encode("utf-8"))
        ):
            return Response(
                content='{"detail":"Authentication required."}',
                status_code=401,
                media_type="application/json",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token_id = os.environ.get("LEDGERSENSE_API_TOKEN_ID", "pilot-shared")
        allowed_tenant = os.environ.get("LEDGERSENSE_TENANT_ID", "sai")
        requested_tenant = request.headers.get("x-tenant-id", allowed_tenant)
        tenant_id = requested_tenant if requested_tenant == allowed_tenant else "__unmapped__"
        if tenant_id == "__unmapped__" and request.method not in {"GET", "HEAD", "OPTIONS"}:
            return Response(
                content='{"detail":"Tenant is not available."}',
                status_code=404,
                media_type="application/json",
            )
    else:
        token_id = "anonymous"
        tenant_id = os.environ.get("LEDGERSENSE_TENANT_ID", "sai")

    with request_identity(tenant_id, token_id):
        return await call_next(request)


class GroupUpdate(BaseModel):
    ledger_name: str
    party_name: str


class StockSettingsUpdate(BaseModel):
    deadstock_days: int = Field(gt=0)


class RatioThresholdUpdate(BaseModel):
    metric_key: str
    threshold_value: float


def _source_ip(request: Request) -> str:
    candidate = request.client.host if request.client else ""
    if os.environ.get("LEDGERSENSE_TRUST_PROXY_HEADERS", "").lower() == "true":
        forwarded = request.headers.get("x-forwarded-for", "").split(",", maxsplit=1)[0].strip()
        candidate = forwarded or candidate
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return "unknown"


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/tally/preview")
def tally_preview() -> dict:
    host = os.environ.get("LEDGERSENSE_TALLY_HOST", "").strip()
    company = os.environ.get("LEDGERSENSE_TALLY_COMPANY", "").strip()
    if not host or not company:
        raise HTTPException(
            status_code=503,
            detail="Configure LEDGERSENSE_TALLY_HOST and LEDGERSENSE_TALLY_COMPANY to enable preview.",
        )

    try:
        port = int(os.environ.get("LEDGERSENSE_TALLY_PORT", "9000"))
        client = TallyClient(host, port, max_attempts=1)
        request_xml = debtor_ledgers_request(company)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail="Tally connection settings are invalid.") from exc

    try:
        with client:
            response_xml = client.post_xml(request_xml)
        verified_company = validate_company(response_xml, company)
        ledgers = parse_debtor_ledgers(response_xml)
    except (CompanyIdentityMissing, CompanyMismatch) as exc:
        raise HTTPException(
            status_code=409,
            detail="Tally did not confirm the configured company; preview was blocked.",
        ) from exc
    except TallyTimeout as exc:
        raise HTTPException(status_code=504, detail="Tally did not respond before the timeout.") from exc
    except TallyUnreachable as exc:
        raise HTTPException(status_code=502, detail="Could not reach the configured Tally server.") from exc
    except TallyErrorResponse as exc:
        raise HTTPException(status_code=502, detail="Tally rejected the preview request.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Tally returned invalid debtor-ledger data.") from exc

    return {
        "status": "preview_only",
        "company": verified_company,
        "ledger_count": len(ledgers),
        "snapshot_saved": False,
        "ageing_available": False,
    }


@app.get("/api/stock/dashboard")
def stock_overview() -> dict:
    return stock_dashboard()


@app.get("/api/stock/movements")
def stock_movements(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict:
    return stock_movement_history(limit, offset)


@app.get("/api/stock/inventory")
def stock_inventory(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    search: str = Query(default="", max_length=100),
) -> dict:
    report = stock_inventory_report(limit, offset, search)
    if report is None:
        return {"report": None, "items": [], "total": 0, "limit": limit, "offset": offset}
    return report


@app.get("/api/stock/template")
def stock_template() -> Response:
    template = (
        "Date,Customer,Item Code,Item Name,Movement Type,Quantity,Unit,Reference,Notes\n"
    )
    return Response(
        content=template,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="stock-movement-template.csv"'},
    )


@app.post("/api/stock/import")
async def import_stock_movements(request: Request, file: UploadFile = File(...)) -> dict:
    try:
        content = await file.read()
        movements = parse_stock_upload(file.filename or "", content)
        batch = save_stock_movements(
            file.filename or "stock-movements",
            hashlib.sha256(content).hexdigest(),
            movements,
        )
        record_import_audit("stock.movements.import", _source_ip(request), file.filename or "", batch["row_count"])
        return {"batch": batch, "dashboard": stock_dashboard()}
    except DuplicateStockImportError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        await file.close()


@app.post("/api/stock/inventory/import")
async def import_stock_ageing_report(request: Request, file: UploadFile = File(...)) -> dict:
    try:
        content = await file.read()
        report = parse_stock_ageing_upload(file.filename or "", content)
        batch = save_stock_ageing_report(
            file.filename or "stock-ageing-report",
            hashlib.sha256(content).hexdigest(),
            report["report_title"],
            report["report_period"],
            report["items"],
        )
        record_import_audit("stock.ageing.import", _source_ip(request), file.filename or "", batch["row_count"])
        return {"batch": batch, "dashboard": stock_dashboard()}
    except DuplicateStockImportError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        await file.close()


@app.delete("/api/stock/inventory/latest")
def cancel_latest_stock_ageing_import() -> dict:
    deleted = delete_latest_stock_ageing_report()
    if deleted is None:
        raise HTTPException(status_code=404, detail="There is no Tally inventory-ageing import to cancel.")
    return {"cancelled": deleted, "dashboard": stock_dashboard()}


@app.get("/api/financial/{report_type}")
def financial_report(report_type: str) -> dict:
    if report_type not in {"creditors", "balance_sheet", "profit_loss"}:
        raise HTTPException(status_code=404, detail="Unknown financial report type.")
    return _financial_dashboard(report_type)


@app.post("/api/financial/{report_type}/import")
async def import_financial_report(request: Request, report_type: str, file: UploadFile = File(...)) -> dict:
    if report_type not in {"creditors", "balance_sheet", "profit_loss"}:
        raise HTTPException(status_code=404, detail="Unknown financial report type.")
    try:
        content = await file.read()
        if report_type == "creditors":
            report = {
                "report_type": report_type,
                "report_title": "Sundry Creditors",
                "report_period": "",
                "items": [row.as_json() for row in parse_upload(file.filename or "", content, "creditor")],
            }
        else:
            statement_type = "balance_sheet" if report_type == "balance_sheet" else "profit_loss"
            report = parse_financial_statement_upload(file.filename or "", content, statement_type)
        saved = save_financial_report(
            report_type,
            file.filename or report_type,
            hashlib.sha256(content).hexdigest(),
            report,
        )
        record_import_audit(
            f"financial.{report_type}.import",
            _source_ip(request),
            file.filename or "",
            len(report["items"]),
        )
        return {"snapshot": saved, "dashboard": _financial_dashboard(report_type)}
    except DuplicateFinancialImportError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        await file.close()


@app.delete("/api/financial/{report_type}/latest")
def cancel_latest_financial_report(report_type: str) -> dict:
    if report_type not in {"creditors", "balance_sheet", "profit_loss"}:
        raise HTTPException(status_code=404, detail="Unknown financial report type.")
    deleted = delete_latest_financial_report(report_type)
    if deleted is None:
        raise HTTPException(status_code=404, detail="There is no report of this type to cancel.")
    return {"cancelled": deleted, "dashboard": _financial_dashboard(report_type)}


@app.get("/api/financial-thresholds")
def get_financial_thresholds() -> dict:
    return {"thresholds": financial_ratio_thresholds()}


@app.put("/api/financial-thresholds")
def update_financial_threshold(update: RatioThresholdUpdate) -> dict:
    allowed = {"gross_margin_pct", "net_margin_pct", "current_ratio", "debtor_concentration_pct"}
    if update.metric_key not in allowed:
        raise HTTPException(status_code=422, detail="Unsupported ratio threshold.")
    if not math.isfinite(update.threshold_value) or not (-1_000_000 <= update.threshold_value <= 1_000_000):
        raise HTTPException(status_code=422, detail="Threshold must be a finite, reasonable number.")
    set_financial_ratio_threshold(update.metric_key, update.threshold_value)
    return get_financial_thresholds()


@app.put("/api/stock/settings")
def update_stock_settings(update: StockSettingsUpdate) -> dict:
    set_deadstock_days(update.deadstock_days)
    return stock_dashboard()


@app.post("/api/import")
async def import_file(request: Request, file: UploadFile = File(...)) -> dict:
    try:
        content = await file.read()
        rows = parse_upload(file.filename or "", content)
        snapshot = save_snapshot(file.filename or "upload", rows)
        record_import_audit("receivables.import", _source_ip(request), file.filename or "", len(rows))
        return {"snapshot": snapshot, "dashboard": _dashboard()}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        await file.close()


@app.delete("/api/import/latest")
def cancel_latest_debtor_import() -> dict:
    deleted = delete_latest_snapshot()
    if deleted is None:
        raise HTTPException(status_code=404, detail="There is no debtor import to cancel.")
    return {"cancelled": deleted, "dashboard": _dashboard()}


@app.get("/api/dashboard")
def dashboard() -> dict:
    return _dashboard()


@app.get("/api/insights")
def business_insights() -> dict:
    receivables = _dashboard()
    payables = _financial_dashboard("creditors")
    stock = stock_dashboard()
    financial_reports = {
        "balance_sheet": _financial_dashboard("balance_sheet"),
        "profit_loss": _financial_dashboard("profit_loss"),
    }
    result = generate_business_insights(receivables, payables, stock, financial_reports)

    def source_detail(report: dict) -> str:
        snapshot = report.get("snapshot") or report.get("report")
        if snapshot is None:
            return ""
        period = snapshot.get("report_period")
        source_name = snapshot.get("source_name", "")
        return " · ".join(part for part in (period, source_name) if part)

    result["source_details"] = {
        "receivables": source_detail(receivables),
        "payables": source_detail(payables),
        "inventory_ageing": source_detail((stock.get("inventory_ageing") or {}).get("report") or {}),
        "customer_stock": (
            f"{stock['summary']['movement_count']} movement records"
            if stock["summary"]["movement_count"]
            else ""
        ),
        "balance_sheet": source_detail(financial_reports["balance_sheet"]),
        "profit_loss": source_detail(financial_reports["profit_loss"]),
    }
    result["executive_summary"] = _executive_summary(
        receivables,
        payables,
        stock,
        financial_reports,
    )
    result["freshness_note"] = (
        "These are manual-import snapshots. Live connection and automatic freshness monitoring are not configured."
    )
    coverage_notes = []
    if receivables.get("analysis") and not receivables["analysis"]["ageing_available"]:
        coverage_notes.append("Receivables ageing is unavailable because the latest debtor report has no ageing buckets.")
    if payables.get("analysis") and not payables["analysis"]["ageing_available"]:
        coverage_notes.append("Payables ageing is unavailable because the latest creditor report has no ageing buckets.")
    balance_sheet = financial_reports["balance_sheet"]
    if balance_sheet.get("snapshot") and balance_sheet["report"].get("metrics", {}).get("current_ratio") is None:
        coverage_notes.append("Current ratio is unavailable until a Balance Sheet provides current-asset and non-zero current-liability subtotals.")
    profit_loss = financial_reports["profit_loss"]
    if profit_loss.get("snapshot") and not profit_loss["trend_available"]:
        coverage_notes.append("P&L trend analysis is a baseline until a second distinct report period is imported.")
    result["coverage_notes"] = coverage_notes
    return result


def _executive_summary(
    receivables: dict,
    payables: dict,
    stock: dict,
    financial_reports: dict[str, dict],
) -> dict:
    def balance_summary(report: dict, total_key: str) -> dict:
        analysis = report.get("analysis")
        summary = analysis.get("summary") if analysis else None
        return {
            "available": report.get("snapshot") is not None and summary is not None,
            "total": summary.get(total_key) if summary else None,
            "overdue": summary.get("overdue_total") if summary else None,
            "ageing_available": analysis.get("ageing_available", False) if analysis else False,
        }

    balance_sheet = financial_reports["balance_sheet"]
    balance_sheet_metrics = (balance_sheet.get("report") or {}).get("metrics", {})
    profit_loss = financial_reports["profit_loss"]
    profit_loss_metrics = (profit_loss.get("report") or {}).get("metrics", {})
    inventory_ageing = stock.get("inventory_ageing")
    inventory_summary = inventory_ageing.get("summary") if inventory_ageing else None

    return {
        "receivables": balance_summary(receivables, "total_receivables"),
        "payables": balance_summary(payables, "total_payables"),
        "current_ratio": {
            "available": balance_sheet.get("snapshot") is not None
            and balance_sheet_metrics.get("current_ratio") is not None,
            "value": balance_sheet_metrics.get("current_ratio"),
        },
        "gross_margin_pct": {
            "available": profit_loss.get("snapshot") is not None
            and profit_loss_metrics.get("gross_margin_pct") is not None,
            "value": profit_loss_metrics.get("gross_margin_pct"),
        },
        "inventory_over_90_value": {
            "available": inventory_ageing is not None and inventory_summary is not None,
            "value": inventory_summary.get("over_90_value") if inventory_summary else None,
        },
    }


@app.get("/api/snapshots")
def snapshots() -> list[dict]:
    return snapshot_history()


@app.put("/api/groups")
def update_group(update: GroupUpdate) -> dict:
    if not update.ledger_name.strip() or not update.party_name.strip():
        raise HTTPException(status_code=422, detail="Ledger and group names are required.")
    set_group(update.ledger_name.strip(), update.party_name.strip())
    return _dashboard()


def _dashboard() -> dict:
    snapshot = latest_snapshot()
    if snapshot is None:
        return {"snapshot": None, "analysis": None, "history": []}
    return {
        "snapshot": {
            "id": snapshot["id"],
            "created_at": snapshot["created_at"],
            "source_name": snapshot["source_name"],
        },
        "analysis": analyse(snapshot["ledgers"], get_groups()),
        "history": snapshot_history(),
    }


def _financial_dashboard(report_type: str) -> dict:
    history = financial_report_history(report_type)
    thresholds = financial_ratio_thresholds()
    if not history:
        return {
            "snapshot": None,
            "report": None,
            "analysis": None,
            "history": [],
            "trend_available": False,
            "thresholds": thresholds,
            "alerts": [],
        }
    latest = history[0]
    report = latest["report_json"]
    if report_type == "creditors":
        ledgers = [Ledger.from_json(row) for row in report["items"]]
        analysis = analyse(ledgers, get_groups())
        analysis["summary"]["total_payables"] = analysis["summary"].pop("total_receivables")
        analysis["summary"]["supplier_count"] = analysis["summary"].pop("customer_count")
    else:
        report = {
            **report,
            "items": [
                item for item in report.get("items", [])
                if item.get("amount") not in (None, 0, 0.0, "0")
            ],
        }
        analysis = None
    metrics = report.get("metrics", {})
    alerts = []
    for key in ("gross_margin_pct", "net_margin_pct", "current_ratio"):
        value = metrics.get(key)
        threshold = thresholds.get(key)
        if value is not None and threshold is not None and value < threshold:
            alerts.append({
                "metric_key": key,
                "message": f"{key.replace('_', ' ').capitalize()} is below its configured threshold.",
                "value": value,
                "threshold": threshold,
            })
    trend_keys = ("gross_margin_pct", "net_margin_pct", "current_ratio", "working_capital")
    trend = []
    ordered = list(reversed(history))
    for index, row in enumerate(ordered):
        row_metrics = row["report_json"].get("metrics", {})
        previous = ordered[index - 1]["report_json"].get("metrics", {}) if index > 0 else {}
        changes = {
            key: round(row_metrics[key] - previous[key], 4)
            for key in trend_keys
            if (
                index > 0
                and row["report_period"]
                and row["report_period"] != ordered[index - 1]["report_period"]
                and row_metrics.get(key) is not None
                and previous.get(key) is not None
            )
        }
        trend.append({
            "id": row["id"],
            "report_period": row["report_period"],
            "imported_at": row["imported_at"],
            "metrics": row_metrics,
            "changes": changes,
        })
    if report_type == "profit_loss" and "debtor_concentration_pct" in thresholds:
        debtor = _dashboard().get("analysis")
        concentration = (
            debtor["customers"][0]["concentration_pct"]
            if debtor and debtor.get("customers")
            else None
        )
        margin_limit = thresholds.get("gross_margin_pct")
        margin = metrics.get("gross_margin_pct")
        concentration_limit = thresholds["debtor_concentration_pct"]
        if (
            concentration is not None
            and margin is not None
            and margin_limit is not None
            and concentration >= concentration_limit
            and margin < margin_limit
        ):
            alerts.append({
                "metric_key": "cross_module_correlation",
                "message": "Configured thin-margin and high-debtor-concentration thresholds are both crossed.",
                "gross_margin_pct": margin,
                "debtor_concentration_pct": concentration,
            })
    return {
        "snapshot": {
            "id": latest["id"],
            "source_name": latest["source_name"],
            "report_period": latest["report_period"],
            "imported_at": latest["imported_at"],
        },
        "report": report,
        "analysis": analysis,
        "history": trend,
        "trend_available": (
            report_type != "creditors"
            and len({row["report_period"] for row in history if row["report_period"]}) > 1
        ),
        "thresholds": thresholds,
        "alerts": alerts,
    }
