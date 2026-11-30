# LedgerSense — Application Overview and Feature Guide

**Purpose:** This document describes what the current LedgerSense application does, how its parts fit together, and what remains planned. It is grounded in the application code and the Product Requirements Document, Master Feature List, and Live Data, Multi-Tenant Safety and Billing Plan.

## 1. What LedgerSense is

LedgerSense is a single-business financial and inventory monitoring web application. It accepts manually imported Tally exports and customer-held stock movement files, stores report snapshots in PostgreSQL (configured for Supabase), calculates deterministic summaries and risk indicators, and helps a business decide which balances, stock positions, or financial changes need review.

The product is an analysis and monitoring layer—not an accounting system, a replacement for Tally, a source of audited financial statements, or an automated decision-maker. Report values and rules are derived from the source files. People should verify the source report and business context before acting.

## 2. Main application areas

### Home — `/`

Home is the general landing page, with a cross-module summary of imported report coverage, key receivables/payables and financial metrics, and the highest-priority deterministic actions, plus links to Receivables, Insights & suggestions, Payables, Inventory, Balance Sheet, and Profit & Loss. It displays a greeting based on India Standard Time. KPI values link to their source modules; unavailable values remain explicitly unavailable. All source availability reflects manual imports, not live Tally sync; missing reports are not treated as an all-clear.

When no reports have been imported, Home provides a first-import prompt and routes users to Receivables or Payables. It does not provide a live sync status or automatic connector setup.

### Receivables — `/receivables`

Receivables is the debtor-analysis workspace. Users import `.csv`, `.xlsx`, or `.xlsm` debtor reports. The importer supports recognized ledger/customer and amount headers, locates supported Excel headers within the first 50 rows, ignores report preambles and repeated table headings, and rejects rows that do not reconcile when ageing buckets are provided.

The page provides:

- Total receivables, overdue balances, balances over 90 days, and ledger/customer counts.
- Ageing bucket breakdown when the source includes ageing data; missing ageing is shown as unavailable rather than treated as zero or current.
- Customer grouping and concentration by share of the total.
- Priority accounts ranked using a deterministic age-weighted risk score.
- Rule-based anomaly flags, including aged balances on cash-type ledgers.
- Manual group-name overrides that persist across imports.
- Import history and a development workflow to cancel the newest debtor snapshot and restore the preceding one.

Supported Tally workbook layouts include Pending Bills debit/credit reports and Group Outstandings reports. Group Outstandings bucket mapping is an approximation where Tally's bucket boundaries do not exactly match the application's standard ageing buckets; the source does not provide a separate 1–30-day value in the supplied template.

### Insights & suggestions — `/insights`

This page applies deterministic, explainable rules to the latest imported data. Each action includes evidence, a suggested follow-up, priority, and a source link. It shows which report families are available, their source/period details, and coverage notes when data is missing or a metric cannot be calculated.

Implemented rules include:

- Overdue receivables and payables.
- A customer group representing at least half of receivables.
- Inventory book value over 90 days and negative inventory quantity.
- Inactive customer-held stock positions past the configured inactivity threshold.
- Gross-margin decline across distinct imported P&L periods.
- Configured financial ratio threshold breaches.

Displayed values represent source balances, quantities, or book values. They are not projected savings, recoveries, revenue, or forecasts. Missing reports are not represented as an all-clear. The recommendations are rule-based prompts, not AI-generated advice.

### Payables — `/payables`

Payables imports creditor reports and presents supplier balances, ageing, overdue values, and payment priority. It uses the shared analysis engine, with creditor balances calculated using credit minus debit. Where supplied Tally ageing bands differ from standard application buckets, the documented approximate mapping is applied.

The page supports dated financial report snapshots and cancel-latest behavior. It does not send payment instructions or notify suppliers.

### Inventory — `/stock`

Inventory combines two different data views, which should not be conflated:

