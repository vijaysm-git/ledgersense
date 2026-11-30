# LedgerSense MVP

LedgerSense turns Tally exports and customer-held stock movement reports into deterministic monitoring dashboards. It accepts CSV and Excel files, stores import snapshots and customer-group mappings in Supabase PostgreSQL, and shows receivables/payables ageing, Balance Sheet liquidity, P&L margins, and stock movement analysis.

This is a single-business MVP. It does not yet sync data automatically or support multiple authenticated tenants.

## Run locally

Backend (Python 3.9+):

macOS/Linux (zsh/bash):

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 run_server.py
```

PowerShell 7 on macOS/Linux:

```powershell
cd backend
python3 -m venv .venv
. .venv/bin/Activate.ps1
python3 -m pip install -r requirements.txt
python3 run_server.py
```

If PowerShell blocks the activation script, allow it for this terminal only with `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then run `. .venv/bin/Activate.ps1` again.

Frontend (Node.js 20.9+), in another terminal:

```sh
cd frontend
npm install
npm run dev
```

Configure a random ASCII `LEDGERSENSE_API_TOKEN` of at least 32 characters in `backend/.env` and `frontend/.env.local`; never use a `NEXT_PUBLIC_*` variable for it. Keep the existing server-side PostgreSQL connection setting (`SUPABASE_URL` or `DATABASE_URL`) in `backend/.env`. The backend refuses to start when either required setting is missing. In the frontend environment, set `LEDGERSENSE_BACKEND_URL` only when the backend is not at `http://127.0.0.1:8000`.

The **Tally connection** page offers a manual, one-request debtor-ledger preview when `LEDGERSENSE_TALLY_HOST` and `LEDGERSENSE_TALLY_COMPANY` are configured in `backend/.env`; `LEDGERSENSE_TALLY_PORT` defaults to `9000`. The response must confirm the configured company. This preview does not save a snapshot, show ledger details, or poll in the background; it does not fetch bill-wise ageing. It sends a read-only `Export` request, but partner confirmation of Tally license/session impact is still required.

Open <http://localhost:3000> and sign in at `/login` with the pilot access secret. The browser calls the same-origin Next.js proxy; the proxy forwards authenticated requests to the backend without placing the secret in the client bundle. The backend binds to `127.0.0.1` by default. To expose it to the office LAN, set `LEDGERSENSE_HOST` to the backend machine's specific LAN address, not `0.0.0.0`; set a non-default host only when a separate LAN client must reach it. Restrict the host firewall to the office network. Use HTTPS for non-local sign-in so the shared secret and session cookie are not sent in clear text. API docs are available at <http://127.0.0.1:8000/docs>; protected API routes still require authentication.

### Capturing live Tally XML

The read-only Tally transport, verified debtor-ledger request template, response decoder/parser, company guard, and private raw-response capture tool are in `backend/app/adapters/tally/` and `backend/tools/`. For development on the Mac in the office LAN, Tally must be reachable at the Windows PC's current LAN address (port 9000); `localhost` on the Mac means the Mac itself. Obtain the PC address from its active adapter with `ipconfig`; do not reuse an old IP from a prior test. Scope the Windows firewall allow rule to the Mac's current LAN IP and reserve the PC and Mac addresses in DHCP if access must remain stable. Do not port-forward the Tally port or expose it to the internet.

When the Mac is on the office LAN, from `backend/` create the verified request and capture its response:

```sh
python -c 'from pathlib import Path; from app.adapters.tally.xml_templates import debtor_ledgers_request; p=Path("tally-requests/debtor_ledgers.xml"); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(debtor_ledgers_request(), encoding="utf-8")'
python -m tools.capture \
  --host "$TALLY_PC_IP" \
  --port 9000 \
  --requests-dir tally-requests \
  --company-name "Exact Tally company name from onboarding"
```

Set `TALLY_PC_IP` in the shell to the current IPv4 address reported by `ipconfig` on the Windows PC. First confirm that a TCP connection to that address on port 9000 succeeds. The company name should be collected during onboarding after the customer lists their active Tally companies, then passed here to target the selected company with `SVCURRENTCOMPANY`. There is not yet an onboarding screen or a saved company-selection setting; the capture CLI currently takes the chosen name explicitly. It scopes only the unchanged verified `DebtorLedgers` request and rejects a different request template. This is not yet a live-verified company-selection behavior, and the response must still pass the company guard before any future snapshot write. The tool sends Export requests serially and saves timestamped raw responses plus a checksum manifest under `backend/tests/fixtures/private/`, which is git-ignored. Keep the captures private. The verified debtor-ledger request returns ledger balances; it does not provide bill-wise dates or ageing. Do not claim it is the live Receivables source until the separate bill-wise ageing request is verified and reconciled to a matching-period export.

