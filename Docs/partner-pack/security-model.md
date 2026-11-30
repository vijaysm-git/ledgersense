# Security model

This pilot adds a security boundary around a single-business analytics application.
It is a pilot control set, not a claim of production certification.

## Authentication and network

- Every `/api/*` backend route requires a bearer token except `/api/health`.
- The token is read from the server environment and must be at least 32 characters.
  The Next.js app holds the submitted pilot secret in an HttpOnly, SameSite session
  cookie and forwards it server-to-server. It is not a `NEXT_PUBLIC_*` setting.
- The backend defaults to `127.0.0.1`. For an office-LAN deployment, configure its
  specific LAN address and restrict the host firewall to the office network.
  Do not expose Tally port `9000` or bind the backend to `0.0.0.0`.
- HTTPS is required when the browser accesses the sign-in flow over a network.

## Secrets and database

- Startup fails when the pilot API token or PostgreSQL connection setting is absent.
- Database credentials are server-side. The current backend uses a PostgreSQL
  connection URI; it does not require or expose a Supabase service-role key.
- Every business table has a tenant column, defaulting to `sai`. Queries explicitly
  scope reads and writes by the active tenant, with PostgreSQL row-level-security
  policies as defense in depth.
- The migration and application-level tenant tests are present. RLS was verified
  against a disposable local PostgreSQL cluster using synthetic data and a
  non-superuser/non-`BYPASSRLS` app role. This does not verify the configured hosted
  database role; its owner must confirm that role is not a superuser or
  `BYPASSRLS` role before relying on hosted RLS.
- The pilot uses a shared secret, not individual accounts or role-based user
  permissions. Rotate it after suspected exposure and before broader deployment.

## Import audit and private files

- Import audit records contain token ID, action, timestamp, source IP, file name,
  and row count. They do not contain file contents, ledger names, or balances.
- The pre-commit guard blocks XML, Excel, and CSV business files outside
  `tests/fixtures`, plus likely hard-coded secrets. Its behavior is tested in a
  temporary Git repository; it was not installed in this workspace because the
  workspace has no Git metadata.
- Private Tally captures and private reconciliation inputs are git-ignored. Do not
  include customer records, balances, raw responses, or credentials in partner
  materials, source control, logs, or tickets.
- Retention, deletion, storage-region, access-owner, and breach-response decisions
  remain owner TODOs in [DATA_HANDLING.md](../DATA_HANDLING.md).
