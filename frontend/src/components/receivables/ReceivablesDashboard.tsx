"use client";

import { ChangeEvent, useCallback, useEffect, useMemo, useState } from "react";
import Sidebar from "../navigation/Sidebar";
//import { useIstGreeting } from "../../lib/useIstGreeting"; --- IGNORE ---
import { apiFetch } from "../../lib/apiFetch";

type Bucket = { key: string; label: string; amount: number };
type Customer = { party_name: string; total: number; ledgers: number; concentration_pct: number; risk_score: number | null };
type Ledger = {
  ledger_name: string;
  party_name: string;
  total: number;
  risk_score: number | null;
  overdue: number;
  buckets: Record<string, number>;
};
type Analysis = {
  summary: { total_receivables: number; customer_count: number; ledger_count: number; overdue_total: number; over_90_total: number };
  ageing: Bucket[];
  ageing_available: boolean;
  customers: Customer[];
  priority: Ledger[];
  anomalies: { ledger_name: string; message: string; overdue: number }[];
  ledgers: Ledger[];
};
type Dashboard = {
  snapshot: { id: number; created_at: string; source_name: string } | null;
  analysis: Analysis | null;
  history: { id: number; created_at: string; source_name: string }[];
};

const money = (amount: number) => new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", maximumFractionDigits: 0,
}).format(amount);
const date = (value: string) => new Date(value).toLocaleString("en-IN", {
  day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit",
});

