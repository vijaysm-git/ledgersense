"use client";

import { ChangeEvent, useCallback, useEffect, useState } from "react";
import Sidebar from "../navigation/Sidebar";
import { apiFetch } from "../../lib/apiFetch";

export type ReportType = "creditors" | "balance_sheet" | "profit_loss";
type ReportItem = {
  section?: string;
  name?: string;
  amount?: number;
  ledger_name?: string;
  total?: number;
  overdue?: number | null;
  buckets?: Record<string, number>;
};
type Trend = {
  id: number;
  report_period: string;
  imported_at: string;
  metrics: Record<string, number | null>;
  changes: Record<string, number>;
};
type Dashboard = {
  snapshot: { id: number; source_name: string; report_period: string; imported_at: string } | null;
  report: { report_title: string; report_period: string; items: ReportItem[]; metrics?: Record<string, number | null> } | null;
  analysis: {
    summary: { total_payables: number; supplier_count: number; ledger_count: number; overdue_total: number | null; over_90_total: number | null };
    ageing: { key: string; label: string; amount: number }[];
    priority: { ledger_name: string; total: number; overdue: number | null; risk_score: number | null }[];
  } | null;
  history: Trend[];
  trend_available: boolean;
  thresholds: Record<string, number>;
  alerts: { metric_key: string; message: string; value?: number; threshold?: number }[];
};

const REPORT_INFO: Record<ReportType, { title: string; description: string; navKey: string; eyebrow: string }> = {
  creditors: { title: "Payables intelligence", description: "Supplier balances, ageing, and payment priorities.", navKey: "payables", eyebrow: "PAYABLES INTELLIGENCE" },
  balance_sheet: { title: "Balance Sheet", description: "Liquidity and working-capital signals from saved Tally snapshots.", navKey: "balance-sheet", eyebrow: "BALANCE SHEET ANALYSIS" },
  profit_loss: { title: "Profit & Loss", description: "Margin trends and configurable financial risk thresholds.", navKey: "profit-loss", eyebrow: "PROFIT & LOSS ANALYSIS" },
};
const TREND_METRICS: Record<Exclude<ReportType, "creditors">, { key: string; label: string }[]> = {
  balance_sheet: [
    { key: "current_ratio", label: "Current ratio" },
    { key: "working_capital", label: "Working capital" },
  ],
  profit_loss: [
    { key: "gross_margin_pct", label: "Gross margin" },
    { key: "net_margin_pct", label: "Net margin" },
  ],
};
const METRIC_LABELS: Record<string, string> = {
  current_ratio: "Current ratio",
  working_capital: "Working capital",
  sales: "Sales",
  gross_profit: "Gross profit",
  gross_margin_pct: "Gross margin",
  net_profit: "Net profit",
  net_margin_pct: "Net margin",
};
const MONEY_METRICS = new Set(["working_capital", "sales", "gross_profit", "net_profit"]);
const money = (value: number) => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(value);

