"use client";

import { ChangeEvent, FormEvent, useCallback, useEffect, useState } from "react";
import Sidebar from "../../components/navigation/Sidebar";
import { usePersistentViewState } from "../../lib/usePersistentViewState";
import { apiFetch } from "../../lib/apiFetch";

type StockPosition = {
  customer_name: string;
  item_name: string;
  item_code: string;
  unit: string;
  quantity: number;
  ageing: Record<string, number>;
  last_activity: string;
  inactive_days: number;
  is_deadstock: boolean;
};
type StockMovement = {
  id: number;
  movement_date: string;
  customer_name: string;
  item_name: string;
  item_code: string;
  movement_type: "issue" | "consumption" | "return";
  quantity: number;
  unit: string;
  reference: string;
  notes: string;
};
type StockAgeingItem = {
  item_name: string;
  total_quantity: number;
  under_60_quantity: number;
  under_60_value: number;
  days_60_90_quantity: number;
  days_60_90_value: number;
  over_90_quantity: number;
  over_90_value: number;
  negative_stock_quantity: number;
};
type StockDashboard = {
  summary: {
    position_count: number;
    customer_count: number;
    deadstock_count: number;
    movement_count: number;
    import_count: number;
  };
  deadstock_days: number;
  ageing: { key: string; label: string; positions: number }[];
  positions: StockPosition[];
  inventory_ageing: {
    report: {
      source_name: string;
      report_title: string;
      report_period: string;
      item_count: number;
    };
    summary: Omit<StockAgeingItem, "item_name">;
  } | null;
};
type StockInventory = {
  report: {
    source_name: string;
    report_title: string;
    report_period: string;
    item_count: number;
  } | null;
  summary?: Omit<StockAgeingItem, "item_name">;
  items: StockAgeingItem[];
  total: number;
  limit: number;
  offset: number;
};

const ageKeys = ["0_30", "31_60", "61_90", "over_90"];
const quantity = (value: number, unit: string) =>
  `${new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(value)} ${unit}`;
const number = (value: number) =>
  new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(value);
const money = (value: number) => new Intl.NumberFormat("en-IN", {
  style: "currency", currency: "INR", maximumFractionDigits: 0,
}).format(value);
const formatDate = (value: string) => new Date(`${value}T00:00:00`).toLocaleDateString("en-IN", {
  day: "numeric", month: "short", year: "numeric",
});

