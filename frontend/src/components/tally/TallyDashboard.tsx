"use client";

import { useState } from "react";
import Sidebar from "../navigation/Sidebar";
import { apiFetch } from "../../lib/apiFetch";

type Preview = {
  status: "preview_only";
  company: string;
  ledger_count: number;
  snapshot_saved: false;
  ageing_available: false;
};

export default function TallyDashboard() {
  const [preview, setPreview] = useState<Preview | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function runPreview() {
    setBusy(true);
    setError("");
    setPreview(null);
    try {
      const response = await apiFetch("/api/tally/preview", { method: "POST" });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not check the Tally connection.");
      setPreview(payload);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not check the Tally connection.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="shell">
      <Sidebar
        activeKey="tally"
        status={preview ? "Preview verified" : "Manual preview"}
        statusNote={preview ? preview.company : "No automatic polling"}
      />
      <section className="main">
        <header className="topbar">
          <div><a className="crumb" href="/">Workspace</a><span className="crumb-sep">/</span><b>Tally connection</b></div>
        </header>
        <div className="content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">READ-ONLY TALLY ACCESS</div>
              <h1>Tally connection<span className="heading-period">.</span></h1>
              <p>Run a one-time, company-guarded preview of debtor-ledger availability.</p>
            </div>
          </div>
          {error && <div className="alert error" role="alert"><b>Preview blocked</b><span>{error}</span></div>}
          <section className="panel financial-report-panel">
            <div className="panel-heading">
              <div><div className="eyebrow">MANUAL CHECK</div><h2>Read-only debtor-ledger preview</h2></div>
            </div>
            <p className="panel-intro">
              This sends one Tally XML Export request when you click the button. It does not write to Tally,
              create a LedgerSense snapshot, or run in the background. The response must confirm the configured
              company before LedgerSense reports availability.
            </p>
            <div className="alert warning" role="note">
              This preview checks ledger balances only, not bill-wise ageing. Partner confirmation of Tally
              license/session impact is still required; read-only does not mean zero load or zero session impact.
            </div>
            <button className="secondary-button" type="button" onClick={() => void runPreview()} disabled={busy}>
              {busy ? "Checking Tally…" : "Check Tally connection"}
            </button>
            {preview && (
              <div className="alert success" role="status" style={{ marginTop: 16 }}>
                <b>Company verified: {preview.company}</b>
                <span>{preview.ledger_count} debtor ledgers returned. Nothing was saved; ageing is not included.</span>
              </div>
            )}
          </section>
        </div>
      </section>
    </main>
  );
}