export default function FinancialDashboard({ reportType }: { reportType: ReportType }) {
  const type = reportType;
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [dashboardLoaded, setDashboardLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [thresholdDraft, setThresholdDraft] = useState<Record<string, string>>({});

  const load = useCallback(async (selected: ReportType) => {
    setDashboardLoaded(false);
    try {
      const response = await apiFetch(`/api/financial/${selected}`);
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not load the financial report.");
      setDashboard(payload);
      setDashboardLoaded(true);
      setThresholdDraft(Object.fromEntries(Object.entries(payload.thresholds ?? {}).map(([key, value]) => [key, String(value)])));
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load the financial report.");
    }
  }, []);

  useEffect(() => { void load(type); }, [load, type]);

  async function importFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError("");
    setNotice("");
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await apiFetch(`/api/financial/${type}/import`, { method: "POST", body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Report import failed.");
      setDashboard(payload.dashboard);
      setThresholdDraft(Object.fromEntries(Object.entries(payload.dashboard.thresholds ?? {}).map(([key, value]) => [key, String(value)])));
      setNotice(`Imported ${file.name}.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Report import failed.");
    } finally {
      setBusy(false);
      event.target.value = "";
    }
  }

  async function cancelLatest() {
    if (!window.confirm("Cancel the latest import of this report type? The preceding snapshot will become active.")) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch(`/api/financial/${type}/latest`, { method: "DELETE" });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not cancel the latest report.");
      setDashboard(payload.dashboard);
      setNotice("Latest import cancelled. You can now upload a replacement.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not cancel the latest report.");
    } finally {
      setBusy(false);
    }
  }

  async function saveThreshold(metricKey: string) {
    const value = Number(thresholdDraft[metricKey]);
    if (!Number.isFinite(value)) {
      setError("Enter a valid numeric threshold.");
      return;
    }
    try {
      const response = await apiFetch("/api/financial-thresholds", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ metric_key: metricKey, threshold_value: value }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not save the threshold.");
      await load(type);
      setNotice("Threshold saved.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save the threshold.");
    }
  }

  const selected = REPORT_INFO[type];
  const metrics = dashboard?.report?.metrics ?? {};
  const thresholdKeys = type === "balance_sheet"
    ? ["current_ratio"]
    : type === "profit_loss"
      ? ["gross_margin_pct", "net_margin_pct", "debtor_concentration_pct"]
      : [];
  const statementItems = dashboard?.report?.items ?? [];
  const statementSides = type === "balance_sheet"
    ? {
        leftTitle: "Liabilities",
        rightTitle: "Assets",
        leftItems: statementItems.filter((item) => item.section === "liabilities"),
        rightItems: statementItems.filter((item) => item.section === "assets"),
      }
    : {
        leftTitle: "Expenses",
        rightTitle: "Income",
        leftItems: statementItems.filter((item) => item.section === "expenses"),
        rightItems: statementItems.filter((item) => item.section === "income"),
      };
  const statementRowCount = Math.max(statementSides.leftItems.length, statementSides.rightItems.length);
  const trendMetrics = type === "creditors" ? [] : TREND_METRICS[type];

  return (
    <main className="shell">
      <Sidebar
        activeKey={selected.navKey}
        status={dashboard?.snapshot ? "Report loaded" : dashboardLoaded ? "Awaiting report" : "Loading report"}
        statusNote={dashboard?.snapshot?.report_period || (dashboardLoaded ? "Import a Tally report" : "Checking saved reports")}
      />
      <section className="main">
        <header className="topbar">
          <div><a className="crumb" href="/">Workspace</a><span className="crumb-sep">/</span><b>{selected.title}</b></div>
          <div className="top-actions">
            {dashboard?.snapshot && <span className="sync-time">{dashboard.snapshot.report_period || dashboard.snapshot.source_name}</span>}
            {dashboard?.snapshot && <button className="cancel-import-button" onClick={() => void cancelLatest()} disabled={busy}>Cancel latest</button>}
            <label className={`upload-button ${busy || !dashboardLoaded ? "disabled" : ""}`}><span>＋</span>{busy ? "Importing…" : "Import report"}<input type="file" accept=".xlsx,.xlsm,.csv" onChange={importFile} disabled={busy || !dashboardLoaded} /></label>
          </div>
        </header>
        <div className="content">
          <div className="page-heading">
            <div><div className="eyebrow">{selected.eyebrow}</div><h1>{selected.title}<span className="heading-period">.</span></h1><p>{selected.description}</p></div>
            {dashboard?.snapshot && <div className="source-pill"><span />{dashboard.snapshot.source_name}</div>}
          </div>
          {error && <div className="alert error" role="alert"><b>Something needs attention</b><span>{error}</span></div>}
          {notice && <div className="alert success" role="status">{notice}</div>}
          {!dashboardLoaded ? (
            <section className="empty-state" role="status">
              <h2>{error ? "Report data is unavailable" : "Loading saved report…"}</h2>
              <p>{error ? "Check the backend connection, then retry. Saved report data has not been cleared." : "Checking for an existing report snapshot."}</p>
              {error && <button className="secondary-button" type="button" onClick={() => void load(type)}>Retry</button>}
            </section>
          ) : !dashboard?.snapshot || !dashboard.report ? (
            <section className="empty-state">
              <div className="empty-icon">↥</div><h2>Import a {type === "creditors" ? "Payables" : selected.title} report</h2>
              <p>Upload the matching Tally Excel report to save a dated snapshot. The report is used for analysis and comparisons; the original workbook remains the source of truth.</p>
              <label className={`upload-button ${busy ? "disabled" : ""}`}>{busy ? "Importing…" : "Choose a report"}<input type="file" accept=".xlsx,.xlsm,.csv" onChange={importFile} disabled={busy} /></label>
              <span className="format-note">Tally XLSX report · Imports are kept as separate snapshots</span>
            </section>
          ) : (
            <>
              {dashboard.alerts.length > 0 && <section className="financial-alerts" aria-label="Financial alerts">{dashboard.alerts.map((alert) => <div className="alert warning" role="status" key={alert.metric_key}><b>Threshold alert</b><span>{alert.message}{alert.value !== undefined && alert.threshold !== undefined ? ` (${formatMetric(alert.metric_key, alert.value)}; threshold ${formatMetric(alert.metric_key, alert.threshold)}).` : ""}</span></div>)}</section>}
              {type === "creditors" && dashboard.analysis ? (
                <>
                  <section className="metrics">
                    <Metric title="Total payables" value={money(dashboard.analysis.summary.total_payables)} note={`${dashboard.analysis.summary.supplier_count} suppliers`} />
                    <Metric title="Past due" value={dashboard.analysis.summary.overdue_total === null ? "—" : money(dashboard.analysis.summary.overdue_total)} note="Based on available Tally ageing buckets" />
                    <Metric title="Over 90 days" value={dashboard.analysis.summary.over_90_total === null ? "—" : money(dashboard.analysis.summary.over_90_total)} note="Supplier balances requiring review" />
                    <Metric title="Report rows" value={String(dashboard.analysis.summary.ledger_count)} note="Ledger accounts in this snapshot" />
                  </section>
                  {dashboard.analysis.priority.some((row) => row.overdue !== null) && (
                    <p className="bucket-approximation-note" role="note">
                      If this data uses the Tally Group Outstandings mapping, buckets are approximate: Under 29 days plus On Account becomes Current; the 1–30 app bucket is not provided and is shown as zero; 29–60 maps to 31–60, and 60–90 maps to 61–90. This is not bill-wise due-date ageing.
                    </p>
                  )}
                  <section className="panel financial-report-panel">
                    <PanelHeading eyebrow="PAYMENT PRIORITY" title="Supplier balances" />
                    <div className="table-scroll"><table><thead><tr><th>Supplier / ledger</th><th>Payable</th><th>Past due</th><th>Age risk</th></tr></thead>
                      <tbody>{dashboard.analysis.priority.slice(0, 100).map((row) => <tr key={row.ledger_name}><td>{row.ledger_name}</td><td>{money(row.total)}</td><td>{row.overdue === null ? "—" : money(row.overdue)}</td><td>{row.risk_score === null ? "—" : `${row.risk_score.toFixed(0)} / 100`}</td></tr>)}</tbody>
                    </table></div>
                  </section>
                  {!dashboard.analysis.priority.some((row) => row.overdue !== null) && <div className="alert warning"><b>Ageing detail unavailable</b><span>This creditor report only contains balances. Import a Tally Group Outstandings report with ageing buckets to calculate payment priorities.</span></div>}
                </>
              ) : (
                <>
                  <section className="metrics financial-metrics">
                    {Object.entries(metrics).filter(([, value]) => value !== null).map(([key, value]) => <Metric key={key} title={METRIC_LABELS[key] ?? key.replaceAll("_", " ")} value={formatMetric(key, value as number)} note="Calculated from the imported Tally statement" />)}
                  </section>
                  {type === "profit_loss" && <p className="financial-note">Tally already provides the statement itself. LedgerSense adds margin ratios, saved-snapshot trends, configurable threshold alerts, and debtor-concentration correlation.</p>}
                  {type === "balance_sheet" && <p className="financial-note">Current ratio and working capital are available only when the Tally report includes the required current-asset and current-liability subtotals.</p>}
                  <section className="panel financial-report-panel">
                    <PanelHeading eyebrow="SAVED SNAPSHOT · TALLY LAYOUT" title={dashboard.report.report_title} link={dashboard.report.report_period || undefined} />
                    <div className="table-scroll statement-table-scroll">
                      <table className="statement-table">
                        <thead><tr>
                          <th colSpan={2}>{statementSides.leftTitle}</th>
                          <th colSpan={2}>{statementSides.rightTitle}</th>
                        </tr><tr>
                          <th>Particulars</th><th>Amount</th>
                          <th>Particulars</th><th>Amount</th>
                        </tr></thead>
                        <tbody>
                          {Array.from({ length: statementRowCount }, (_, index) => {
                            const left = statementSides.leftItems[index];
                            const right = statementSides.rightItems[index];
                            return (
                              <tr key={index}>
                                <td>{left?.name ?? ""}</td><td className="statement-amount">{left ? formatStatementAmount(left) : ""}</td>
                                <td>{right?.name ?? ""}</td><td className="statement-amount">{right ? formatStatementAmount(right) : ""}</td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  </section>
                  <section className="panel financial-report-panel">
                    <PanelHeading
                      eyebrow="SNAPSHOT COMPARISON"
                      title={type === "balance_sheet" ? "Liquidity trends" : "Margin trends"}
                    />
                    {dashboard.trend_available ? (
                      <div className="table-scroll"><table><thead><tr><th>Report period</th>{trendMetrics.map((metric) => <th key={metric.key}>{metric.label}</th>)}</tr></thead><tbody>
                        {[...dashboard.history].reverse().map((row) => <tr key={row.id}><td>{row.report_period || new Date(row.imported_at).toLocaleDateString("en-IN")}</td>{trendMetrics.map(({ key }) => <td key={key}>{row.metrics[key] === null || row.metrics[key] === undefined ? "—" : `${formatMetric(key, row.metrics[key]!)}${row.changes[key] === undefined ? "" : ` (${row.changes[key] > 0 ? "+" : ""}${formatMetric(key, row.changes[key])})`}`}</td>)}</tr>)}
                      </tbody></table></div>
                    ) : <p className="financial-note">Trend comparisons require at least two imports covering different report periods. The current import is your baseline.</p>}
                  </section>
                  {thresholdKeys.length > 0 && <section className="panel financial-report-panel">
                    <PanelHeading eyebrow="CONFIGURABLE ALERTS" title="Ratio thresholds" />
                    <p className="financial-note">Thresholds are optional and unset until you choose them. Alerts compare the latest snapshot with your configured minimum.</p>
                    <div className="threshold-list">{thresholdKeys.map((key) => <label key={key} className="threshold-row"><span>{key === "debtor_concentration_pct" ? "Debtor concentration trigger (≥ %)" : `${METRIC_LABELS[key]} minimum${key.endsWith("_pct") ? " (%)" : ""}`}</span><input inputMode="decimal" value={thresholdDraft[key] ?? ""} placeholder="Not set" onChange={(event) => setThresholdDraft((current) => ({ ...current, [key]: event.target.value }))} /><button onClick={() => void saveThreshold(key)}>Save</button></label>)}</div>
                  </section>}
                </>
              )}
              <footer>Deterministic analysis from imported Tally data. Verify statement classifications and source figures before acting.</footer>
            </>
          )}
        </div>
      </section>
    </main>
  );
}

function Metric({ title, value, note }: { title: string; value: string; note: string }) {
  return <article className="metric-card"><div className="metric-top"><span>{title}</span></div><strong>{value}</strong><small>{note}</small></article>;
}

function PanelHeading({ eyebrow, title, link }: { eyebrow: string; title: string; link?: string }) {
  return <div className="panel-heading"><div><div className="eyebrow">{eyebrow}</div><h2>{title}</h2></div>{link && <span className="panel-link">{link}</span>}</div>;
}

function formatMetric(key: string, value: number) {
  if (key.endsWith("_pct") || key === "debtor_concentration_pct") return `${value.toFixed(2)}%`;
  if (key === "current_ratio") return `${value.toFixed(2)}×`;
  if (MONEY_METRICS.has(key)) return money(value);
  return value.toFixed(2);
}

function formatStatementAmount(item: ReportItem): string {
  if (item.amount !== undefined) return money(item.amount);
  if (item.total !== undefined) return money(item.total);
  return "";
}