1. **Company inventory ageing:** import a Tally Stock Ageing Analysis workbook. The page shows item-level quantity and value in the available ageing bands, plus negative stock quantities. This is a manual report import, not a live Tally connection.
2. **Customer-held stock monitoring:** import customer movement rows from CSV or Excel. Required fields are date, customer, item name, movement type, quantity, and unit; item code, reference, and notes are optional. Supported movement types are Issue, Consumption, and Return.

For customer-held stock, LedgerSense reconstructs customer/item balances, consumes issue lots FIFO when consumption or returns reduce held stock, calculates ageing from remaining issue lots, and flags positions with no activity for the configured number of days. It shows movement history and current holdings. Invalid movements—such as reducing more stock than the customer holds or mixing units for the same customer/item—are rejected.

Users can search and paginate inventory items and movement history, download the movement template, set the inactivity threshold, and cancel the latest company-inventory ageing import. Customer movement imports are deduplicated by exact file hash; there is no general movement-batch cancellation workflow documented as available in the current UI.

The application does **not** yet calculate SKU velocity, an evidence-based reorder recommendation, or dead stock by combining Tally age with sales velocity. The current customer-held-stock inactivity flag is a separate heuristic.

### Balance Sheet — `/balance-sheet`

Users import a Tally Balance Sheet workbook. The statement is displayed in a two-sided layout—Liabilities beside Assets—rather than as a flattened list. The parser starts at the statement table, excluding company/address/contact preamble rows, and retains non-zero detail lines.

Derived metrics include:

- Current ratio, when current assets and non-zero current liabilities are present.
- Working capital, when both current subtotals are present.
- Trends across distinct imported report periods.
- Optional configured current-ratio threshold alerts.

LedgerSense does not infer accounting classifications from arbitrary ledger names; calculations depend on the required Tally subtotals.

### Profit & Loss — `/profit-loss`

Users import a Tally Profit & Loss workbook. The statement is shown in Tally-style side-by-side columns—Expenses beside Income. The parser locates the report's two Particulars columns and excludes the title/preamble area.

Derived metrics include gross and net margin when source values are available, trends across distinct report periods, configurable gross/net margin thresholds, and a configured cross-module alert when the gross-margin and debtor-concentration conditions are both crossed. `Nett Loss` is interpreted as a negative result. Unsupported or absent source values are left unavailable rather than guessed.

The original report remains the accounting source of truth; showing its statement lines alone is not a claimed differentiating feature.

### Tally connection — `/tally`

An authenticated user can manually request a one-time, read-only debtor-ledger preview from the configured office Tally server. The backend targets the configured company, requires the response to confirm that company, and returns only the verified company name and ledger count. It does not expose ledger details, write to Tally, save a LedgerSense snapshot, fetch bill-wise ageing, or poll in the background. Tally license/session impact still requires partner verification.

## 3. Shared workflows and user experience

- Each business responsibility has its own route and selected menu entry.
- Navigation remains available on narrow screens through an expandable, labelled menu; links and form controls expose visible keyboard focus.
- `/financial` remains a compatibility redirect; new links should use the specific financial routes.
- Report-loading states are distinct from confirmed empty states, so a saved report is not briefly represented as absent while the API loads.
- Feature state such as searches, filters, and pagination is persisted through URL parameters and local storage where implemented. URL values take precedence when provided.
- Imports are manual snapshots. The UI shows missing/insufficient report data rather than implying that the application is continuously synchronized.
- The newest debtor, creditor, Balance Sheet, or P&L snapshot can be cancelled to restore the preceding snapshot. Financial imports are report-type scoped and deduplicated by content hash. Company stock-ageing reports also support cancelling the latest report.

## 4. Data flow and technical structure

