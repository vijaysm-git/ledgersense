# LedgerSense — Master Feature List

**Purpose:** a single, end-to-end inventory of every feature discussed for this product — built, planned, deferred, and explicitly out of scope — in one place. The PRD (separate document) organizes work by phase, architecture, and task; this document organizes it by *feature*, so nothing gets lost or silently reconsidered later without a reason on record.

**How to read the Status column:**

- ✅ **Built** — exists and verified on SAI's real data
- 🚧 **In progress** — implementation has started, but its acceptance criteria are not yet met
- 🔜 **Planned** — scoped in the PRD, not yet built, has a target phase
- ⏸ **Deferred** — considered, intentionally not being built yet, with a stated reason
- ❌ **Out of scope** — considered and explicitly excluded from this product's current direction
- 🚫 **Not a paid feature, ever** — exists natively in Tally/SAP already; redisplaying it alone is never sold as value (see Section 11's gating principle)

## Current development checkpoint — 13 Oct 2026

- Office connectivity is verified: Tally on the shop PC responds to XML over HTTP on port 9000. The measured full-ledger request returned HTTP 200 in about 1.9 seconds with an approximately 16 MB UTF-8 response, 721 ledgers, and no reported errors.
- The response identifies the active company as `SAI AUTO SPARES (2026-27)`. Ledger records include `ALTERID` and `GUID`, establishing candidate identity/change-marker fields that still need validation across repeated captures and company switches.
- Mac-to-PC access is now verified on the office LAN. A persistent Windows inbound allow rule is restricted to the Mac's current IP and TCP 9000; a conflicting broad block rule was disabled. Reserve the Mac IP in DHCP if this access is to remain stable. This is not internet access and does not establish Tally-level authentication.
- Parsing must handle UTF-8 deliberately, trim whitespace-padded numeric values, and account for the rupee symbol appearing as `?` in the observed response.
- Of the eight report families in the capture list, only the ledger master is verified. The full-ledger response provides balances but not the debtor ageing buckets required by the Receivables risk analysis.
- The read-only transport, exact verified debtor-ledger request template, UTF-8/UTF-16 decoder, Decimal ledger parser, company guard, fixture-backed mock server, and private capture CLI are implemented with tests. This adapter supports ledger balances only; it is not yet integrated as a dashboard sync.
- The actual ledger response was captured twice, but it does not reconcile with the older `templates/DEBTORS.xlsx`; that workbook file is dated 8 Oct while captures were made on 12 Oct, and its Tally report period was not verified. Treat this as an unresolved comparison, not as a parser defect or a successful reconciliation.
- The captured response to this request did not include `SVCURRENTCOMPANY`; company-guard behavior passes synthetic tests but a live company-identity guard is not yet demonstrated for this request.
- **Current blocker:** obtain a verified bill-wise debtor outstanding response with due dates/ageing for the correct company and report period, then reconcile totals and each bucket against a matching export. Do not guess report names or XML tags. Keep raw business captures private and out of source control.

---

## 1. Core Engine (channel-agnostic)

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 1 | Customer grouping (manual, persistent across syncs) | ✅ Built | Phase 0 | Proven on SAI's Sri Raja Rajeswari 3-ledger case |
| 2 | Concentration analysis (% of total, risk flags) | ✅ Built | Phase 0 | Confirmed 59% concentration finding |
| 3 | Age-weighted risk ranking / priority list | ✅ Built | Phase 0 | Confirmed via VISHNU-SALEM case |
| 4 | Anomaly flags (rule-based) | ✅ Built | Phase 0 | Confirmed via CASH SALES aged-balance case |
| 5 | Snapshot history & month-over-month change detection | 🔜 Planned | Phase 0/1 | The one capability Tally/SAP structurally cannot do alone |
| 6 | Customer inactivity / win-back list | 🔜 Planned | Phase 2 | Needs Sales voucher data, not just Sundry Debtors |
| 7 | Payables ageing (mirror of debtors) | ✅ Built | Phase 2 | Creditor Group Outstandings supported; credit-minus-debit balances and supplier age-risk ranking. Tally's 29-day bucket boundaries are mapped approximately to the shared debtor buckets; see implementation notes in the PRD. |
| 8 | Cross-customer benchmarking ("your concentration risk vs. similar businesses") | ⏸ Deferred | Phase 5+ | Needs enough real pilot customers to benchmark against; also reopens the data-sharing trust question raised during the desktop-vs-web discussion |

## 2. Tally Adapter

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 9 | Manual Tally export upload (Excel/CSV) | ✅ Built | Phase 0 | How SAI's actual data has been analyzed so far |
| 10 | Live Tally XML/HTTP connector (`localhost:9000`) | 🚧 In progress | Phase 0 | Mac-to-PC TCP and real XML capture are verified. Read-only HTTP/XML transport, ledger request, decoder/parser, company guard, fixture-backed mock, and private capture CLI are implemented/tested. Firewall allows only the Mac's current IP after disabling a conflicting explicit block. Reconciliation against an older export is unresolved; bill-wise debtor ageing request/mapping and dashboard sync remain open. See current checkpoint above. |
| 11 | Offline-safe sync: last-snapshot fallback with fresh / synced / stale status; alerts queue until internet returns | 🔜 Planned | Phase 0 | Required — Tally connection is not promised uninterrupted |
| 12 | Hosted delivery for paying Tally customers with a secure office-side connector | 🔜 Planned | Phase 4 | Hosted is the selected target. The connector, hosted ingestion, tenant isolation, safe updates, and operational support are not implemented; prove one customer before multi-tenant rollout. On-site remains a possible fallback. |

## 3. SAP Adapter

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 13 | SAP Business One Service Layer connector (OData) | 🔜 Planned | Phase 0 | Requires constant internet — architectural limit, not a bug |
| 14 | Session/certificate auth handling | 🔜 Planned | Phase 0 |  |
| 15 | Real-world validation against a live (non-trial) SAP B1 instance | 🔜 Planned | Phase 3 | Blocked on finding an actual SAP-using contact via the network survey |

## 4. Inventory Intelligence

*Honesty check applied first — same discipline as the debtor engine. Tally already has native stock ageing analysis and a manually-set reorder level field; neither is sold as a feature on its own.*

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 16 | Stock ageing analysis (slab-based) | 🚫 Not a paid feature | — | Native to Tally already — shown only as context, never the sell |
| 17 | Movement frequency / velocity per SKU | 🔜 Planned | Phase 2+ | Not a standard Tally report — computed from voucher history |
| 18 | Auto-computed reorder recommendation | 🔜 Planned | Phase 2+ | Tally shows shortfall against a level *you* set manually; this computes what that level should be, from real consumption history |
| 19 | Dead stock flag (ageing × velocity cross-reference) | 🔜 Planned | Phase 2+ | Combination Tally doesn't produce — aged *and* slow-moving together |
| 20 | Negative stock alert | ✅ Built | Phase 2+ | Deterministic warning from imported stock-ageing reports, surfaced in the in-app/browser alert feed |

## 5. Financial Statement Intelligence (P&L / Balance Sheet)

*Same honesty check: Tally and SAP both natively generate full P&L and Balance Sheet. Displaying them alone is explicitly never sold as a feature.*

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 21 | P&L / Balance Sheet display | 🚫 Not a paid feature | — | Native to Tally/SAP already |
| 22 | Ratio/margin trend analysis across snapshots | ✅ Built | Phase 2+ | P&L margin and Balance Sheet liquidity/working-capital comparisons across distinct saved report periods; a single period is a baseline only |
| 23 | Ratio threshold alerts | ✅ Built | Phase 2+ | Configurable in-app alerts for gross/net margin and current ratio; no external notification channel is wired yet |
| 24 | Cross-module correlation (margin × debtor concentration, etc.) | ✅ Built | Phase 2+ | In-app compound alert when configured gross-margin minimum and debtor-concentration trigger are both crossed |

## 6. Alerts & Notifications

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 25 | In-app/browser alert feed | ✅ Built | Phase 2 | Current deterministic findings; seen status stored in that browser; visible while LedgerSense is open, with no third-party message fee |
| 26 | Native browser push (background/closed tab) | ⏸ Deferred | Future | Separate from the in-app feed; requires permission UX, service workers, subscriptions, and push delivery |
| 27 | WhatsApp Business Platform alerts | ⏸ Deferred | Future | Revisit after validating demand, opt-in, templates, sender/account setup, delivery operations, and current costs; tier policy TBD |
| 67 | Evidence-linked deterministic business insights and suggested actions | ✅ Built | Phase 0+ | Overdue balances, high debtor concentration, aged/negative stock, deadstock, margin decline, and configured ratio alerts; source balances/book values are not promised savings or revenue |

## 7. AI Layer

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 28 | Tier 1 — plain-language change summaries | 🔜 Planned | Phase 2 | Cheap, lightweight model |
| 29 | Tier 2 — in-dashboard chat over your own data | 🔜 Planned | Phase 2 | Mid-tier model, still deterministic data underneath |
| 30 | Tier 3 — predictive pattern-finding ("who's about to go bad") | ⏸ Deferred | Not before Phase 5 | Hard-blocked on data volume, not model choice — needs months of multi-customer snapshot history to mean anything |

## 8. Lead Generation (separate module, not the core debtor engine)

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 31 | Win-back list (existing customers who went quiet) | 🔜 Planned | Phase 2 | Same as feature #6 above — uses Tally/SAP data already present |
| 32 | New-lead sourcing (businesses never sold to) | ❌ Out of scope (for now) | — | Needs an entirely different external data source (business directories — JustDial/IndiaMART/Google Business listings), not derivable from Tally/SAP at all |

## 9. Compliance

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 33 | GST compliance / filing features | ⏸ Deferred | — | Flagged as a regulated, frequently-changing domain — real risk if implemented incorrectly; not revisited until core product is proven |

## 10. Platform & Packaging

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 34 | Web app (browser-based) | 🔜 Planned | Phase 0 onward | Confirmed decision over desktop packaging |
| 35 | Desktop app (PyInstaller-packaged, local-only) | ❌ Out of scope (decided against) | — | Seriously evaluated — see trade-off table discussed earlier. Rejected because it breaks multi-user access, backup, and the Phase 5 benchmarking idea; reconsider only if customer trust in cloud sync becomes a real blocker during Phase 4 |

## 11. Commercial / Multi-Tenant

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 36 | Tenant data isolation | 🔜 Planned | Phase 4 | Required before onboarding customer #2 |
| 37 | Pricing tiers, gated on real cost/computation only (Section 10 of the PRD) | 🔜 Planned | Phase 4 | Nothing that's just Tally/SAP redisplay is ever paywalled — see gating principle |
| 38 | Per-tenant sync-health monitoring | 🔜 Planned | Phase 5 | Detects silently-stale connections across all customers, not just one |
| 39 | Documented support process | 🔜 Planned | Phase 5 |  |
| 42 | Verify Tally's terms permit a commercial service built on customers' Tally data | 🔜 Planned | Before Phase 4 | Unverified; free to check; does not block MVP or SAI self-use |

## 12. Go-to-Market Assets (not product features, but part of the plan)

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 40 | Market feasibility questionnaire | ✅ Built | Phase 1 | 23 questions, 5 sections, delivered as a Word doc |
| 41 | Standalone demo build (on SAI's own data) for network conversations | 🔜 Planned | Phase 1 | Uses SAI's data, never requires a prospect's data upfront |

## 13. Production Connectivity (Tally and SAP)

*Detail: PRD Section 16. Labels there: Decided, Option, Verify.*

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 43 | Snapshot manifest and completeness check (part count and checksums) | 🔜 Planned | Phase 0 | A half snapshot must never reach the metrics engine |
| 44 | Company guard (reject data from a mismatched Tally company) | 🔜 Planned | Phase 0 | Company identifier carried in every payload |
| 45 | SAP paging: follow next-page links until the last page | 🔜 Planned | Phase 0/3 | Exact mechanism to be verified on a SAP trial tenant |
| 46 | Normalized ingestion contract shared by both adapters (tenant, source, company, sequence, parts) | 🔜 Planned | Phase 0 contract, Phase 4 server API | One schema; the metrics engine never sees source-specific data |
| 47 | Tally incremental sync using an alteration marker | 🔜 Planned | Phase 2+ | Unverified that Tally exposes one; fall back to date-windowed pulls |
| 48 | Per-tenant SAP pull schedule and rate limit | 🔜 Planned | Phase 4 (hosted only) | Stops one slow customer starving others |
| 49 | Connector agent on the customer's Tally PC (outbound authenticated HTTPS, durable local queue, retry, health) | 🔜 Planned | Phase 4 (hosted target) | Selected prerequisite for hosted Tally sync; requires tenant-bound enrollment, credential revocation, versioning/updates, remote diagnostics, and a single-customer outage/recovery pilot |

## 14. Queueing and Multi-Tenant Safety

*Detail: PRD Section 17.*

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 50 | Local buffer queue on the customer side for alerts and pushes during outages | 🔜 Planned | Phase 2 | Applies to both delivery models |
| 51 | Alert deduplication (unique key and guarded send states) | 🔜 Planned | Phase 2 | A retry must never double-send |
| 52 | PostgreSQL-backed job queue (`SKIP LOCKED`) for recompute, alerts, AI calls, SAP pulls, webhooks | 🔜 Planned | Phase 4 (hosted only) | No separate broker needed at this scale |
| 53 | Row-level security with `tenant_id` on every table | 🔜 Planned | Phase 4 (hosted only) | Tenant comes from the credential, never from request data |
| 54 | Append-only snapshots and idempotent ingestion (unique tenant, source, sequence) | 🔜 Planned | Phase 4 (hosted only) | Replayed pushes are ignored |
| 55 | Per-tenant ordering (advisory lock) and out-of-order handling | 🔜 Planned | Phase 4 (hosted only) | Latest is decided by sequence, not arrival time |
| 56 | Optimistic concurrency on grouping edits | 🔜 Planned | Phase 4 (hosted only) | Two editors cannot silently overwrite each other |
| 57 | Load test: 200 simulated tenants, 8 parts per 30 seconds | 🔜 Planned | Phase 4/5 (hosted only) | Throughput figure in the PRD is an estimate until this runs |
| 58 | Message broker (Redis, RabbitMQ or Kafka) | ⏸ Deferred | — | Not needed at 10 to 200 tenants; revisit only on measured load |
| 59 | Cancel and replace the latest debtor/financial snapshot | ✅ Built | Development workflow | Report-type-scoped API deletion restores the previous snapshot and removes duplicate-hash protection for the cancelled statement import |
| 68 | Shared business-workflow navigation and persistent feature views | ✅ Built | Phase 0 onward | Home (`/`) is the general landing page; Receivables (`/receivables`), Insights, Payables, Inventory, Balance Sheet, and Profit & Loss are single-purpose destinations; URL state plus per-feature local-storage continuity |

## 15. Billing and Subscriptions

*Detail: PRD Section 18.*

| # | Feature | Status | Target Phase | Notes |
| --- | --- | --- | --- | --- |
| 59 | Payment gateway integration (UPI AutoPay and cards) | 🔜 Planned | Phase 4 | Razorpay researched; compare at least one alternative before choosing |
| 60 | Gateway-agnostic billing module (plans, subscriptions, invoices, payment events) | 🔜 Planned | Phase 4 | Gateway specifics behind one interface |
| 61 | Verified, idempotent webhook handler | 🔜 Planned | Phase 4 | Subscription status as a state machine tolerant of late or out-of-order events |
| 62 | Server-side entitlement enforcement of the pricing tiers | 🔜 Planned | Phase 4 | Frontend checks alone are not enough |
| 63 | Free trial flow | 🔜 Planned | Phase 4 | Policy undecided: mandate at trial start or no card |
| 64 | Failed-payment grace and restriction flow | 🔜 Planned | Phase 4 | Policy undecided; about 7 days grace suggested, not researched |
| 65 | GST invoice generation | 🔜 Planned | Phase 4 | Needs review by a chartered accountant |
| 66 | License token and small license server | ⏸ Deferred | Phase 4 (only if on-site is chosen) | The one server on-site subscriptions cannot avoid |
| 67 | International payments | ❌ Out of scope | — | Not relevant unless selling outside India |

## 16. Delivery Tasks for Connectivity, Hosted Foundations and Billing

*Full tables with acceptance criteria: PRD Section 19. See each task's current status in that section; tasks are not all at the same stage.*

| Epic | Tasks | Applies to |
| --- | --- | --- |
| C — Live Tally connectivity | C1 capture script and request list; C2 office visit and daily captures; C3 mock Tally server; C4 adapter against the mock (debtor totals match DEBTORS.xlsx); C5 one live run at the office; C6 change-detection fixtures (pure ledger diff utility and synthetic known-change tests implemented; persistent sync integration and real-source change evidence remain) | Epic 0 and 1 period |
| H — Hosted-model foundations | H1 ingestion API; H2 row-level security; H3 job table and workers; H4 alert deduplication; H5 connector agent; H6 load test | Required for the selected hosted target (Epic 4 and 5 period) |
| B — Billing | B1 gateway comparison; B2 billing module; B3 webhook handler; B4 server-side entitlements; B5 failed-payment flow; B6 GST invoices; B7 license token (on-site only) | Phase 4 |

---

## Summary Counts

| Status | Count |
| --- | --- |
| ✅ Built | 6 |
| 🔜 Planned | 50 |
| ⏸ Deferred | 6 |
| ❌ Out of scope | 3 |
| 🚫 Not a paid feature, ever | 2 |

---

## Why the Deferred/Out-of-Scope items are on this list at all

Every deferred or excluded feature stays on this document — not hidden, not forgotten — with the actual reason attached, so a future decision to revisit one is a deliberate choice against a stated reason, not an accidental reinvention of a conversation that already happened. Cross-reference: the full reasoning for each sits in the PRD (Sections 7, 10, 13) and in the project's working notes.

## Why two features are marked "Not a paid feature, ever"

Stock ageing and P&L/Balance Sheet display are both native, built-in reports in Tally and SAP already. Listing them here isn't a plan to build them — it's a record that they were considered and deliberately excluded from the pricing story, so nobody later re-proposes "let's show the P&L" as a sellable feature without re-deriving why that was already rejected.