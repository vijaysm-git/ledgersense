"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import Sidebar from "../navigation/Sidebar";
import { apiFetch } from "../../lib/apiFetch";
import { useIstGreeting } from "../../lib/useIstGreeting";

type Insight = {
  id: string;
  title: string;
  evidence: string;
  suggested_action: string;
  priority: "high" | "medium" | "low";
  source: string;
};

type HomeSummary = {
  insights: Insight[];
  source_status: Record<string, boolean>;
  source_details: Record<string, string>;
  coverage_notes: string[];
  available_sources: number;
  freshness_note: string;
  executive_summary: {
    receivables: BalanceSummary;
    payables: BalanceSummary;
    current_ratio: { available: boolean; value: number | null };
    gross_margin_pct: { available: boolean; value: number | null };
    inventory_over_90_value: { available: boolean; value: number | null };
  };
};

type BalanceSummary = {
  available: boolean;
  total: number | null;
  overdue: number | null;
  ageing_available: boolean;
};

const number = (value: number, maximumFractionDigits = 2) => new Intl.NumberFormat("en-IN", {
  maximumFractionDigits,
}).format(value);
const money = (value: number) => new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
}).format(value);

const sources = [
  { key: "receivables", label: "Receivables", href: "/receivables" },
  { key: "payables", label: "Payables", href: "/payables" },
  { key: "inventory_ageing", label: "Company inventory", href: "/stock" },
  { key: "customer_stock", label: "Customer-held stock", href: "/stock" },
  { key: "balance_sheet", label: "Balance Sheet", href: "/balance-sheet" },
  { key: "profit_loss", label: "Profit & Loss", href: "/profit-loss" },
];

const destinations = [
  {
    title: "Receivables",
    description: "Review customer balances, ageing, concentration, and collection priorities.",
    href: "/receivables",
    icon: "↙",
    group: "Collections",
  },
  {
    title: "Insights & suggestions",
    description: "See evidence-backed opportunities and risks across imported reports.",
    href: "/insights",
    icon: "✦",
    group: "Business insights",
  },
  {
    title: "Payables",
    description: "Review supplier balances, ageing, and payment priorities.",
    href: "/payables",
    icon: "↗",
    group: "Payments",
  },
  {
    title: "Inventory",
    description: "Monitor stock ageing, customer-held stock, and movement history.",
    href: "/stock",
    icon: "▦",
    group: "Operations",
  },
  {
    title: "Balance Sheet",
    description: "Check liquidity and working-capital signals from your Tally report.",
    href: "/balance-sheet",
    icon: "▤",
    group: "Financial statements",
  },
  {
    title: "Profit & Loss",
    description: "Track gross and net margins, report trends, and configured thresholds.",
    href: "/profit-loss",
    icon: "₹",
    group: "Financial statements",
  },
];