1. The Next.js App Router provides thin route entries under `frontend/src/app/`.
2. Feature interfaces live in `frontend/src/components/`; shared navigation is in `components/navigation/`.
3. The browser calls a FastAPI backend under `/api`.
4. Import parsers and deterministic analysis live in the channel-agnostic backend core.
5. The persistence layer connects to PostgreSQL using `SUPABASE_URL` (or `DATABASE_URL`) and SSL by default. It stores debtor snapshots, group mappings, financial reports and thresholds, stock movement batches/rows/settings, and stock ageing batches/items.
6. The frontend uses `NEXT_PUBLIC_API_URL`, defaulting to `http://localhost:8000`.

Key implementation boundaries:

- Routes and HTTP handlers: `backend/app/api/routes.py`
- Core parsing and calculations: `backend/app/core/engine.py`
- Tally HTTP/XML transport and raw-response capture: `backend/app/adapters/tally/`
- Supabase/PostgreSQL persistence: `backend/app/storage/db.py`
- Thin frontend routes: `frontend/src/app/`
- Feature screens: `frontend/src/components/<feature>/`

The current data store is PostgreSQL/Supabase, rather than the SQLite choice described for early self-use in the original PRD. The present schema is single-business; it is not a multi-tenant implementation.

### Current API surface

| API | Responsibility |
| --- | --- |
| `GET /api/health` | Backend health check |
| `POST /api/tally/preview` | One-time read-only debtor-ledger preview, guarded by configured company identity; no snapshot write |
| `GET /api/dashboard`, `POST /api/import`, `DELETE /api/import/latest` | Receivables dashboard, debtor import, cancel latest debtor snapshot |
| `PUT /api/groups` | Persist a ledger-to-customer grouping override |
| `GET /api/snapshots` | Receivables snapshot history |
| `GET /api/insights` | Evidence-linked deterministic insights across available report families |
| `GET /api/financial/{report_type}`, `POST /api/financial/{report_type}/import`, `DELETE /api/financial/{report_type}/latest` | Payables, Balance Sheet, and P&L report snapshots |
| `GET/PUT /api/financial-thresholds` | Read and update supported ratio thresholds |
| `GET /api/stock/dashboard`, `/api/stock/movements`, `/api/stock/inventory` | Stock monitoring, movement history, and paginated company inventory ageing |
| `POST /api/stock/import`, `/api/stock/inventory/import`, `GET /api/stock/template` | Import customer movements, import Tally inventory ageing, download movement template |
| `PUT /api/stock/settings`, `DELETE /api/stock/inventory/latest` | Set inactivity threshold and cancel latest inventory-ageing report |

## 5. What is not implemented yet

The items below are in the PRD/companion plan but are not current application capabilities:

- **Live Tally report integration:** office-LAN access from the Mac to Tally is verified, and the read-only transport, verified debtor-ledger request, decoder/parser, synthetic company guard, fixture-backed mock server, private capture CLI, and manual company-guarded preview endpoint are implemented and tested. A Windows Firewall inbound allow rule is scoped to the Mac's current IP on TCP 9000, and a conflicting explicit block rule was disabled; this is not internet access, and stable access requires reserving the Mac IP. Only ledger balances are returned by the verified request, not bill-wise ageing. Comparison to the available older `DEBTORS.xlsx` is unresolved because a matching report period has not been confirmed. Live response identity and license/session impact are still unverified. The preview does not save dashboard snapshots or provide automatic sync.
- **Automatic synchronization and freshness states:** no polling scheduler, complete multi-part sync manifest, company-identity guard, incremental sync, or fresh/synced/stale state based on live pulls.
- **SAP Business One:** no Service Layer connector, session/auth handling, paging, or live validation.
- **Notifications:** deterministic financial thresholds and insights are available in the in-app Alerts feed while LedgerSense is open. Seen status is stored in that browser only; this is not a historical event log or cross-device sync. There is no native browser push, email, Telegram, or WhatsApp delivery. WhatsApp is deferred.
- **AI:** no natural-language summaries, in-dashboard chat, or predictive AI.
- **Advanced inventory intelligence:** no SKU movement velocity, computed reorder recommendation, or age-plus-velocity dead-stock analysis.
- **Win-back list:** no sales-voucher history analysis or inactive-customer recovery workflow.
- **Multi-tenant production:** hosted LedgerSense with a secure outbound office connector is the selected paying-customer target, but no tenant model, tenant isolation/RLS, per-tenant identity/credentials, shared ingestion contract enforcement, hosted connector agent, PostgreSQL job queue, or multi-tenant load testing is implemented. Database credentials alone do not establish tenant isolation.
- **Billing and subscriptions:** no plans, payments, gateway webhooks, entitlement checks, invoices, GST invoice generation, or license service.
- **Home executive summary:** Home summarizes imported report coverage and top deterministic actions. It does not yet show a joined set of financial KPIs or live sync freshness because automatic Tally sync is not implemented.