export default function StockPage() {
  const [dashboard, setDashboard] = useState<StockDashboard | null>(null);
  const [dashboardLoaded, setDashboardLoaded] = useState(false);
  const [inventory, setInventory] = useState<StockInventory | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [viewState, setViewState, viewStateReady] = usePersistentViewState("inventory", {
    search: "",
    inventorySearch: "",
    movementOffset: "0",
    inventoryOffset: "0",
  });
  const search = viewState.search;
  const inventorySearch = viewState.inventorySearch;
  const [thresholdInput, setThresholdInput] = useState("90");
  const [activity, setActivity] = useState<StockMovement[]>([]);
  const [activityTotal, setActivityTotal] = useState(0);
  const [activityOffset, setActivityOffset] = useState(0);
  const [historyBusy, setHistoryBusy] = useState(false);
  const [inventoryBusy, setInventoryBusy] = useState(false);

  const loadMovementHistory = useCallback(async (offset = 0, append = false) => {
    setHistoryBusy(true);
    try {
      const response = await apiFetch(`/api/stock/movements?limit=50&offset=${offset}`);
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not load stock movement history.");
      setActivity((current) => append ? [...current, ...payload.movements] : payload.movements);
      setActivityTotal(payload.total);
      setActivityOffset(offset + payload.movements.length);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load stock movement history.");
    } finally {
      setHistoryBusy(false);
    }
  }, []);

  const loadInventory = useCallback(async (offset = 0, append = false, search = "") => {
    setInventoryBusy(true);
    try {
      const query = new URLSearchParams({ limit: "100", offset: String(offset), search });
      const response = await apiFetch(`/api/stock/inventory?${query}`);
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not load Tally inventory ageing.");
      setInventory((current) => ({
        ...payload,
        items: append && current ? [...current.items, ...payload.items] : payload.items,
      }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load Tally inventory ageing.");
    } finally {
      setInventoryBusy(false);
    }
  }, []);

  const loadDashboard = useCallback(async () => {
    try {
      const response = await apiFetch("/api/stock/dashboard");
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not load stock monitoring data.");
      setDashboard(payload);
      setDashboardLoaded(true);
      setThresholdInput(String(payload.deadstock_days));
      setError("");
    } catch (reason) {
      setDashboardLoaded(false);
      setError(reason instanceof Error ? reason.message : "Can't reach the LedgerSense API. Check the backend connection or sign in again.");
    }
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    if (!viewStateReady) return;
    void loadMovementHistory(Number(viewState.movementOffset));
  }, [viewStateReady, loadMovementHistory]);

  useEffect(() => {
    if (!viewStateReady) return;
    const timer = window.setTimeout(
      () => void loadInventory(Number(viewState.inventoryOffset), false, inventorySearch),
      250,
    );
    return () => window.clearTimeout(timer);
  }, [inventorySearch, viewState.inventoryOffset, viewStateReady, loadInventory]);

  async function importFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError("");
    setNotice("");
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await apiFetch("/api/stock/import", { method: "POST", body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Stock movement import failed.");
      setDashboard(payload.dashboard);
      setNotice(`Imported ${payload.batch.row_count} stock movements from ${file.name}.`);
      await loadMovementHistory();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Stock movement import failed.");
    } finally {
      setBusy(false);
      event.target.value = "";
    }
  }

  async function importInventoryFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError("");
    setNotice("");
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await apiFetch("/api/stock/inventory/import", { method: "POST", body: form });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Tally stock-ageing import failed.");
      setDashboard(payload.dashboard);
      setNotice(`Imported ${payload.batch.row_count} item balances from ${file.name}.`);
      await loadInventory(0, false, inventorySearch);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Tally stock-ageing import failed.");
    } finally {
      setBusy(false);
      event.target.value = "";
    }
  }

  async function cancelLatestInventoryImport() {
    if (!inventoryAgeing) return;
    const confirmed = window.confirm(
      `Remove the latest inventory report "${inventoryAgeing.report.source_name}"? The previous report, if any, will become current.`,
    );
    if (!confirmed) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch("/api/stock/inventory/latest", { method: "DELETE" });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not cancel the latest inventory import.");
      setDashboard(payload.dashboard);
      await loadInventory(0, false, inventorySearch);
      setNotice(`Cancelled the latest inventory import: ${payload.cancelled.source_name}. You can upload a replacement report.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not cancel the latest inventory import.");
    } finally {
      setBusy(false);
    }
  }

  async function saveThreshold(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const days = Number(thresholdInput);
    if (!Number.isInteger(days) || days < 1) {
      setError("Deadstock threshold must be a positive whole number of days.");
      return;
    }
    setError("");
    try {
      const response = await apiFetch("/api/stock/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ deadstock_days: days }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? "Could not update the deadstock threshold.");
      setDashboard(payload);
      setNotice(`Deadstock monitoring now flags stock after ${days} days without activity.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update the deadstock threshold.");
    }
  }

  const filteredPositions = (dashboard?.positions ?? []).filter((position) => {
    const term = search.trim().toLocaleLowerCase();
    return !term || [
      position.customer_name,
      position.item_name,
      position.item_code,
    ].some((value) => value.toLocaleLowerCase().includes(term));
  });
  const inventoryAgeing = dashboard?.inventory_ageing;

  return (
    <main className="shell">
      <Sidebar
        activeKey="inventory"
        status={dashboard?.inventory_ageing ? "Inventory report loaded" : dashboard?.summary.movement_count ? "Stock monitored" : dashboardLoaded ? "Awaiting stock data" : "Loading stock data"}
        statusNote={dashboard?.inventory_ageing ? "Company inventory ageing" : dashboardLoaded ? "Customer-held stock" : "Checking saved reports"}
      />

      <section className="main">
        <header className="topbar">
          <div><span className="crumb">Workspace</span><span className="crumb-sep">/</span><b>Stock movements</b></div>
          <div className="top-actions">
            <a className="template-link" href="/api/stock/template">Download template</a>
            <label className={`upload-button ${busy ? "disabled" : ""}`}>
              <span>＋</span> {busy ? "Importing…" : "Import movements"}
              <input type="file" accept=".csv,.xlsx,.xlsm" onChange={importFile} disabled={busy} />
            </label>
          </div>
        </header>

        <div className="content stock-content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">INVENTORY AGEING & CUSTOMER STOCK</div>
              <h1>Stock monitoring<span className="heading-period">.</span></h1>
              <p>Company stock ageing is available now. Customer-held stock details need customer movement data from Tally.</p>
            </div>
            <div className="source-pill"><span /> Tally stock ageing</div>
          </div>

          {error && <div className="alert error" role="alert"><b>Something needs attention</b><span>{error}</span></div>}
          {notice && <div className="alert success" role="status">{notice}</div>}

          {!dashboardLoaded || !viewStateReady ? (
            <section className="empty-state" role="status">
              <h2>{error ? "Stock data is unavailable" : "Loading stock monitoring…"}</h2>
              <p>{error ? "Check the backend connection, then retry. Saved movements and inventory reports have not been cleared." : "Restoring saved reports and your last view."}</p>
              {error && <button className="secondary-button" type="button" onClick={() => void loadDashboard()}>Retry</button>}
            </section>
          ) : (
            <>
          <section className="inventory-report-banner panel">
            <div>
              <div className="eyebrow">AVAILABLE FROM YOUR TALLY TEMPLATE</div>
              <h2>Company inventory ageing</h2>
              <p>Import <b>STOCKAGEING.xlsx</b> from <code>templates/</code> to populate item totals, age buckets, stock values, and negative stock.</p>
            </div>
            <label className={`upload-button ${busy ? "disabled" : ""}`}>
              <span>＋</span> {busy ? "Importing…" : "Import Tally ageing"}
              <input type="file" accept=".xlsx,.xlsm" onChange={importInventoryFile} disabled={busy} />
            </label>
          </section>

          {inventoryAgeing && (
            <section className="inventory-report panel">
              <div className="stock-table-heading">
                <div className="inventory-report-title">
                  <PanelHeading eyebrow="LATEST TALLY REPORT" title={inventoryAgeing.report.report_title} />
                  <p className="panel-intro">
                    {inventoryAgeing.report.report_period || inventoryAgeing.report.source_name}
                    {" · "}{inventoryAgeing.report.item_count} items
                  </p>
                </div>
                <div className="inventory-report-actions">
                  <input
                    className="stock-search"
                    type="search"
                    placeholder="Search inventory items"
                    aria-label="Search inventory items"
                    value={inventorySearch}
                    onChange={(event) => {
                      setViewState("inventorySearch", event.target.value);
                      setViewState("inventoryOffset", "0");
                    }}
                  />
                  <button
                    className="cancel-import-button"
                    type="button"
                    disabled={busy}
                    onClick={() => void cancelLatestInventoryImport()}
                  >
                    Cancel last import
                  </button>
                </div>
              </div>
              <div className="inventory-summary">
                <div><span>Total stock quantity</span><b>{number(inventoryAgeing.summary.total_quantity)}</b></div>
                <div><span>Stock under 60 days</span><b>{number(inventoryAgeing.summary.under_60_quantity)}</b></div>
                <div><span>Stock 60–90 days</span><b>{number(inventoryAgeing.summary.days_60_90_quantity)}</b></div>
                <div><span>Stock over 90 days</span><b>{number(inventoryAgeing.summary.over_90_quantity)}</b></div>
                <div><span>Negative stock</span><b>{number(inventoryAgeing.summary.negative_stock_quantity)}</b></div>
              </div>
              <div className="table-scroll">
                <table>
                  <thead><tr>
                    <th>Inventory item</th><th>Total qty</th><th>&lt; 60 days qty</th><th>&lt; 60 days value</th>
                    <th>60–90 days qty</th><th>60–90 days value</th><th>&gt; 90 days qty</th>
                    <th>&gt; 90 days value</th><th>Negative stock qty</th>
                  </tr></thead>
                  <tbody>
                    {(inventory?.items ?? []).map((item) => (
                      <tr key={item.item_name}>
                        <td><b>{item.item_name}</b></td>
                        <td>{number(item.total_quantity)}</td>
                        <td>{number(item.under_60_quantity)}</td>
                        <td>{money(item.under_60_value)}</td>
                        <td>{number(item.days_60_90_quantity)}</td>
                        <td>{money(item.days_60_90_value)}</td>
                        <td>{number(item.over_90_quantity)}</td>
                        <td>{money(item.over_90_value)}</td>
                        <td>{number(item.negative_stock_quantity)}</td>
                      </tr>
                    ))}
                    {!inventory?.items.length && (
                      <tr><td colSpan={9} className="stock-empty">No inventory items match this search.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
              <div className="activity-pagination">
                <span>Showing {inventory?.items.length ?? 0} of {inventory?.total ?? 0} items</span>
                {(inventory?.items.length ?? 0) < (inventory?.total ?? 0) && (
                  <button
                    className="secondary-button"
                    type="button"
                    disabled={inventoryBusy}
                    onClick={() => {
                      const offset = (inventory?.offset ?? 0) + 100;
                      setViewState("inventoryOffset", String(offset));
                    }}
                  >
                    {inventoryBusy ? "Loading…" : "Load more items"}
                  </button>
                )}
              </div>
            </section>
          )}

          <section className="customer-stock-heading">
            <PanelHeading eyebrow="CUSTOMER-HELD STOCK · SEPARATE FROM COMPANY INVENTORY" title="Movement monitoring" />
            <p className="panel-intro">The uploaded inventory-ageing report does not identify customer-held quantities. These figures populate from customer movement records or live Tally.</p>
          </section>
          <section className="metrics stock-metrics">
            <Metric title="Customer-item balances" value={dashboard?.summary.position_count ?? 0} note="Positive stock positions" icon="▦" accent="green" />
            <Metric title="Customers holding stock" value={dashboard?.summary.customer_count ?? 0} note={`${dashboard?.summary.movement_count ?? 0} recorded movements`} icon="◉" accent="blue" />
            <Metric title="Deadstock positions" value={dashboard?.summary.deadstock_count ?? 0} note={`No activity for ${dashboard?.deadstock_days ?? 90}+ days`} icon="!" accent="rose" />
            <Metric title="Import batches" value={dashboard?.summary.import_count ?? 0} note="Exact duplicate files are rejected" icon="↥" accent="amber" />
          </section>

          <section className="stock-settings panel">
            <div>
              <div className="eyebrow">MONITORING RULE</div>
              <h2>Deadstock inactivity threshold</h2>
              <p>A positive customer-held balance is flagged after this many days without a movement.</p>
            </div>
            <form onSubmit={saveThreshold}>
              <label htmlFor="deadstock-days">Days</label>
              <input
                id="deadstock-days"
                type="number"
                min="1"
                step="1"
                value={thresholdInput}
                onChange={(event) => setThresholdInput(event.target.value)}
              />
              <button className="secondary-button" type="submit">Save rule</button>
            </form>
          </section>

          <div className="stock-grid">
            <section className="stock-ageing panel">
              <PanelHeading eyebrow="FIFO BY ISSUE DATE" title="Stock ageing" />
              <p className="panel-intro">Age applies to the remaining quantity from each issue lot. Reductions consume oldest lots first.</p>
              <div className="stock-age-list">
                {(dashboard?.ageing ?? []).map((bucket) => {
                  const maximum = Math.max(1, ...(dashboard?.ageing.map((item) => item.positions) ?? []));
                  return (
                    <div className="stock-age-row" key={bucket.key}>
                      <span>{bucket.label}</span>
                      <div className="age-track"><span className={`age-fill age-${bucket.key}`} style={{ width: `${bucket.positions / maximum * 100}%` }} /></div>
                      <b>{bucket.positions} {bucket.positions === 1 ? "position" : "positions"}</b>
                    </div>
                  );
                })}
              </div>
            </section>

            <section className="stock-upload-note panel">
              <PanelHeading eyebrow="CUSTOMER-HELD STOCK" title="Movement history" />
              <p>Customer-level balances are not present in the current stock-ageing report. They will populate from live Tally movements when that connector is available.</p>
              <p>You can also record movements now using the standard CSV or Excel template. Each row records one event.</p>
              <ul>
                <li><b>Issue</b> adds stock to a customer.</li>
                <li><b>Consumption</b> records customer sales or usage.</li>
                <li><b>Return</b> reduces stock held by a customer.</li>
              </ul>
              <a className="template-link" href="/api/stock/template">Download CSV template ↗</a>
            </section>
          </div>

          <section className="stock-table-panel panel">
            <div className="stock-table-heading">
              <PanelHeading eyebrow="CURRENT CUSTOMER HOLDINGS" title="Balances and ageing" />
              <input
                className="stock-search"
                type="search"
                placeholder="Search customer or item"
                aria-label="Search customer or item"
                value={search}
                onChange={(event) => setViewState("search", event.target.value)}
              />
            </div>
            <div className="table-scroll">
              <table>
                <thead><tr>
                  <th>Customer</th><th>Item</th><th>Held</th>
                  <th>0–30 days</th><th>31–60 days</th><th>61–90 days</th><th>90+ days</th>
                  <th>Last activity</th><th>Monitoring</th>
                </tr></thead>
                <tbody>
                  {filteredPositions.map((position) => (
                    <tr key={`${position.customer_name}:${position.item_code || position.item_name}`}>
                      <td><b>{position.customer_name}</b></td>
                      <td><span className="stock-item-name">{position.item_name}</span>{position.item_code && <small>{position.item_code}</small>}</td>
                      <td><b>{quantity(position.quantity, position.unit)}</b></td>
                      {ageKeys.map((key) => <td key={key}>{quantity(position.ageing[key] ?? 0, position.unit)}</td>)}
                      <td>{formatDate(position.last_activity)}<small>{position.inactive_days} days ago</small></td>
                      <td><span className={`stock-status ${position.is_deadstock ? "deadstock" : "active-stock"}`}>{position.is_deadstock ? "Deadstock" : "Active"}</span></td>
                    </tr>
                  ))}
                  {filteredPositions.length === 0 && (
                    <tr><td colSpan={9} className="stock-empty">{dashboard?.positions.length ? "No positions match this search." : "No customer-held stock yet. Import a movement file to begin monitoring."}</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          <section className="stock-table-panel panel">
            <PanelHeading eyebrow="AUDIT TRAIL" title="Movement history" />
            <div className="table-scroll">
              <table>
                <thead><tr><th>Date</th><th>Customer</th><th>Item</th><th>Activity</th><th>Quantity</th><th>Reference</th><th>Notes</th></tr></thead>
                <tbody>
                  {activity.map((movement) => (
                    <tr key={movement.id}>
                      <td>{formatDate(movement.movement_date)}</td>
                      <td>{movement.customer_name}</td>
                      <td>{movement.item_name}{movement.item_code && <small>{movement.item_code}</small>}</td>
                      <td><span className={`movement-type movement-${movement.movement_type}`}>{movement.movement_type}</span></td>
                      <td>{quantity(movement.quantity, movement.unit)}</td>
                      <td>{movement.reference || "—"}</td>
                      <td>{movement.notes || "—"}</td>
                    </tr>
                  ))}
                  {!activity.length && <tr><td colSpan={7} className="stock-empty">Movement history will appear here after the first import.</td></tr>}
                </tbody>
              </table>
            </div>
            <div className="activity-pagination">
              <span>Showing {activity.length} of {activityTotal} movements</span>
              {activity.length < activityTotal && (
                <button className="secondary-button" type="button" disabled={historyBusy} onClick={() => {
                  setViewState("movementOffset", String(activityOffset));
                  void loadMovementHistory(activityOffset, true);
                }}>
                  {historyBusy ? "Loading…" : "Load more activity"}
                </button>
              )}
            </div>
          </section>

          <footer>Stock balances are reconstructed from the imported movement history. Review source movements before acting.</footer>
            </>
          )}
        </div>
      </section>
    </main>
  );
}

function Metric({ title, value, note, icon, accent }: { title: string; value: number; note: string; icon: string; accent: string }) {
  return <article className="metric-card"><div className="metric-top"><span>{title}</span><span className={`metric-icon ${accent}`}>{icon}</span></div><strong>{value}</strong><small>{note}</small></article>;
}

function PanelHeading({ eyebrow, title }: { eyebrow: string; title: string }) {
  return <div className="panel-heading"><div><div className="eyebrow">{eyebrow}</div><h2>{title}</h2></div></div>;
}