export default function ReceivablesDashboard() {
  // const greeting = useIstGreeting();
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [dashboardLoaded, setDashboardLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [editing, setEditing] = useState<string | null>(null);
  const [groupName, setGroupName] = useState("");

  const loadDashboard = useCallback(async () => {
    try {
      const response = await apiFetch("/api/dashboard");
      if (!response.ok) throw new Error("Could not load dashboard data.");
      setDashboard(await response.json());
      setDashboardLoaded(true);
      setError("");
    } catch {
      setError("Can't reach the LedgerSense API. Check the backend connection or sign in again.");
    }
  }, []);

  useEffect(() => { void loadDashboard(); }, [loadDashboard]);

  async function importFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError("");
    setNotice("");
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await apiFetch("/api/import", { method: "POST", body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Import failed.");
      setDashboard(payload.dashboard);
      setNotice(`Imported ${file.name} successfully.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Import failed.");
    } finally {
      setBusy(false);
      event.target.value = "";
    }
  }

  async function saveGroup(ledgerName: string) {
    if (!groupName.trim()) return;
    setError("");
    try {
      const response = await apiFetch("/api/groups", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ledger_name: ledgerName, party_name: groupName.trim() }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not save customer group.");
      setDashboard(payload);
      setEditing(null);
      setGroupName("");
      setNotice("Customer group saved.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save customer group.");
    }
  }

  async function cancelLatestImport() {
    if (!window.confirm("Cancel the latest debtor import? Its previous snapshot will become active.")) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/api/import/latest", { method: "DELETE" });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not cancel the latest debtor import.");
      setDashboard(payload.dashboard);
      setNotice("Latest debtor import cancelled. You can now import a replacement report.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not cancel the latest debtor import.");
    } finally {
      setBusy(false);
    }
  }

  const analysis = dashboard?.analysis;
  const maxAge = useMemo(() => Math.max(1, ...(analysis?.ageing.map((item) => item.amount) ?? [])), [analysis]);

  return (
    <main className="shell">
      <Sidebar
        activeKey="receivables"
        status={dashboard?.snapshot ? "Snapshot loaded" : dashboardLoaded ? "Awaiting data" : "Loading receivables"}
        statusNote={dashboard?.snapshot ? "Imported file" : dashboardLoaded ? "Upload a Tally export" : "Checking saved reports"}
      />

      <section className="main">
        <header className="topbar">
          <div><span className="crumb">Workspace</span><span className="crumb-sep">/</span><b>Receivables</b></div>
          <div className="top-actions">
            {dashboard?.snapshot && <span className="sync-time">Last imported {date(dashboard.snapshot.created_at)}</span>}
            {dashboard?.snapshot && <button className="cancel-import-button" onClick={() => void cancelLatestImport()} disabled={busy}>Cancel latest</button>}
            <label className={`upload-button ${busy ? "disabled" : ""}`}>
              <span>＋</span> {busy ? "Importing…" : "Import report"}
              <input type="file" accept=".csv,.xlsx,.xlsm" onChange={importFile} disabled={busy || !dashboardLoaded} />
            </label>
          </div>
        </header>

        <div className="content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">RECEIVABLES INTELLIGENCE</div>
              <h1>Receivables overviewf</h1>
              <p>A clear view of what’s owed, what’s at risk, and what needs your attention.</p>
            </div>
            {dashboard?.snapshot && <div className="source-pill"><span /> {dashboard.snapshot.source_name}</div>}
          </div>

          {error && <div className="alert error" role="alert"><b>Something needs attention</b><span>{error}</span></div>}
          {notice && <div className="alert success" role="status">{notice}</div>}
          {analysis && !analysis.ageing_available && (
            <div className="alert warning" role="status">
              <b>Ageing detail is missing</b>
              <span>This import has balances but no ageing buckets. Past-due totals and age-risk scores are unavailable; import an ageing report for collection priorities.</span>
            </div>
          )}

          {!dashboardLoaded ? (
            <section className="empty-state" role="status">
              <h2>{error ? "Receivables data is unavailable" : "Loading your receivables…"}</h2>
              <p>{error ? "Check the backend connection, then retry. Your saved reports have not been cleared." : "Checking for your saved reports."}</p>
              {error && <button className="secondary-button" type="button" onClick={() => void loadDashboard()}>Retry</button>}
            </section>
          ) : !analysis ? (
            <section className="empty-state">
              <div className="empty-icon">↥</div>
              <h2>Bring your receivables into focus</h2>
              <p>Upload a Tally ageing report to see customer concentration, collection priorities, and ageing anomalies.</p>
              <label className={`upload-button ${busy ? "disabled" : ""}`}>
                {busy ? "Importing…" : "Choose a report"}
                <input type="file" accept=".csv,.xlsx,.xlsm" onChange={importFile} disabled={busy} />
              </label>
              <span className="format-note">CSV or XLSX · Ledger name and outstanding amount required</span>
            </section>
          ) : (
            <>
              <section className="metrics">
                <Metric title="Total receivables" value={money(analysis.summary.total_receivables)} note={`${analysis.summary.customer_count} customer groups`} icon="₹" accent="green" />
                <Metric title="Past due" value={analysis.ageing_available ? money(analysis.summary.overdue_total ?? 0) : "—"} note={analysis.ageing_available ? `${ratio(analysis.summary.overdue_total ?? 0, analysis.summary.total_receivables)} of receivables` : "Ageing data unavailable"} icon="◷" accent="amber" />
                <Metric title="Over 90 days" value={analysis.ageing_available ? money(analysis.summary.over_90_total ?? 0) : "—"} note={analysis.ageing_available ? "Needs a closer look" : "Ageing data unavailable"} icon="!" accent="rose" />
                <Metric title="Ledgers analysed" value={analysis.summary.ledger_count.toLocaleString("en-IN")} note="Across all customer accounts" icon="▤" accent="blue" />
              </section>

              <div className="dashboard-grid">
                <section className="panel concentration-panel" id="concentration">
                  <PanelHeading eyebrow="EXPOSURE" title="Customer concentration" link="See all groups" />
                  <p className="panel-intro">Who makes up the largest share of your outstanding balance.</p>
                  <div className="customer-list">
                    {analysis.customers.slice(0, 5).map((customer, index) => (
                      <div className="customer-row" key={customer.party_name}>
                        <div className={`avatar avatar-${index % 5}`}>{initials(customer.party_name)}</div>
                        <div className="customer-info"><b>{customer.party_name}</b><span>{customer.ledgers} {customer.ledgers === 1 ? "ledger" : "ledgers"}</span></div>
                        <div className="customer-value"><b>{money(customer.total)}</b><span>{customer.concentration_pct.toFixed(1)}%</span></div>
                        <div className="share-track"><span style={{ width: `${Math.min(customer.concentration_pct, 100)}%` }} /></div>
                      </div>
                    ))}
                  </div>
                </section>

                <section className="panel ageing-panel" id="ageing">
                  <PanelHeading eyebrow="AGE PROFILE" title="Ageing breakdown" />
                  <p className="panel-intro">Outstanding amount by time past due.</p>
                  {analysis.ageing_available ? (
                    <>
                      <div className="age-bars">
                        {analysis.ageing.map((item) => (
                          <div className="age-row" key={item.key}>
                            <span>{item.label}</span>
                            <div className="age-track"><span className={`age-fill age-${item.key}`} style={{ width: `${Math.max(item.amount ? 4 : 0, item.amount / maxAge * 100)}%` }} /></div>
                            <b>{money(item.amount)}</b>
                          </div>
                        ))}
                      </div>
                      <p className="bucket-approximation-note" role="note">
                        If this data uses the Tally Group Outstandings mapping, buckets are approximate: Under 29 days plus On Account becomes Current; the 1–30 app bucket is not provided and is shown as zero; 29–60 maps to 31–60, and 60–90 maps to 61–90. This is not bill-wise due-date ageing.
                      </p>
                      <div className="age-total"><span>Past due total</span><b>{money(analysis.summary.overdue_total ?? 0)}</b></div>
                    </>
                  ) : <div className="missing-ageing">Ageing bucket columns were not included in this file. Upload an aged receivables report to see this breakdown.</div>}
                </section>
              </div>

              <section className="panel priority-panel" id="priority">
                <PanelHeading eyebrow="COLLECTION FOCUS" title="Priority accounts" link="Ranked by ageing risk" />
                <p className="panel-intro">{analysis.ageing_available ? "A 0–100 age-risk score weighted by how long balances have been outstanding. It is a prioritisation signal, not a credit decision." : "Age-risk cannot be calculated without ageing buckets. Accounts are listed by outstanding balance."}</p>
                <div className="table-scroll">
                  <table>
                    <thead><tr><th>Customer / ledger</th><th>Total outstanding</th><th>Past due</th><th>Age risk</th><th>Group</th></tr></thead>
                    <tbody>
                      {analysis.priority.slice(0, 8).map((ledger) => (
                        <tr key={ledger.ledger_name}>
                          <td><div className="ledger-name"><span className="ledger-icon">{initials(ledger.ledger_name)}</span><b>{ledger.ledger_name}</b></div></td>
                          <td>{money(ledger.total)}</td><td>{money(ledger.overdue)}</td>
                          <td><span className={`risk-badge ${ledger.risk_score === null ? "risk-na" : ledger.risk_score >= 70 ? "risk-high" : ledger.risk_score >= 35 ? "risk-medium" : "risk-low"}`}>{ledger.risk_score === null ? "Not available" : <><i />{ledger.risk_score.toFixed(0)} / 100</>}</span></td>
                          <td>
                            {editing === ledger.ledger_name ? (
                              <div className="group-edit">
                                <input value={groupName} onChange={(event) => setGroupName(event.target.value)} aria-label={`Group for ${ledger.ledger_name}`} onKeyDown={(event) => { if (event.key === "Enter") void saveGroup(ledger.ledger_name); }} />
                                <button onClick={() => void saveGroup(ledger.ledger_name)}>Save</button>
                              </div>
                            ) : (
                              <button className="group-button" onClick={() => { setEditing(ledger.ledger_name); setGroupName(ledger.party_name); }} title="Edit persistent customer group">{ledger.party_name}<span>✎</span></button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="panel anomaly-panel" id="anomalies">
                <PanelHeading eyebrow="RULE-BASED CHECKS" title="Anomalies" />
                {analysis.anomalies.length ? (
                  <div className="anomaly-list">{analysis.anomalies.map((item) => (
                    <div className="anomaly-item" key={item.ledger_name}>
                      <span className="anomaly-icon">!</span><div><b>{item.message}</b><span>{item.ledger_name} has {money(item.overdue)} in overdue buckets.</span></div>
                      <span className="anomaly-severity">Review</span>
                    </div>
                  ))}</div>
                ) : <div className="all-clear"><span>✓</span> No cash ledgers with aged balances found in this report.</div>}
              </section>

              {dashboard.history.length > 0 && (
                <div className="history-note">Snapshot history saved to Supabase · {dashboard.history.length} {dashboard.history.length === 1 ? "import" : "imports"}</div>
              )}
            </>
          )}
          <footer>LedgerSense computes all financial metrics deterministically from your uploaded report. Review source figures before acting.</footer>
        </div>
      </section>
    </main>
  );
}

function Metric({ title, value, note, icon, accent }: { title: string; value: string; note: string; icon: string; accent: string }) {
  return <article className="metric-card"><div className="metric-top"><span>{title}</span><span className={`metric-icon ${accent}`}>{icon}</span></div><strong>{value}</strong><small>{note}</small></article>;
}

function PanelHeading({ eyebrow, title, link }: { eyebrow: string; title: string; link?: string }) {
  return <div className="panel-heading"><div><div className="eyebrow">{eyebrow}</div><h2>{title}</h2></div>{link && <span className="panel-link">{link} <b>↗</b></span>}</div>;
}

function ratio(part: number, total: number) {
  return total ? `${(part / total * 100).toFixed(1)}%` : "0%";
}

function initials(value: string) {
  return value.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}
