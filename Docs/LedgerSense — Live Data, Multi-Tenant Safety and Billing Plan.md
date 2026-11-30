# LedgerSense — Live Data, Multi-Tenant Safety and Billing Plan

**Companion to:** the LedgerSense PRD and the Master Feature List. **Scope of this document:** (1) how to get live Tally data into development using your Mac at home plus one visit to the office PC, (2) how Tally and SAP data reach the backend in production, (3) whether a queue is needed for multi-tenant use and how to prevent data clashes, (4) the subscription payment gateway.

**Labels used throughout:**

- **Decided** — already settled in the PRD or in this conversation.
- **Option** — a valid engineering choice, not yet chosen.
- **Verify** — a claim I could not confirm from here; check it before building on it.
- **Researched (Oct 2026)** — checked against current web sources while writing this.

---

## Table of Contents

1. [Development: live Tally data with one office visit](#1-development-live-tally-data-with-one-office-visit)
2. [Production: connecting Tally and SAP to the backend](#2-production-connecting-tally-and-sap-to-the-backend)
3. [Queue analysis and preventing data clashes](#3-queue-analysis-and-preventing-data-clashes)
4. [Payment gateway and subscriptions](#4-payment-gateway-and-subscriptions)
5. [Task breakdown with acceptance criteria](#5-task-breakdown-with-acceptance-criteria)
6. [Open items to verify](#6-open-items-to-verify)
7. [Rules for the coding assistant](#7-rules-for-the-coding-assistant)

---

## 1. Development: live Tally data with one office visit

### 1.1 The idea

You do not need a permanent link between your Mac and the shop PC. You need **real Tally responses** to build and test against. Capture them at the office, then replay them at home with a small fake Tally server. This costs nothing and needs no subscription.

The capture script is also the first working version of the production polling loop, so the visit is not throwaway work.

### 1.2 Before the office capture

**Completed:** the repository has a generic HTTP/XML transport and private raw-response capture CLI. It can capture only explicitly supplied, verified XML request files; this does not mean the report request set or report-specific Tally adapter is complete.

**Still required:** prepare and verify each request against the shop's Tally version; decide how the capture tool runs on the shop PC; bring an approved private transfer method for the response files. Do not invent XML tags or request/report names.

### 1.3 Office verification status (13 Oct 2026)

**Verified so far:**

- Tally on the shop PC answers XML requests over HTTP on port 9000. A full-ledger request returned HTTP 200 in about 1.9 seconds, with an approximately 16 MB UTF-8 response containing 721 ledgers and zero reported errors.
- The response names the company `SAI AUTO SPARES (2026-27)`. Records include `ALTERID` and `GUID`; their stability and safe use as company/change guards still need verification.
- The full-ledger response contains balances but no debtor ageing buckets. It is not a replacement for the debtor ageing report used by LedgerSense.
- Mac `192.168.1.6` can now reach the office PC at `192.168.1.15:9000`. The PC's explicit `Block Tally 9000 inbound` rule conflicted with the Mac-only allow rule; the block was disabled, while the allow rule remains enabled for that Mac IP on TCP 9000/Public. Windows Firewall remains enabled. This is office-LAN access, not internet access; do not port-forward the port. Reserve the Mac IP in DHCP if stable access is required.
- The observed response needs UTF-8 handling, whitespace trimming for padded numbers, and care where the rupee symbol appears as `?`.
- Of the eight planned capture families in Section 1.4, only the ledger master has been proven.
- The exact verified debtor-ledger request was captured twice from the Mac; both responses parse to 446 ledger rows and remain private under the ignored capture folders. Comparison with the available `DEBTORS.xlsx` did not reconcile. The workbook file is dated 8 Oct and no matching report period was confirmed, so a same-period reconciliation is still outstanding. Do not put customer names or raw balances in committed tests/docs.
- The response from this exact request does not include `SVCURRENTCOMPANY`. The company guard is implemented and passes synthetic tests, but cannot guard this captured response until a verified response carries that identity.

**Still to verify/capture:**

- The manually exported Group Outstandings XML and matching-period `GrpBills.xlsx` were reconciled row by row on 27 Oct 2026; all 76 ledger rows and every supplied amount matched. The XML export does not identify the company or report period.
- Verify a read-only HTTP/XML request that returns this same ageing report; do not infer XML tags or request names.
- Capture the remaining report families in Section 1.4 as needed; identify active company reliably and test company-switch behavior.
- Test whether `ALTERID` can support incremental pulls and whether `GUID` remains stable; do not treat field presence alone as proof.
- Verify behavior during Tally data entry/report viewing, and measure heavier report latency.
- Capture a second known-different snapshot for change detection. A daily scheduled capture has not yet been established.

The office evidence proves connectivity and the ledger-master response only. It does not prove the debtor ageing request, adapter, complete capture set, or production security model. Tally-level authentication remains unverified.

### 1.4 What to capture

| Capture | Why | Used by |
| --- | --- | --- |
| Company list and the active company's identifier | Reject data from the wrong company | Adapter, tenant safety |
| Sundry Debtors outstanding with ageing (same report as DEBTORS.xlsx) | Must reconcile to the verified totals | Concentration, risk ranking |
| Ledger master for debtors (names, groups, GST fields) | Grouping suggestions | Grouping |
| Sales vouchers, date-ranged | Win-back list, inactivity | Phase 2 |
| Purchase vouchers and creditors outstanding | Payables ageing | Phase 2 |
| Stock summary, stock items, stock vouchers | Movement frequency, reorder, dead stock, negative stock | Inventory Intelligence |
| P&L, Balance Sheet, Trial Balance | Ratio trends, cross-module correlation | Financial Statement Intelligence |
| One deliberately bad request | Capture Tally's error format | Error handling |

### 1.5 Adapter work completed / still open

- [x] Build a fixture-backed mock Tally server that returns the response registered by request SHA-256; unknown requests return a Tally-style error.
- [x] Test read-only Export enforcement, serialized HTTP requests, timeouts/retries, response decoding, Decimal ledger parsing, company guard, mock replay, and the private capture CLI using synthetic fixtures.
- [x] Reconcile a manually exported debtor-ageing XML report against its matching-period workbook, row by row, and implement a parser for the verified XML structure.
- [ ] Verify and capture the HTTP/XML request for this ageing report; the manual export is not yet a live adapter run.
- [ ] Capture two real snapshots at least a day apart and validate exact change detection.

### 1.6 Handling the captured files

The files contain real customer names and balances.

- Keep them in a **private** repository or an untracked folder.
- Do not paste them into public tools.
- For anything you share (screenshots, demos, bug reports), use an anonymized copy.

### 1.7 If you later want a live link from home

Not needed for development, but for reference:

- **Tailscale** has a free personal plan. Sources I found disagree on its exact user and device caps, but one Mac plus one shop PC fits any version. (Researched, Oct 2026)
- **ZeroTier** free is for non-commercial use only. (Researched, Oct 2026)
- **Cloudflare Tunnel** is free but publishes an address on the internet, which is a poor fit for an unauthenticated Tally port.
- **Never port-forward** port 9000 on the shop router.

### 1.8 Exit criteria for development connectivity

- [ ] Adapter passes all tests against the mock server.
- [x] Debtor totals and each ageing bucket reconcile row by row with a matching-period workbook.
- [x] At least one XML request succeeded against real Tally at the office (ledger master only; this does not satisfy the adapter acceptance criterion).
- [ ] Two real snapshots exist and the diff reports exactly the known changes.

---

## 2. Production: connecting Tally and SAP to the backend

### 2.1 Delivery models (hosted selected)

|  | A. On-site | B. Hosted |
| --- | --- | --- |
| Where the backend runs | On a PC in the customer's office | On your server |
| Tally reachability | Direct, same office network | Not reachable from outside; an office-side connector makes outbound authenticated HTTPS connections |
| SAP reachability | Direct if the Service Layer is reachable from the office PC | Must be validated per customer; do not assume the Tally connector can access SAP |
| Data store | SQLite per install | PostgreSQL, many tenants |
| Multi-tenant clash risk | None between customers | Real, see Section 3 |
| Updates | Per install | Once |
| Alerts | In-app/browser feed first; external channels are deferred | In-app/browser feed first; WhatsApp setup and costs deferred |
| Billing enforcement | Signed license token, small license server | Entitlements in your database |

**Decision:** The target paying-customer product is hosted LedgerSense with a secure office-side connector for Tally. SAI continues on-site for Phases 0 to 3 validation. On-site remains a possible fallback, not the current target. The connector, hosted ingestion, and multi-tenant safeguards are not implemented yet.

### 2.2 Tally in production

**Decided:** HTTP/XML, no ODBC; adapter feeds the shared schema.

- **Cadence (default, Option to tune):** key metrics every 30 to 60 seconds, heavier reports every few minutes. Request and response only, so near-real-time.
- **Incremental sync (Verify):** if Tally exposes an alteration marker, request only changed records after a full baseline. If it does not, fall back to date-windowed pulls with a periodic full refresh.
- **Snapshot manifest:** a snapshot is made of several report parts. It is marked complete only when every part arrived and the part count and checksums match. Half a snapshot must never reach the metrics engine.
- **States shown to the user:** fresh, synced, stale, with the last successful pull time.
- **Company guard:** every payload carries the Tally company identifier. A tenant is registered to one company. A mismatch is rejected and raises an alert, not silently stored.

**Hosted target:** a Windows-side connector on the customer's office network reads Tally locally and makes authenticated outbound HTTPS calls. Tally's HTTP/XML port must not be exposed publicly. The connector needs a durable local queue, retries, idempotent uploads, tenant-bound enrollment and credential revocation, health reporting, safe versioning/updates, and remote diagnostics. Prove these with a single-customer pilot before multi-tenant rollout.

### 2.3 Initial cost and feasibility notes

- The connector is feasible but more involved than a VPN: it needs Windows service/installer work, device enrollment, tenant isolation, outage recovery, updates, monitoring, and support. Existing Tally transport/parser work is reusable, but it is not already an agent or automatic sync path.
- Supabase Free is suitable for development/prototyping, not an availability commitment; free projects may pause after inactivity. Supabase currently lists Pro from **US$25/month**, including compute credits for one Micro instance. This is only the database/platform floor.
- API/frontend hosting, domain, monitoring, backups beyond included retention, notifications, taxes, and support are additional or usage-dependent. A total should be priced after choosing hosting topology, sync cadence, retention, and pilot scale.
- Reference: [Supabase pricing](https://supabase.com/pricing). Recheck live pricing and quotas before budget approval.

### 2.4 SAP Business One in production

- **Decided:** Service Layer (OData over HTTPS), adapter feeds the same schema, internet required.
- **Reachability (Verify per customer):** a cloud-hosted B1 is normally reachable. An on-premise B1 usually is not exposed to the internet, so Model B would need the customer's IT to expose it securely, or an agent.
- **Session handling:** log in, reuse the session, re-login on expiry.
- **Check before building:** whether Service Layer sessions consume SAP user licenses on the customer's side. If they do, polling frequency and the number of concurrent sessions become a cost to the customer. (Verify)
- **Paging:** large results come back in pages. The adapter must follow the next-page link until done, and the snapshot is complete only after the last page. (Verify the exact mechanism on a trial tenant.)
- **Cadence:** SAP is pulled, not pushed. Use a per-tenant schedule with a per-tenant rate limit so one slow customer cannot starve others.

### 2.5 One ingestion contract for both

Both adapters produce the same normalized payload:

| Field | Purpose |
| --- | --- |
| `tenant_id` | Whose data it is (server derives this from credentials, never trusts the payload) |
| `source` | `tally` or `sap` |
| `source_company_id` | Company guard |
| `snapshot_seq` | Monotonic number per tenant and source, for ordering and idempotency |
| `taken_at` | When the adapter read the source |
| `schema_version` | Lets old and new adapters coexist |
| `parts[]` with `part_name`, `checksum`, `data` | Manifest for completeness |

The backend validates, stores the raw payload, then hands it to the shared-schema mapper. The metrics engine only ever sees the shared schema.

---

## 3. Queue analysis and preventing data clashes

### 3.1 Short answer

- **Do you need a message broker (Redis, RabbitMQ, Kafka) at 10 to 200 tenants? No.**
- **Do you need queues at all? Yes, in two specific places:** the local buffer on the customer's side, and a durable job queue for slow work on the server. The server queue can live in PostgreSQL.

### 3.2 Where a queue is and is not needed

| Place | Queue? | Reasoning |
| --- | --- | --- |
| Customer side: agent (Model B) or the app (Model A), buffering while internet or Tally is down | **Yes** | Sync data must survive an outage and send afterward |
| Server ingestion of snapshots | **No broker** | Rough load: 200 tenants pushing 8 report parts every 30 seconds is about 53 small writes per second. That is within one PostgreSQL's comfortable range. This is my estimate, so load-test it |
| Metrics recompute after a snapshot lands | **Yes, as a job** | Keeps ingestion fast and lets you retry |
| In-app alert feed | **No external-delivery job for kickstart** | Derive/store alert state with deduplication; no third-party message delivery |
| Future WhatsApp delivery | **Yes, as a job if implemented** | External calls fail and are slow; need retries, deduplication, opt-in and delivery status |
| AI summary and chat calls | **Yes, as a job** (chat can be synchronous with a timeout) | External API latency and cost control |
| SAP pulls | **Yes, scheduled jobs** | Per-tenant schedule and rate limit |
| Payment webhooks | **Store, acknowledge, then process as a job** | Gateways expect a fast reply and will resend |

**Recommended implementation:** a `jobs` table in PostgreSQL. Workers claim rows with `SELECT ... FOR UPDATE SKIP LOCKED`, so two workers never take the same job. Each job has a status, attempt count, next-run time and an idempotency key.

**Triggers to revisit a real broker (my estimates):** sustained job rate far above what one database handles comfortably, many hundreds of tenants, or a need for fan-out to many consumers. Until you measure that, a broker is extra infrastructure to run and secure for no benefit.

**Model A (on-site):** no server-side multi-tenancy exists. You still need a local job queue for alerts and exactly one scheduler running at a time.

### 3.3 Rules that prevent data clashes (Model B)

1. **`tenant_id` on every table**, with PostgreSQL **row-level security**. The application connects with a role that cannot bypass it. Tenant comes from the authenticated credential, never from request data.
2. **Snapshots are append-only and immutable.** Never update a snapshot in place.
3. **Idempotency:** unique constraint on `(tenant_id, source, snapshot_seq)`. A replayed push is accepted and ignored.
4. **Per-tenant ordering:** process one snapshot per tenant at a time (advisory lock per tenant). Out-of-order arrivals are stored, and "latest" is decided by sequence number, not arrival time.
5. **Derived data is recomputed from snapshots**, written with an upsert keyed on `(tenant_id, snapshot_id, metric)`. No read-modify-write counters.
6. **Grouping edits** use a version column and optimistic concurrency, so two people editing the same group cannot silently overwrite each other.
7. **Alert deduplication:** unique key on `(tenant_id, rule, entity, window)`. Sending moves through guarded states (pending, sending, sent, failed) so a retry cannot double-send.
8. **Caches, files, exports and log lines** are keyed or prefixed by tenant.
9. **Webhook events** are stored under the gateway's event ID with a unique constraint.

### 3.4 Failure cases to test

| Case | Expected behavior |
| --- | --- |
| Same push delivered twice | Second is ignored |
| Pushes arrive out of order | Both stored, latest by sequence |
| Snapshot missing a part | Stays incomplete, never reaches the metrics engine, status shows stale |
| Tally company switched at the shop | Rejected, alert raised |
| Two agents registered for one tenant | Second is refused or the first is superseded explicitly |
| Agent clock is wrong | Ordering uses sequence, display uses server receive time |
| Tenant A requests tenant B's id | Zero rows returned |
| Two workers pick the same job | Impossible by construction (`SKIP LOCKED`) |

Required tests: cross-tenant leak test, concurrent-push test, replay test, out-of-order test, partial-snapshot test.

---

## 4. Payment gateway and subscriptions

### 4.1 What the research says (Researched, Oct 2026)

- **UPI AutoPay** is the lowest-cost recurring rail in India for low and mid ticket amounts. RBI allows recurring debits **without additional authentication up to ₹15,000 per transaction**. Your planned prices (₹499 to ₹2,999 a month) are far below that limit.
- **Razorpay**: no setup fee and no annual maintenance fee. It charges a platform fee on successful transactions, and 18% GST applies to that fee. Its Subscriptions product supports plans, UPI AutoPay and cards, retries for failed payments, RBI pre-debit notifications and webhooks. The exact percentage figures in the sources I found were inconsistent or cut off, so **check the live pricing page** before you rely on a number.
- **Cashfree and PayU** were not researched here. Compare at least one alternative before committing.
- **International cards** carry a higher fee than domestic payments. Not relevant unless you sell abroad.

### 4.2 Recommended design: a gateway-agnostic billing module

Keep gateway specifics behind one interface, so switching later does not touch product code.

| Entity | Notes |
| --- | --- |
| Plan | Starter, Business, Both Channels (PRD Section 10) |
| Subscription | Tenant, plan, status, current period, gateway reference |
| Invoice | Number, GST breakdown, status, PDF |
| PaymentEvent | Raw webhook payload, gateway event ID, processed flag |

**Flow:** choose plan, create the gateway subscription, customer authorizes the mandate, gateway sends a webhook, your database turns the entitlement on. Your database, updated only from **verified** webhooks, is the source of truth for what a tenant may use.

### 4.3 Entitlements

- Enforce the PRD tier table **server-side**, never only in the frontend: channels connected, history depth, seats, win-back, ratio alerts, cross-module correlation, chat. Add an external-channel entitlement only if WhatsApp is later approved.
- Each gated feature checks a tenant entitlement record.

### 4.4 Policies you must decide

| Decision | Options | Note |
| --- | --- | --- |
| Free trial | Mandate at trial start, or no card | Your questionnaire already offers a free month |
| Failed payment | Gateway retries, then a grace period, then restrict | I suggest about 7 days grace, restricting to read-only with alerts paused. A suggestion, not researched |
| Upgrade and downgrade | Prorate or change at next cycle | Changing at next cycle is simpler to build |
| Cancellation | End of paid period | Keep data for a defined retention window |
| Refunds | Policy text needed | Required for gateway onboarding |

### 4.5 Webhook rules

Verify the signature, store the raw event under its unique event ID, return success quickly, process as a job, and treat the subscription status as a state machine that tolerates events arriving late or out of order.

### 4.6 Compliance notes (confirm with a chartered accountant)

- A SaaS subscription is generally subject to **18% GST**, so invoices need a GST breakdown. Whether and when you must register depends on turnover thresholds, which I have not verified. Ask a CA.
- Never store card details. The gateway hosts payment pages and tokens.
- **Tally's terms for commercial use are still unverified.** Resolve this before you charge anyone.

### 4.7 Model A (on-site) billing

There is no server holding entitlements, so you need a small license service: a **signed license token** with an expiry, refreshed whenever the install is online, with an offline grace period. This is the one server you cannot avoid if you sell subscriptions to on-site installs.

---

## 5. Task breakdown with acceptance criteria

### Epic C — Live Tally connectivity (maps to PRD Epic 0 and 1)

**Implementation progress (13 Oct 2026):** T1–T7 are implemented and tested: read-only serialized transport, the verified debtor-ledger request, BOM/UTF-16-aware decoding and XML control sanitization, Decimal ledger parser, company guard, fixture-backed mock server, and private capture CLI. Mac-to-PC TCP and the ledger request capture both succeeded. The captures do not reconcile with the available debtor workbook; because the workbook file is older and a matching report period was not verified, this is unresolved rather than a valid parser acceptance result. The captured response to this request also lacks `SVCURRENTCOMPANY`, so live company guarding has not been demonstrated. Only the ledger master among the eight planned report families is verified; it does not contain the bill-wise debtor ageing needed by the MVP. Do not infer XML tags or report names. Raw captures belong only in git-ignored private folders.

| Task | Acceptance criteria |
| --- | --- |
| C1. Capture tooling and verified request set | Capture CLI is implemented; only the exact ledger request is verified, with debtor-ageing request still open |
| C2. Office verification and report captures | Partial: office LAN access and ledger capture verified; manual ageing XML/workbook reconcile; HTTP ageing request, live company identity, and other reports remain |
| C3. Build the mock Tally server | Implemented; registered synthetic response replay and unknown-request error tested |
| C4. Map debtor ageing against the mock | Parser implemented for verified manual XML shape, synthetic parser tests added, and private real XML/workbook pair reconciled; fixture-backed mock registration remains |
| C5. Live report-specific adapter run | Ledger transport/parser live run done; bill-wise ageing adapter run remains |
| C6. Change-detection fixtures | Not started; requires two real snapshots with a known difference |

### Epic H — Hosted-model foundations (required for selected hosted target; maps to PRD Epic 4 and 5)

| Task | Acceptance criteria |
| --- | --- |
| H1. Ingestion API with the Section 2.5 contract | Rejects wrong company, duplicate sequence, incomplete manifest |
| H2. Row-level security on every tenant table | Leak test returns zero rows across tenants |
| H3. PostgreSQL `jobs` table and workers | Concurrency test shows no job processed twice |
| H4. Alert deduplication | Retry test sends exactly one message |
| H5. Connector agent (Model B) | Survives internet outage and Tally restart, catches up, status shown honestly |
| H6. Load test | 200 simulated tenants at 8 parts per 30 seconds with no errors; record the result |

### Epic B — Billing (maps to PRD Phase 4)

| Task | Acceptance criteria |
| --- | --- |
| B1. Gateway comparison and choice | At least two gateways compared on fees, UPI AutoPay support, webhooks; choice recorded |
| B2. Billing module with plans, subscriptions, invoices | Test-mode subscription goes from signup to active entitlement |
| B3. Webhook handler | Duplicate and out-of-order events leave the correct final state |
| B4. Server-side entitlement checks for every gated feature | A Starter tenant cannot reach a Business feature by calling the API directly |
| B5. Failed-payment flow | Simulated failure follows the chosen grace and restriction policy |
| B6. GST invoice generation | Reviewed and approved by a CA |
| B7. License token (Model A only) | Expired token restricts the install after the offline grace period |

---

## 6. Open items to verify

| Item | Why it matters | Where to verify |
| --- | --- | --- |
| Tally alteration marker for incremental sync | Decides full versus incremental pulls | Office visit |
| Whether Tally's HTTP server has any authentication | Decides network safety rules | Office visit and Tally documentation |
| Behavior when Tally is mid-entry, or when the company changes | Decides retry and guard logic | Office visit |
| SAP Service Layer sessions and customer licenses | Could make polling a cost to the customer | SAP trial tenant and SAP documentation |
| SAP paging mechanism | Completeness of snapshots | SAP trial tenant |
| Whether on-premise SAP customers will expose the Service Layer | Decides if hosted SAP is feasible | Phase 3 contact |
| Gateway fees and an alternative gateway | Margin and choice | Live pricing pages |
| GST registration threshold and invoicing rules | Legal compliance | A chartered accountant |
| Tally terms for a commercial service | Legal risk | Tally's terms or Tally directly |
| WhatsApp provider/account model and cost policy | Evaluate only after demand, onboarding, opt-in, template, and operational needs are validated | Before considering external WhatsApp delivery |

---

## 7. Rules for the coding assistant

| Category | Content |
| --- | --- |
| **Decided (implement)** | Tally via HTTP/XML, no ODBC. Adapter pattern with one shared schema. Deterministic metrics engine. Polling, not push. Fresh, synced, stale states. SAP via Service Layer. SQLite for self-use. Replay-based development with fixtures. |
| **Decided (implement in the selected hosted rollout)** | Hosted LedgerSense with an office-side Tally connector using outbound authenticated HTTPS; hosted multi-tenant PostgreSQL with tenant isolation. |
| **Deferred (not in kickstart scope)** | Native browser push while the app is closed, WhatsApp, payment gateway integration, WebSockets, message brokers. Revisit WhatsApp only after its customer/account and cost model is validated. |
| **Verify (ask, do not guess)** | Anything in Section 6. If a Tally or SAP behavior is unknown, say so and ask for a captured sample. |
| **Never** | Put AI in any calculation. Invent report names or XML tags without a captured sample. Skip tests on the metrics engine. Merge tenant data. |