If the Mac is away from the office and the Windows Tally PC is available, capture locally on Windows instead. Privately transfer these two files to the PC: the exact verified `backend/tally-requests/debtor_ledgers.xml` request and `backend/tools/capture_tally_windows.ps1`. The request is accepted only when its SHA-256 matches the verified file; do not edit or re-save it. No repository checkout or Python installation is needed on the PC. In a normal (non-administrator) PowerShell window, run:

```powershell
& 'E:\LedgerSenseTransfer\capture_tally_windows.ps1' `
  -RequestPath 'E:\LedgerSenseTransfer\debtor_ledgers.xml' `
  -CompanyName 'Exact Tally company name from onboarding'
```

Replace `E:` with the actual private transfer drive/path. The script verifies the base request hash, then adds the selected company as `SVCURRENTCOMPANY` in memory before sending the read-only `Export` request to `127.0.0.1:9000`; it does not edit the transferred request file. It checks Tally's response status and writes the raw XML plus a manifest containing hashes, byte count, duration, and selected company under `%LOCALAPPDATA%\LedgerSense\private-captures`. Transfer those two output files back to the Mac through an approved private channel and place them under `backend/tally-captures/`, which is git-ignored. Do not paste or commit raw Tally responses. This is a local ledger-balance capture, not remote access, bill-wise ageing, or automatic dashboard sync. The selected-company request still needs a first live validation, and no snapshot may bypass the response company guard. Never port-forward or expose Tally port 9000 to the internet.

For deterministic offline adapter tests, start the fixture-backed mock in one terminal:

```sh
python -m tools.mock_tally_server --host 127.0.0.1 --port 9000
```

It responds only to requests registered by SHA-256 in `backend/tests/fixtures/tally/registry.json`; an unknown request produces a Tally-style error. The committed fixture uses synthetic data.

The Stock Movements page can import a Tally `Stock Ageing Analysis` workbook such as `templates/STOCKAGEING.xlsx` and show company inventory quantities/values in the report's `<60`, `60–90`, `>90`, and negative-stock buckets. During development, use **Cancel last import** on the latest inventory report to remove it and restore the previous report (if any) before uploading a replacement. Those aggregates do not identify customer-held stock; customer balances, FIFO issue ageing, and activity require customer-level movement data from the live Tally connector or a separate movement import. For manual movement imports, download the standard CSV template from the page. Required columns are `Date`, `Customer`, `Item Name`, `Movement Type`, `Quantity`, and `Unit`; `Item Code`, `Reference`, and `Notes` are optional. Movement types are `Issue`, `Consumption` (customer sale/usage), and `Return`.

The **Payables** page (`/payables`) imports creditor reports and shows supplier ageing/payment priority. The **Balance Sheet** page (`/balance-sheet`) is limited to liquidity and working-capital analysis; the **Profit & Loss** page (`/profit-loss`) is limited to margins, trends, and their thresholds. Each destination has one report responsibility. Creditor Group Outstandings are calculated as credit minus debit; the debtor template uses debit minus credit. Tally's `(<29 days)`, `29 to 60 days`, and `60 to 90 days` bands are mapped to the dashboard's current, 31–60, and 61–90 buckets, respectively; the source does not supply a separate 1–30-day band, so that bucket is left at zero. The Balance Sheet computes current ratio and working capital from Tally's current-assets/current-liabilities subtotals. P&L gross/net margins require the corresponding source lines and sales total. These interpretations are visible as estimates from the exported Tally report and should be verified against the source.

Financial statement snapshots are retained per report type. Ratio changes are shown only after imports from at least two distinct report periods; re-importing a corrected report for the same period does not create a period-over-period comparison. In-app alerts are evaluated against thresholds you configure on the page (gross margin, net margin, current ratio, and debtor concentration). The compound alert fires only when the configured gross-margin minimum and debtor-concentration trigger are both crossed. The Alerts page shows current rule-based findings and stores seen status in the current browser; it is not a historical event log, cross-device sync, Telegram/email delivery, or native browser push notification service. WhatsApp is deferred. Cancel latest is available for debtor, creditor, Balance Sheet, and P&L snapshots; deleting the newest snapshot restores the preceding snapshot and allows the file to be imported again.

The shared menu has a general **Home** page at `/` with a cross-module summary of imported report coverage and the highest-priority deterministic actions. The single-purpose **Receivables** dashboard lives at `/receivables`; Insights & suggestions, Payables, Inventory, Balance Sheet, and Profit & Loss each have their own route. Home makes clear that reports are manual snapshots and missing reports are not an all-clear. The old `/financial` route remains as a redirect for bookmarks/import links; use `/payables`, `/balance-sheet`, or `/profit-loss` for new links. The **Insights & suggestions** page applies deterministic rules to imported data and gives source-linked follow-up actions. It may identify overdue balances, high customer concentration, aged/negative stock, deadstock, falling gross margin, or configured ratio thresholds. Displayed currency amounts are the underlying balances/book values, not guaranteed cash recovery, savings, or revenue. Source periods are shown where available; all reports are manual snapshots until a live connector is implemented. Feature tabs, searches, filters, and available pagination state are retained in URL parameters and local storage when you navigate or reload.

