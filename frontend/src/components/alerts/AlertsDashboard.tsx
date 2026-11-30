"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Sidebar from "../navigation/Sidebar";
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

type AlertResponse = {
  insights: Insight[];
  source_details: Record<string, string>;
  available_sources: number;
  freshness_note: string;
};

type AlertFilter = "all" | "new" | "seen";

const STORAGE_KEY = "ledgersense:alerts:seen";
const SOURCES: Record<string, { label: string; href: string }> = {
  receivables: { label: "Receivables", href: "/receivables" },
  payables: { label: "Payables", href: "/payables" },
  inventory_ageing: { label: "Company inventory", href: "/stock" },
  customer_stock: { label: "Customer-held stock", href: "/stock" },
  balance_sheet: { label: "Balance Sheet", href: "/balance-sheet" },
  profit_loss: { label: "Profit & Loss", href: "/profit-loss" },
};

function parseFilter(value: string): AlertFilter {
  return value === "new" || value === "seen" ? value : "all";
}

export default function AlertsDashboard() {
  const [data, setData] = useState<AlertResponse | null>(null);
  const [seenKeys, setSeenKeys] = useState<string[]>([]);
  const [filter, setFilter] = useState<AlertFilter>("all");
  const [busy, setBusy] = useState(true);
  const [storageReady, setStorageReady] = useState(false);
  const [error, setError] = useState("");
  const [storageWarning, setStorageWarning] = useState("");

  const load = useCallback(async () => {
    setBusy(true);
    try {
      const response = await apiFetch("/api/insights");
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not load alerts.");
      setData(payload);
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load alerts.");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    try {
      const stored: unknown = JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? "[]");
      if (Array.isArray(stored) && stored.every((item) => typeof item === "string")) {
        setSeenKeys(stored);
      } else {
        setStorageWarning("Saved alert status is invalid. Alert status will be reset in this browser.");
      }
    } catch (reason) {
      console.warn("Could not restore alert status from this browser.", reason);
      setStorageWarning("Could not restore saved alert status from this browser.");
    } finally {
      setStorageReady(true);
    }
  }, []);

  useEffect(() => {
    if (!storageReady) return;
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(seenKeys));
    } catch (reason) {
      console.warn("Could not save alert status in this browser.", reason);
      setStorageWarning("Alert status could not be saved in this browser.");
    }
  }, [seenKeys, storageReady]);

  useEffect(() => { void load(); }, [load]);

  const seen = useMemo(() => new Set(seenKeys), [seenKeys]);
  const alerts = data?.insights ?? [];
  const alertItems = alerts.map((insight) => ({
    insight,
    key: insight.id,
  }));
  const unreadCount = alertItems.filter(({ key }) => !seen.has(key)).length;
  const visibleItems = alertItems.filter(({ key }) =>
    filter === "all" || (filter === "new" ? !seen.has(key) : seen.has(key)),
  );

  useEffect(() => {
    if (!storageReady || !data) return;
    const activeKeys = new Set(data.insights.map((insight) => insight.id));
    setSeenKeys((current) => current.filter((key) => activeKeys.has(key)));
  }, [data, storageReady]);

  function markSeen(key: string) {
    setSeenKeys((current) => current.includes(key) ? current : [...current, key]);
  }

  function markAllSeen() {
    setSeenKeys((current) => Array.from(new Set([...current, ...alertItems.map(({ key }) => key)])));
  }

  return (
    <main className="shell">
      <Sidebar
        activeKey="alerts"
        status={busy ? "Checking alerts" : `${unreadCount} new alert${unreadCount === 1 ? "" : "s"}`}
        statusNote="Based on imported reports"
      />
      <section className="main">
        <header className="topbar">
          <div><a className="crumb" href="/">Workspace</a><span className="crumb-sep">/</span><b>Alerts</b></div>
          <div className="top-actions">
            <button className="secondary-button" onClick={() => void load()} disabled={busy}>{busy ? "Refreshing…" : "Refresh alerts"}</button>
          </div>
        </header>
        <div className="content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">IN-APP ALERTS</div>
              <h1>Alerts<span className="heading-period">.</span></h1>
              <p>Review rule-based findings from your latest imported reports.</p>
            </div>
            <button className="secondary-button" onClick={markAllSeen} disabled={busy || unreadCount === 0}>
              Mark all as seen
            </button>
          </div>
          {error && <div className="alert error" role="alert"><b>Could not load alerts</b><span>{error}</span></div>}
          {storageWarning && <div className="alert warning" role="status">{storageWarning} Seen status is stored only in this browser.</div>}
          {data?.freshness_note && <p className="financial-note">{data.freshness_note}</p>}
          <section className="panel insight-panel" aria-label="Alert feed">
            <div className="panel-heading alerts-heading">
              <div>
                <div className="eyebrow">CURRENT FINDINGS</div>
                <h2>{busy ? "Checking imported reports…" : `${unreadCount} new · ${alerts.length} total`}</h2>
              </div>
              <label className="insight-filter">Show
                <select value={filter} onChange={(event) => setFilter(parseFilter(event.target.value))}>
                  <option value="all">All alerts</option>
                  <option value="new">New</option>
                  <option value="seen">Seen</option>
                </select>
              </label>
            </div>
            {!busy && !error && storageReady && alerts.length === 0 && (
              <div className="insight-empty">
                <b>No active alerts</b>
                <span>Import business reports to check for evidence-based findings. Missing data is not treated as zero risk.</span>
              </div>
            )}
            {!busy && !error && storageReady && alerts.length > 0 && visibleItems.length === 0 && (
              <div className="insight-empty">
                <b>{filter === "new" ? "You’re all caught up" : "No seen alerts yet"}</b>
                <span>{filter === "new" ? "There are no new findings from the latest imported reports." : "Alerts you mark as seen will appear here."}</span>
              </div>
            )}
            <div className="insight-list">
              {storageReady && visibleItems.map(({ insight, key }) => {
                const isSeen = seen.has(key);
                const source = SOURCES[insight.source] ?? { label: insight.source, href: "/" };
                return (
                  <article className={`insight-card alert-feed-card${isSeen ? " seen" : ""}`} key={key}>
                    <div className="insight-card-top">
                      <span className={`insight-priority ${insight.priority}`}>{insight.priority} priority</span>
                      <a href={source.href}>{source.label} ↗</a>
                    </div>
                    <div className="alert-feed-title">
                      <h3>{insight.title}</h3>
                      <span className={`alert-seen-state${isSeen ? " seen" : ""}`}>{isSeen ? "Seen" : "New"}</span>
                    </div>
                    <p className="insight-evidence">{insight.evidence}</p>
                    <div className="insight-action"><b>Suggested action</b><span>{insight.suggested_action}</span></div>
                    {insight.evidence_amount && (
                      <div className="insight-impact"><strong>{new Intl.NumberFormat("en-IN", {
                        style: "currency",
                        currency: "INR",
                        maximumFractionDigits: 0,
                      }).format(insight.evidence_amount.value)}</strong><span>{insight.evidence_amount.label}</span></div>
                    )}
                    {!isSeen && <button className="alert-mark-seen" onClick={() => markSeen(key)}>Mark as seen</button>}
                  </article>
                );
              })}
            </div>
          </section>
          <p className="financial-note">This feed reflects current rules applied to the latest imported snapshots; it is not a historical event log or a live monitor. Seen status is saved in this browser and does not sync across devices. Native browser push and WhatsApp delivery are not enabled.</p>
          <footer>Review source reports and business context before acting. Displayed balances are source values, not guaranteed savings or revenue.</footer>
        </div>
      </section>
    </main>
  );
}