## 6. PRD phase position

LedgerSense is best described as a **feature-rich single-business prototype with Phase 0 work in progress**. It has working manual-import analysis, statement and stock workflows, and deterministic insight rules. Office network connectivity and the ledger-balance Tally request/parser are verified, but the Phase 0 validation gate is not met: the bill-wise debtor-ageing request and live company guard are unverified, debtor totals have not been reconciled to a matching-period export, and no SAP adapter has been validated. The current Tally adapter is not integrated as a dashboard sync. Hosted LedgerSense with an outbound office-side Tally connector is the selected product target; that connector, hosted sync, tenant isolation, and production deployment remain unimplemented.

| PRD phase | Position |
| --- | --- |
| Phase 0 — Foundation | Partially implemented. Core calculations and manual reporting exist; live Tally/SAP adapter validation and full phase gate remain incomplete. |
| Phase 1 — Self-validation at SAI | Not evidenced as complete: always-on deployment, month-long regular use, documented real decision, and network survey remain validation work. |
| Phase 2 — Alerts & AI | Partial foundations: deterministic in-app threshold alerts and the browser-local Alerts feed exist; two-week alert validation, AI, voucher pulls, and their validation gates remain outstanding. No Telegram channel is planned; WhatsApp is deferred. |
| Phase 3 — SAP validation | Not started; no live SAP connector/customer validation. |
| Phase 4 — Pilot expansion | Not started; hosted delivery is selected, but customer onboarding, connector, tenant isolation, and billing are not implemented. |
| Phase 5 — Production hardening | Not started; no multi-tenant sync-health operations, support process, or associated production tests. |

The PRD phase checklists are still unchecked. The Master Feature List summary counts do not fully reflect the delivered frontend, financial, stock, and insights work; consult its individual rows and the code, not only the summary totals, when auditing completion.

## 7. Product principles and known constraints

- Metrics are deterministic and based on imported source data; AI is not involved in calculations.
- Missing reports or missing fields remain missing; they are not silently interpreted as zero or as proof of safety.
- Imports are not described as live data. No automatic update guarantee is made.
- Report-specific classifications and approximations are disclosed; verify derived values against Tally.
- Captured live business data must remain private. Tally's HTTP/XML endpoint should be restricted to the office LAN; do not expose port 9000 to the public internet.
- Tally's incremental alteration marker, endpoint authentication, behavior during data entry, and company-switch behavior remain to be verified against the actual office Tally version.
- The application currently has no multi-user authentication/authorization or production tenant boundary; it should not be represented as ready for multiple unrelated businesses.

## 8. Source documents

- [Product Requirements Document](./LedgerSense%20%E2%80%94%20Product%20Requirements%20Document.md)
- [Master Feature List](./LedgerSense%20%E2%80%94%20Master%20Feature%20List.md)
- [Live Data, Multi-Tenant Safety and Billing Plan](./LedgerSense%20%E2%80%94%20Live%20Data,%20Multi-Tenant%20Safety%20and%20Billing%20Plan.md)
- [Local setup and import guide](../README.md)