export default function HomeDashboard() {
  const greeting = useIstGreeting();
  const [summary, setSummary] = useState<HomeSummary | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");

  const loadSummary = useCallback(async () => {
    setBusy(true);
    try {
      const response = await apiFetch("/api/insights");
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not load the business summary.");
      setSummary(payload);
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load the business summary.");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => { void loadSummary(); }, [loadSummary]);

  const availableSources = sources.filter((source) => summary?.source_status[source.key]);
  const topActions = (summary?.insights ?? []).slice(0, 3);
  const businessMetrics = summary?.executive_summary;
  const metricCards = [
    {
      label: "Receivables",
      value: businessMetrics?.receivables.available && businessMetrics.receivables.total !== null
        ? money(businessMetrics.receivables.total)
        : "Not imported",
      note: businessMetrics?.receivables.available
        ? businessMetrics.receivables.ageing_available && businessMetrics.receivables.overdue !== null
          ? `Overdue: ${money(businessMetrics.receivables.overdue)}`
          : "Ageing detail unavailable"
        : "Import a debtor report",
      href: "/receivables",
    },
    {
      label: "Payables",
      value: businessMetrics?.payables.available && businessMetrics.payables.total !== null
        ? money(businessMetrics.payables.total)
        : "Not imported",
      note: businessMetrics?.payables.available
        ? businessMetrics.payables.ageing_available && businessMetrics.payables.overdue !== null
          ? `Overdue: ${money(businessMetrics.payables.overdue)}`
          : "Ageing detail unavailable"
        : "Import a creditor report",
      href: "/payables",
    },
    {
      label: "Current ratio",
      value: businessMetrics?.current_ratio.available && businessMetrics.current_ratio.value !== null
        ? `${number(businessMetrics.current_ratio.value)}×`
        : "Unavailable",
      note: summary?.source_status.balance_sheet
        ? "Required subtotals may be unavailable"
        : "Import a Balance Sheet",
      href: "/balance-sheet",
    },
    {
      label: "Gross margin",
      value: businessMetrics?.gross_margin_pct.available && businessMetrics.gross_margin_pct.value !== null
        ? `${number(businessMetrics.gross_margin_pct.value, 1)}%`
        : "Unavailable",
      note: summary?.source_status.profit_loss
        ? "Gross-margin source values may be unavailable"
        : "Import a Profit & Loss report",
      href: "/profit-loss",
    },
    {
      label: "Inventory over 90 days",
      value: businessMetrics?.inventory_over_90_value.available
        && businessMetrics.inventory_over_90_value.value !== null
        ? money(businessMetrics.inventory_over_90_value.value)
        : "Not imported",
      note: summary?.source_status.inventory_ageing
        ? "Source book value, not a forecast"
        : "Import a Tally stock-ageing report",
      href: "/stock",
    },
  ];

  return (
    <main className="shell">
      <Sidebar activeKey="home" />
      <section className="main">
        <header className="topbar">
          <div><span className="crumb">Workspace</span><span className="crumb-sep">/</span><b>Home</b></div>
          <button className="upload-button" onClick={() => void loadSummary()} disabled={busy}>
            {busy ? "Refreshing…" : "Refresh summary"}
          </button>
        </header>
        <div className="content home-content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">LEDGERSENSE WORKSPACE</div>
              <h1>{greeting}<span className="heading-period">.</span></h1>
              <p>A joined-up view of the reports you have imported, with evidence-linked actions to review.</p>
            </div>
          </div>

          {error && <div className="alert error" role="alert"><b>Summary unavailable</b><span>{error}</span></div>}
          <section className="home-executive-summary" aria-label="Key business metrics">
            {metricCards.map((metric) => (
              <Link className="home-executive-metric panel" href={metric.href} key={metric.label}>
                <span>{metric.label}</span>
                <strong>{busy ? "…" : error ? "Unavailable" : metric.value}</strong>
                <small>{busy ? "Loading imported reports" : error ? "Summary could not be loaded" : metric.note}</small>
              </Link>
            ))}
          </section>
          <section className="home-summary-metrics" aria-label="Business summary">
            <article className="home-summary-card panel">
              <span>Report sources available</span>
              <strong>{busy ? "…" : `${number(availableSources.length)} / ${number(sources.length)}`}</strong>
              <small>Imported report categories</small>
            </article>
            <article className="home-summary-card panel">
              <span>Actions to review</span>
              <strong>{busy ? "…" : number(summary?.insights.length ?? 0)}</strong>
              <small>Evidence-based prompts</small>
            </article>
            <article className="home-summary-card panel">
              <span>High-priority actions</span>
              <strong>{busy ? "…" : number(summary?.insights.filter((item) => item.priority === "high").length ?? 0)}</strong>
              <small>From currently available reports</small>
            </article>
          </section>

          <section className="panel home-overview-panel" aria-label="Reports and actions overview">
            <div className="panel-heading">
              <div><div className="eyebrow">BUSINESS PULSE</div><h2>What needs your attention</h2></div>
              <Link className="panel-link" href="/insights">All insights <b>→</b></Link>
            </div>
            {summary?.freshness_note && <p className="home-freshness-note">{summary.freshness_note}</p>}
            {summary?.coverage_notes.length ? (
              <div className="coverage-notes">
                <b>Data coverage notes</b>
                {summary.coverage_notes.map((note) => <span key={note}>{note}</span>)}
              </div>
            ) : null}
            <div className="home-source-grid" aria-label="Report availability">
              {sources.map((source) => {
                const available = summary?.source_status[source.key] ?? false;
                return (
                  <Link className={`home-source${available ? " available" : ""}`} href={source.href} key={source.key}>
                    <span className="home-source-indicator" aria-hidden="true" />
                    <span><b>{source.label}</b><small>{available ? summary?.source_details[source.key] || "Report available" : "Not imported"}</small></span>
                    <span className="home-source-arrow" aria-hidden="true">→</span>
                  </Link>
                );
              })}
            </div>
            {busy && <p className="home-summary-state" role="status">Checking imported reports…</p>}
            {!busy && !error && availableSources.length === 0 && (
              <div className="insight-empty">
                <b>Set up your first business report</b>
                <span>Start with a Tally debtor ageing export. LedgerSense uses imported snapshots; it does not connect to Tally automatically yet.</span>
                <div className="home-onboarding-actions">
                  <Link className="upload-button" href="/receivables">Import receivables report</Link>
                  <Link className="panel-link" href="/payables">Add a creditor report →</Link>
                </div>
              </div>
            )}``
            {!busy && !error && availableSources.length > 0 && topActions.length === 0 && (
              <div className="insight-empty">
                <b>No configured actions were triggered</b>
                <span>This is not an all-clear: review available reports and data coverage before deciding.</span>
              </div>
            )}
            {topActions.length > 0 && (
              <div className="home-action-list">
                {topActions.map((action) => (
                  <article className="home-action" key={action.id}>
                    <span className={`insight-priority ${action.priority}`}>{action.priority} priority</span>
                    <div><h3>{action.title}</h3><p>{action.evidence}</p><small>{action.suggested_action}</small></div>
                  </article>
                ))}
              </div>
            )}
          </section>

          <div className="home-destinations-heading">
            <div><div className="eyebrow">WORKSPACE</div><h2>Explore business areas</h2></div>
          </div>
          <section className="home-destinations" aria-label="Business areas">
            {destinations.map((destination) => (
              <Link className="home-destination panel" href={destination.href} key={destination.href}>
                <div className="home-destination-top">
                  <span className="home-destination-icon" aria-hidden="true">{destination.icon}</span>
                  <span className="eyebrow">{destination.group}</span>
                </div>
                <h2>{destination.title}</h2>
                <p>{destination.description}</p>
                <span className="home-destination-link">Open {destination.title} <span aria-hidden="true">→</span></span>
              </Link>
            ))}
          </section>
          <p className="home-footnote">Amounts remain in their source modules. This overview uses imported snapshots only; missing reports are never treated as zero risk or as an all-clear.</p>
        </div>
      </section>
    </main>
  );
}
