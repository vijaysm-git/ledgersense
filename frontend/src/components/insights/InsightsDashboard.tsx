"use client";

import { useCallback, useEffect, useState } from "react";
import Sidebar from "../navigation/Sidebar";
import { usePersistentViewState } from "../../lib/usePersistentViewState";
import { apiFetch } from "../../lib/apiFetch";

type Insight = {
  id: string;
  title: string;
  evidence: string;
  suggested_action: string;
  priority: "high" | "medium" | "low";
  source: string;
  evidence_amount?: { value: number; label: string };
};
type InsightResponse = {
  insights: Insight[];
  source_status: Record<string, boolean>;
  source_details: Record<string, string>;
  coverage_notes: string[];
  available_sources: number;
  freshness_note: string;
};

const SOURCES: Record<string, { label: string; href: string }> = {
  receivables: { label: "Receivables", href: "/#priority" },
  payables: { label: "Payables", href: "/payables" },
  inventory_ageing: { label: "Company inventory", href: "/stock" },
  customer_stock: { label: "Customer-held stock", href: "/stock" },
  balance_sheet: { label: "Balance Sheet", href: "/balance-sheet" },
  profit_loss: { label: "Profit & Loss", href: "/profit-loss" },
};
const SOURCE_ORDER = ["receivables", "payables", "inventory_ageing", "customer_stock", "balance_sheet", "profit_loss"];
const money = (value: number) => new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
}).format(value);

export default function InsightsDashboard() {
  const [data, setData] = useState<InsightResponse | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [viewState, setViewState, viewStateReady] = usePersistentViewState("insights", { priority: "all" });
  const filter = viewState.priority;

  const load = useCallback(async () => {
    setBusy(true);
    try {
      const response = await apiFetch("/api/insights");
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not load business insights.");
      setData(payload);
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load business insights.");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const insights = (data?.insights ?? []).filter((item) => filter === "all" || item.priority === filter);
  const hasAnySource = (data?.available_sources ?? 0) > 0;

  return (
    <main className="shell">
      <Sidebar activeKey="insights" status={busy ? "Checking reports" : hasAnySource ? "Reports analyzed" : "Awaiting reports"} statusNote={hasAnySource ? `${data?.available_sources} data sources available` : "Import business reports"} />
      <section className="main">
        <header className="topbar">
          <div><a className="crumb" href="/">Workspace</a><span className="crumb-sep">/</span><b>Insights & suggestions</b></div>
          <div className="top-actions"><button className="secondary-button" onClick={() => void load()} disabled={busy}>{busy ? "Refreshing…" : "Refresh insights"}</button></div>
        </header>
        <div className="content">
          <div className="page-heading">
            <div><div className="eyebrow">EVIDENCE-BASED ACTIONS</div><h1>Insights & suggestions<span className="heading-period">.</span></h1><p>Specific actions from your imported reports—not a reprint of the books.</p></div>
          </div>
          {error && <div className="alert error" role="alert"><b>Something needs attention</b><span>{error}</span></div>}
          <section className="insight-source-strip" aria-label="Analyzed data sources">
            {SOURCE_ORDER.map((key) => (
              <span key={key} className={data?.source_status[key] ? "insight-source available" : "insight-source"}>
                <i />{SOURCES[key].label}{data?.source_status[key]
                  ? ` · ${data.source_details[key] || "loaded"}`
                  : " · not imported"}
              </span>
            ))}
          </section>
          {data?.freshness_note && <p className="financial-note">{data.freshness_note}</p>}
          {!!data?.coverage_notes.length && <section className="coverage-notes" aria-label="Data coverage notes">
            <b>Evidence gaps</b>
            {data.coverage_notes.map((note) => <span key={note}>{note}</span>)}
          </section>}
          <section className="panel insight-panel">
            <div className="panel-heading">
              <div><div className="eyebrow">RECOMMENDED NEXT STEPS</div><h2>{busy ? "Analyzing available reports…" : `${insights.length} actions to review`}</h2></div>
              <label className="insight-filter">Priority
                <select value={filter} onChange={(event) => setViewState("priority", event.target.value)}>
                  <option value="all">All</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option>
                </select>
              </label>
            </div>
            {!busy && !error && !hasAnySource && (
              <div className="insight-empty"><b>No business data imported yet</b><span>Import debtor, creditor, stock, or financial statement reports to receive evidence-based actions.</span></div>
            )}
            {!busy && !error && hasAnySource && insights.length === 0 && (
              <div className="insight-empty"><b>No rule-based actions match this view</b><span>{filter === "all" ? "No configured insight rules were triggered by the available snapshots." : `No ${filter}-priority action was triggered. Other priorities may have actions.`}</span></div>
            )}
            <div className="insight-list">
              {insights.map((insight) => (
                <article className="insight-card" key={insight.id}>
                  <div className="insight-card-top">
                    <span className={`insight-priority ${insight.priority}`}>{insight.priority} priority</span>
                    <a href={SOURCES[insight.source]?.href ?? "/"}>{SOURCES[insight.source]?.label ?? insight.source} ↗</a>
                  </div>
                  <h3>{insight.title}</h3>
                  <p className="insight-evidence">{insight.evidence}</p>
                  <div className="insight-action"><b>Suggested action</b><span>{insight.suggested_action}</span></div>
                  {insight.evidence_amount && <div className="insight-impact"><strong>{money(insight.evidence_amount.value)}</strong><span>{insight.evidence_amount.label}</span></div>}
                </article>
              ))}
            </div>
          </section>
          <p className="financial-note">Recommendations are deterministic prompts based on the latest imported data, not forecasts or financial advice. Displayed amounts describe source balances or book values; they are not guaranteed savings or revenue.</p>
          <footer>Review source reports and business context before acting. Missing reports are shown explicitly and are never treated as zero risk.</footer>
        </div>
      </section>
    </main>
  );
}