Backend code follows the PRD boundaries incrementally: HTTP routes under `backend/app/api/`, channel-agnostic logic under `backend/app/core/`, and PostgreSQL persistence under `backend/app/storage/`. Keep `backend/app/main.py` as the ASGI entry point. Next.js route files remain thin under `frontend/src/app/`; feature screens belong under `frontend/src/components/<feature>/`. Future shadcn/ui primitives should be shared from `frontend/src/components/ui/` rather than duplicated across features. `frontend/.next/` is generated build/cache output, is git-ignored, and should not be edited.

Set `SUPABASE_URL` in `backend/.env` to the PostgreSQL connection URI from Supabase (or provide `DATABASE_URL` in the backend process environment). The backend loads `backend/.env` automatically and requires an SSL connection by default; set `SUPABASE_SSLMODE` to override that mode. On startup, it creates the application tables and applies the idempotent tenant/RLS migration in `backend/migrations/`. The `tenant_id` defaults to `sai`; requests for an unconfigured tenant see no rows, and write requests for that tenant are rejected. The database connection credential and pilot access secret are server-only. This deployment uses the PostgreSQL connection URI directly and does not require or expose a Supabase service-role key. For manual database setup, apply `backend/schema.sql` and then `backend/migrations/001_tenant_isolation.sql`. The owner must verify the database role's RLS privileges against a separate synthetic-data database before relying on RLS as a security boundary.

Install the private-data and obvious-secret pre-commit check with `git config core.hooksPath .githooks`. It blocks XML/Excel/CSV files outside `tests/fixtures` and likely hard-coded secrets; it does not replace review or server-side secret management. `X-Forwarded-For` is ignored for import audit metadata unless `LEDGERSENSE_TRUST_PROXY_HEADERS=true`; only enable that setting behind a reverse proxy that strips client-supplied forwarding headers.

## Import format

Upload a `.csv`, `.xlsx`, or `.xlsm` receivables export. Excel imports use the first worksheet and locate a supported table header within the first 50 rows, so company/address/title preambles are excluded; repeated column-heading rows are ignored. Tally `Pending Bills` workbooks with a `Debit`/`Credit` header and ledger names in the first column are also supported; the importer skips the report title, calculates each net balance as debit minus credit, and ignores the report total row. A customer/ledger name column is required for other layouts. Recognized amount headers include:

| Field | Accepted examples |
| --- | --- |
| Customer / ledger | `Ledger Name`, `Customer`, `Party Name`, `Account` |
| Total outstanding | `Total Outstanding`, `Balance`, `Pending`; Tally `Pending Bills` reports with `Debit` and `Credit` columns are imported as debit minus credit |
| Current | `Current`, `Not Due` |
| 1–30 days | `1-30`, `1 to 30`, `0-30` |
| 31–60 days | `31-60`, `31 to 60` |
| 61–90 days | `61-90`, `61 to 90` |
| Over 90 days | `Over 90`, `90+`, `Above 90` |

An optional `Group` or `Customer Group` column can combine ledgers. If ageing columns are present, their sum must match the total outstanding (within ₹0.01); uploads that do not reconcile are rejected. If only the total is supplied, concentration is still available, but the dashboard marks ageing, overdue totals, and age-risk scores as unavailable rather than assuming the balance is current. Tally `Pending Bills` exports with separate `Debit` and `Credit` columns are treated as total-only reports, with net balance calculated as debit minus credit for debtors and credit minus debit for creditors. Tally Group Outstandings workbooks like `templates/DEBTORS.xlsx` and `templates/CREDITORS.xlsx` are also supported, including report-level bucket reconciliation.

## Metrics

- Customer concentration is each group's positive balance as a percentage of positive total receivables.
- Age-risk score is the percentage-weighted age profile: current 0, 1–30 days 25, 31–60 days 50, 61–90 days 75, over 90 days 100. It is a transparent prioritisation signal, not a credit decision.
- The initial anomaly rule flags a ledger whose name contains “cash” when it has a positive amount in an overdue bucket.
- Group edits and uploaded snapshots persist in Supabase PostgreSQL.
- Creditor analysis mirrors receivables grouping and age-weighted payment priority.
- Financial statement imports are stored as typed snapshots with report-scoped SHA-256 duplicate protection.
- Configured financial ratio and cross-module debtor-concentration alerts are deterministic and run in the API.
- Stock movement batches, Tally inventory-ageing snapshots, and the configurable deadstock threshold also persist in Supabase PostgreSQL.

## Tests

```sh
cd backend
python3 -m pip install -r requirements.txt
python3 -m pytest
```
