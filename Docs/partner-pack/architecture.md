# LedgerSense pilot architecture

LedgerSense is a read-only analytics layer. It does not write business transactions
back to Tally.

## Office Tally connection

- TallyPrime exposes its existing HTTP/XML service on the office machine at port
  `9000`.
- The existing debtor-ledger request is an `Export` collection request. The client
  and synthetic mock-server tests exercise that request; the request template is
  [debtor_ledgers.xml](../../backend/tally-requests/debtor_ledgers.xml).
- The private capture CLI can send that request to Tally and store the response and
  manifest in a git-ignored private folder. Raw captures are not part of this pack.
- The capture CLI is not a continuous connector and does not synchronize a Tally
  response into the dashboard. No live Tally-to-dashboard snapshot-write path is
  enabled.

## Application and dashboard

- The Next.js browser UI sends requests to a same-origin server-side proxy.
- The proxy attaches the pilot bearer token and forwards requests to the FastAPI
  backend. The browser does not call the backend directly.
- The backend API defaults to loopback. A specific office-LAN address can be
  configured when another LAN client must reach it; do not bind to `0.0.0.0` for
  the pilot.
- Users import Tally reports through the application. The backend parses them and
  persists report snapshots and operational records in the configured PostgreSQL
  database. The dashboard reads those saved snapshots.
- The configured PostgreSQL connection uses `SUPABASE_URL` or `DATABASE_URL`.
  Connection credentials and the pilot token are server-side.

## Boundaries and verification

- The Tally HTTP/XML transport, decoder, parser, company guard helper, capture CLI,
  and mock-server tests exist in the repository. The tests do not establish live
  company identity, bill-wise ageing, or continuous sync.
- Company-guarded snapshot writes must fail closed until the live response carries
  a verified `SVCURRENTCOMPANY` value. No dashboard write path currently invokes
  that helper.
- The current application is a single-business pilot configured for tenant `sai`.
  Tenant filtering and a row-level-security migration are implemented, but the
  migration and RLS behavior have not been independently validated against a
  dedicated PostgreSQL test database.
- The debtor-ageing parser exercises a synthetic report shape. It is not a verified
  bill-wise due-date parser.

