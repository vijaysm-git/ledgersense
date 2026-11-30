# LedgerSense — Product Requirements Document

**Status:** Working plan, self-built, solo development **Owner:** Vijay (SAI Auto Spares) **Scope:** Foundation build → self-validation at SAI → pilot expansion to first 10 paying customers

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement & Product Vision](#2-problem-statement--product-vision)
3. [Users & Market Segments](#3-users--market-segments)
4. [Product Principles (Non-Negotiables)](#4-product-principles-non-negotiables)
5. [Core Architecture](#5-core-architecture)
   - [5.1 The Shared Adapter Pattern](#51-the-shared-adapter-pattern)
   - [5.2 Technology Stack](#52-technology-stack)
   - [5.3 Data Model](#53-data-model)
   - [5.4 Folder Structure](#54-folder-structure)
6. [Feature Set](#6-feature-set)
   - [6.1 Core Engine (Channel-Agnostic)](#61-core-engine-channel-agnostic)
   - [6.2 Tally Adapter](#62-tally-adapter)
   - [6.3 SAP Adapter](#63-sap-adapter)
   - [6.4 Alerts](#64-alerts)
   - [6.5 Inventory Intelligence](#65-inventory-intelligence)
   - [6.6 Financial Statement Intelligence](#66-financial-statement-intelligence-pl--balance-sheet)
   - [6.7 AI Layer (Tiered)](#67-ai-layer-tiered)
7. [Known Limitations & Honest Constraints](#7-known-limitations--honest-constraints)
8. [Development Phases](#8-development-phases)
   - [Phase 0 — Foundation](#phase-0--foundation)
   - [Phase 1 — Self-Validation at SAI](#phase-1--self-validation-at-sai)
   - [Phase 2 — Alerts & AI Layer](#phase-2--alerts--ai-layer)
   - [Phase 3 — SAP Real-World Validation](#phase-3--sap-real-world-validation)
   - [Phase 4 — Pilot Expansion: First 10 Paying Customers](#phase-4--pilot-expansion-first-10-paying-customers)
   - [Phase 5 — Production Hardening](#phase-5--production-hardening)
9. [Infrastructure & Production Cost](#9-infrastructure--production-cost)
10. [Pricing & Tiers](#10-pricing--tiers)
11. [Sales & Go-To-Market Plan](#11-sales--go-to-market-plan)
12. [Financial Projection — First 10 Customers](#12-financial-projection--first-10-customers)
13. [Risks & Open Questions](#13-risks--open-questions)
14. [Glossary](#14-glossary)
15. [Task-Centric Breakdown: Epics → Stories → Features → Tasks → Subtasks](#15-task-centric-breakdown-epics--stories--features--tasks--subtasks)

- [15.1 Scoping Note](#151-scoping-note)
- [15.2 Epic 0 — Foundation](#152-epic-0--foundation)
- [15.3 Epic 1 — Self-Validation at SAI](#153-epic-1--self-validation-at-sai)
- [15.4 Epic 2 — Alerts & AI Layer](#154-epic-2--alerts--ai-layer)
- [15.5 Epic 3 — SAP Real-World Validation](#155-epic-3--sap-real-world-validation)
- [15.6 Epic 4 — Pilot Expansion](#156-epic-4--pilot-expansion)
- [15.7 Epic 5 — Production Hardening](#157-epic-5--production-hardening)

16. [Production: Connecting Tally and SAP to the Backend](#16-production-connecting-tally-and-sap-to-the-backend)
17. [Queue Analysis and Preventing Data Clashes](#17-queue-analysis-and-preventing-data-clashes)
18. [Payment Gateway and Subscriptions](#18-payment-gateway-and-subscriptions)
19. [Task Breakdown: Connectivity, Hosted Foundations, Billing](#19-task-breakdown-connectivity-hosted-foundations-billing)
20. [Implementation Notes — Financial Reports and Replace Workflow](#20-implementation-notes--financial-reports-and-replace-workflow)
21. [Implementation Notes — Navigation, State, and Business Insights](#21-implementation-notes--navigation-state-and-business-insights)

---

## 1. Executive Summary

LedgerSense is a web app that connects to a business's existing accounting system — **Tally** or **SAP Business One** — and turns the books they already keep into concentration risk analysis, collection priorities, anomaly flags, and alerts. It does not replace Tally or SAP. It reads from them and surfaces what a flat ledger report doesn't compute on its own: which customers are secretly the same risk, which overdue accounts are small but urgent, and what changed since last month.

A company connects whichever system they already use — Tally or SAP — and gets the matching adapter. Everything above that layer (the dashboard, the risk engine, the alerts) is identical regardless of which system feeds it.

This document covers the build from first line of code through onboarding the first 10 paying customers. It does not assume outsourced development — every phase assumes solo, self-built work.

---

## 2. Problem Statement & Product Vision

Wholesale and distribution businesses using Tally or SAP already have the raw data needed to answer questions like "who owes me the most, really?" or "which account is quietly going bad?" — but their accounting software shows ledger-level numbers, not customer-level judgment. Nothing in Tally or SAP will tell you that three separate ledger accounts are actually the same customer, or that a small, fully-overdue account deserves more urgent attention than a large, mostly-current one. That cross-referencing is manual, easy to skip when busy, and gets skipped in practice.

**Core proposition:** connect the books you already keep, and get the judgment layer on top of them — without replacing the system you already trust for your actual accounting.

---

## 3. Users & Market Segments

| Segment | Description | Channel |
| --- | --- | --- |
| Primary pilot user | SAI Auto Spares (Salem) — single business, Tally | Tally |
| Target expansion segment | Wholesale/distribution/stockist-tier businesses in Vijay's existing network | Tally (majority, unconfirmed split) or SAP (larger distributors) |
| Out of scope for now | Phone-app-only businesses (Vyapar, myBillBook, Zoho Books users) and paper-ledger businesses | Neither adapter covers these; would require a CSV/Excel intake path, not scoped in this document |

**Open item carried into Phase 1:** the actual Tally-vs-SAP split within the target network is not yet known. A short outreach task is included in Phase 1 specifically to answer this before pilot expansion decisions are finalized.

---

## 4. Product Principles (Non-Negotiables)

These were established over the course of planning this product and apply to every phase below:

1. **The core metrics (grouping, concentration %, risk score, ageing) are deterministic code, never AI-generated.** Financial numbers must be auditable and reproducible, not model output.
2. **No claim of "seamless" or "uninterrupted" live sync, for either channel.** Both Tally and SAP integrations can fail (machine off, Tally closed, network issue, SAP session expiry) — the product detects and flags staleness, it does not promise it never happens.
3. **No feature ships to a pilot customer before it has run on SAI's own data first.** Self-use is the QA environment.
4. **No predictive/pattern-based AI feature is built or marketed until there is enough historical snapshot data across enough customers to make it real**, not before.
5. **Pricing is set from real conversations with real prospects, not invented numbers.** Every price in Section 10 is a starting point for those conversations, not a fixed decision.

---

## 5. Core Architecture

### 5.1 The Shared Adapter Pattern

This is the single most important architectural decision in the product. Tally and SAP are structurally different (local XML/HTTP vs. internet-dependent REST/OData, different auth models, different data shapes) — but everything above the connection layer must not care which one is feeding it.

```
[ Tally Adapter ]        [ SAP Adapter ]
       │                        │
       └───────────┬────────────┘
                    ▼
        [ Shared Internal Schema ]
     (Ledger, Group, Snapshot, Party)
                    │
                    ▼
        [ Metrics Engine — deterministic ]
  (grouping, concentration %, risk score,
   ageing buckets, anomaly rules, change detection)
                    │
                    ▼
      [ Dashboard, Alerts, AI Summary Layer ]
```

Each adapter's only job is to translate its source system's data into the same shared schema. The metrics engine, dashboard, alerts, and AI layer are written once and never touch Tally- or SAP-specific logic directly.

**Tally connection approach:** the Tally adapter talks to Tally's HTTP/XML server directly (`localhost:9000`, or the Tally PC's address on the office network). For SAI (Phases 0-3) the product runs in the office, on the same network as Tally. Nothing about Tally is exposed to the internet. The selected paying-customer target is hosted LedgerSense with an office-side connector making outbound authenticated HTTPS connections; this enables remote dashboard access without requiring a customer VPN or public Tally endpoint. The connector and hosted sync are not implemented yet (Sections 13 and 16).

- **Polling cadence (default):** key metrics every 30-60 seconds, heavier reports (ageing, stock, P&L) every few minutes. Tally is request/response only, so this is near-real-time, not true real-time.
- **Sync states shown to the user:** fresh, synced, or stale, each with the time of the last successful pull. The product never claims "always live."
- **Outage behavior:** if Tally is closed or the office internet is down, the adapter keeps the last snapshot and marks it stale. Alerts queue locally and send when the internet returns.
- **ODBC is not used.** HTTP/XML is the integration mechanism.
- **For the selected hosted paying-customer target:** Tally is not reachable from a hosted server, so an office-side connector (outbound authenticated HTTPS, local queue and retry) is required. Do not expose Tally port 9000 or require customers to configure an inbound VPN.
- **Development-only setup (does not affect the product):** when developing from a remote machine, record real XML responses from the shop PC once and replay them with a small mock Tally server. Live checks are done at the shop, or over a free private-network tool.

SAP does not need any of this: its Service Layer is reachable over HTTPS by design, and it requires internet. Production detail is in Sections 16 to 19.

### 5.2 Technology Stack

| Layer | Choice | Rationale |
| --- | --- | --- |
| Backend | Python (FastAPI) | Mature libraries for both XML (Tally) and REST/OData (SAP); fast to iterate solo |
| Tally adapter | `requests` + hand-built XML envelopes against local HTTP server (port 9000) | Matches Tally's documented request/response model |
| SAP adapter | `requests` against SAP Business One Service Layer (OData v2/v4), explicit session/cert handling | SAP's Service Layer is REST-based and documented; no proprietary SDK required |
| Shared schema layer | Internal Python models, independent of either adapter | Enables the adapter pattern in 5.1 |
| Database | SQLite (Phase 0–1), migrate to Postgres at Phase 4 (multi-tenant) | SQLite is sufficient and free for solo/single-tenant use; Postgres needed once multiple customers write concurrently |
| Frontend | Next.js (React-based) | Browser-based web app; built after the backend logic is locked, then wired to it |
| Alerts | In-app/browser-visible alert feed first; WhatsApp Business Platform is deferred until later | No third-party message fee for the initial release; browser alerts are visible while LedgerSense is open |
| AI layer | Hosted LLM API (Claude Haiku-class for summaries, mid-tier for chat) | Pay-per-use, no self-hosted model needed at this scale |
| Hosting | Single VPS, scaling only when tenant count requires it | See Section 9 |

### 5.3 Data Model

- **Party** — a customer/business entity, independent of which ledger name(s) represent them
- **Ledger** — a raw account as it appears in the source system (Tally ledger name, or SAP Business Partner code)
- **Group** — user-confirmed mapping of one or more Ledgers to one Party
- **Snapshot** — a full sync event: timestamp, source channel, all ledger balances/buckets at that moment
- **SnapshotLine** — per-ledger values within a Snapshot (enables month-over-month change detection)
- **AnomalyRule** — rule definitions (pattern → expected behavior → flag condition), channel-agnostic
- **Tenant** — (introduced at Phase 4) the business account owning its own Parties/Ledgers/Snapshots, isolated from every other Tenant

### 5.4 Folder Structure

```
ledgerlens/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── adapters/
│   │   │   ├── tally/
│   │   │   │   ├── connector.py
│   │   │   │   └── xml_templates.py
│   │   │   └── sap/
│   │   │       ├── connector.py
│   │   │       └── odata_mappings.py
│   │   ├── core/                     # channel-agnostic, the actual product
│   │   │   ├── grouping.py
│   │   │   ├── concentration.py
│   │   │   ├── risk_score.py
│   │   │   ├── anomalies.py
│   │   │   └── change_detection.py
│   │   ├── ai/
│   │   │   ├── summary.py            # Tier 1
│   │   │   └── chat.py               # Tier 2
│   │   ├── alerts/
│   │   │   └── rules.py                # deterministic triggers for the in-app alert feed
│   │   ├── storage/
│   │   │   ├── models.py
│   │   │   └── db.py
│   │   └── api/
│   │       └── routes.py
│   ├── tests/
│   │   ├── test_grouping.py
│   │   ├── test_concentration.py
│   │   └── test_risk_score.py
│   ├── requirements.txt
│   └── config.yaml
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx
│   │   │   ├── Concentration.jsx
│   │   │   ├── PriorityList.jsx
│   │   │   ├── Anomalies.jsx
│   │   │   ├── WhatChanged.jsx
│   │   │   ├── GroupingEditor.jsx
│   │   │   └── ChatPanel.jsx
│   │   └── components/
│   └── package.json
└── README.md
```

---

## 6. Feature Set

### 6.1 Core Engine (Channel-Agnostic)

- Customer grouping (manual, persistent across syncs)
- Concentration analysis — % of total owed per customer group, ranked, risk-flagged
- Age-weighted risk ranking — surfaces small-but-fully-overdue accounts, not just large balances
- Anomaly flags — rule-based, explicit (e.g., a cash-type ledger carrying aged balances)
- Snapshot history & change detection — what moved since the last sync, per customer

### 6.2 Tally Adapter

- Connects via local XML/HTTP server (default `localhost:9000`)
- Pulls Sundry Debtors (and, from Phase 2 onward, Sales/Purchase vouchers for win-back and payables features)
- On-demand pull (page load/refresh) or scheduled poll for alerts
- Fallback to last synced snapshot, flagged stale, if Tally is unreachable

### 6.3 SAP Adapter

- Connects via SAP Business One Service Layer (OData v2/v4 REST API)
- Session-based authentication with certificate handling
- Pulls Business Partner balances and ageing-equivalent data
- Requires active internet connectivity (no offline fallback possible — architectural limit of SAP's own Service Layer)
- Same fallback-to-last-snapshot behavior as Tally when unreachable

### 6.4 Alerts

The initial alert channel is an in-app/browser-visible feed in LedgerSense. It gives users a low-cost way to review important changes while the dashboard is open, without per-message provider charges. It is not a native browser push service and does not promise delivery when the browser is closed.

- Threshold-based triggers: new HIGH concentration flag, bucket crossed (e.g., into 60–90 or >90 days), new ledger/party appeared, negative stock, dead-stock flag, ratio threshold crossed.
- **Kickstart release:** show current deterministic alerts in the signed-in web app, with seen status saved in that browser and links to the supporting report. This is not a cross-device or historical event log. Do not build Telegram delivery.
- **Later option:** WhatsApp delivery can be considered after validating demand and designing customer opt-in, template compliance, sender/account ownership, per-tenant setup, cost controls, and delivery failure handling. Pricing/tier policy is intentionally undecided; do not bake old Meta/BSP estimates into unit economics.
- Native browser push notifications (including when the tab is closed) are a separate future feature requiring permission UX, service workers, subscriptions, and push delivery infrastructure.

### 6.5 Inventory Intelligence

**Honesty check applied first, same discipline as the debtor engine (Section 7):** Tally already has native stock ageing analysis (slab-based) and a manually-set reorder level field per item. Neither of those, shown as-is, is a paid feature — it's Tally's own report in a different box.

What's genuinely new:

- **Movement frequency / velocity** — not a standard Tally report; computed from voucher history (stock in/out per SKU per period)
- **Auto-computed reorder recommendation** — Tally shows shortfall against a level you set manually; this computes what that level *should* be from actual consumption history, which Tally never does
- **Dead stock flag** — cross-references ageing *and* velocity together (aged **and** slow-moving = compounding risk), a combination Tally doesn't produce
- **Negative stock alert** — a visible warning is the value, not the underlying number, which Tally can already show if you go looking

### 6.6 Financial Statement Intelligence (P&L / Balance Sheet)

**Same honesty check, stated plainly:** Tally and SAP both natively generate full P&L and Balance Sheet. Displaying them in the dashboard, by itself, is pure redisplay with zero differentiation — this is explicitly **not** sold as a feature on its own.

What's genuinely new:

- **Trend/ratio analysis across saved snapshots** (margin drifting over months) — impossible from any single Tally/SAP view, requires the snapshot history already scoped in Section 6.1
- **Threshold alerts on ratios** (e.g., gross margin drops below a set level, current ratio deteriorates)
- **Cross-module correlation** — e.g., thin margin *and* high debtor concentration flagged together as a compound risk signal. Neither Tally nor SAP combines these dimensions at all, at any price — this is the single hardest-to-replicate feature in the whole product, because it requires the shared schema (Section 5.1) pulling from multiple report types at once.

### 6.7 AI Layer (Tiered)

| Tier | What it does | Model need | When it ships |
| --- | --- | --- | --- |
| 1 | Plain-language summary of what changed | Cheap, lightweight model | Phase 2 |
| 2 | In-dashboard chat over your own computed metrics | Mid-tier model | Phase 2 |
| 3 | Predictive pattern-finding (who's about to go bad) | Not a model problem — blocked on data volume | Not before enough multi-month, multi-customer snapshot history exists — earliest realistically Phase 5+ |

---

## 7. Known Limitations & Honest Constraints

These are stated explicitly so they're never accidentally promised to a customer:

- **Tally:** local-network only, single active company at a time, no push/webhooks (poll-based only), requires Tally open with the company loaded to get live data.
- **SAP:** requires constant internet connectivity, session-based auth with certificate handling, \~5-second delay on first authenticated call (per SAP's own documentation), Service Layer must be installed alongside the SAP server itself (not remotely installable).
- **Whichever way the product runs, software on or near the customer's Tally PC reads their live accounting data.** It must be read-only toward Tally, protected on the office network, encrypted in transit, and explained honestly during onboarding, not treated as a minor install step.
- **Neither channel can be promised "seamless" or "never interrupted."** Both will have real-world sync failures (machine off, network issue, session expiry) — the product's job is to detect and flag that clearly, not to pretend it can't happen.
- **A third ERP (beyond Tally/SAP) is explicitly out of scope** for this document. Each additional ERP is its own multi-week build with its own ongoing maintenance burden — not a toggle on the existing adapters.
- **A custom/in-house ERP a distributor might run is not a reusable connector** — it would be a one-off integration unique to that single customer, a fundamentally different cost shape than Tally or SAP.

---

## 8. Development Phases

Each phase has explicit tasks and a validation gate. **Do not proceed to the next phase until its gate is met** — this is what turns "building a lot of features" into "building the right features in the right order."

### Phase 0 — Foundation

**Goal:** A working core engine with both adapters built in parallel, tested against real/available data for each channel.

**Current status (13 Oct 2026): IN PROGRESS — exit gate not met.** Manual-import analysis, dashboard modules, the deterministic core, and Tally adapter transport/parsing groundwork exist. The Mac has made a successful office-LAN request to Tally. However, the live Tally work currently covers ledger balances only: bill-wise ageing has not been captured or mapped, the available debtor export is not confirmed to be the same report period and did not reconcile, the live company guard is not demonstrated, and SAP has no adapter. The checkboxes below describe the Phase 0 deliverables/gate as a whole; completing transport tests does not complete the phase.

**Tasks:**

- [ ] Build shared internal schema (Party, Ledger, Group, Snapshot, SnapshotLine) — application storage and calculations exist, but the PRD shared adapter/snapshot schema and ingestion path are not complete.
- [ ] Build core engine: grouping, concentration %, risk score, ageing buckets, anomaly rules, change detection — with automated tests for each (known input → known correct output). Existing analysis and insight rules have tests; a deterministic ledger-snapshot diff utility now has known-change/add/remove tests, but persistence/sync integration, complete-snapshot validation, and real change-detection evidence remain open.
- [ ] Build Tally adapter, test against SAI's live Tally instance — T1–T7 transport, ledger request/parser, company guard, mock server, and capture tooling are implemented and tested; bill-wise ageing, live company guard, matching-period reconciliation, and live-vs-mock report acceptance remain open.
- [ ] Build SAP adapter, test against a SAP Business One trial/demo environment (no live customer yet) — not started.
- [x] Build basic dashboard UI: concentration view, priority list, ageing summary, anomalies — implemented for manual imports; this does not establish live adapter data.

**Validation gate to proceed to Phase 1:**

- Both adapters correctly pull and map data into the shared schema with zero reconciliation errors (bucket totals match source system's own totals, as was verified for the original Tally workbook)
- Core engine's calculations verified by hand against at least one real dataset (SAI's)
- Automated tests pass for every core engine function

---

### Phase 1 — Self-Validation at SAI

**Goal:** Prove the Tally channel changes a real decision at SAI. (The SAP channel cannot be validated this way — SAI doesn't run SAP — so SAP validation is deferred to Phase 3.)

**Tasks:**

- [ ] Deploy the app on a dedicated always-on local machine at SAI, connected to the live Tally instance
- [ ] Run for a minimum of one full month
- [ ] Surface at least one specific finding (concentration, priority list, or anomaly) to whoever holds credit-decision authority at SAI
- [ ] Log what was shown and what was decided — including "shown, no action taken, here's why" as a valid outcome
- [ ] **Parallel, non-blocking task:** survey the existing 100–200 contact network specifically on what accounting system they use (Tally, SAP, other, none) — this answers the open question in Section 3 and directly informs Phase 4 sequencing
- [ ] **Parallel task:** build a demo version of the core dashboard (concentration, priority list, ageing) running on SAI's own already-collected data, to show alongside the questionnaire during network conversations. Use SAI's data for this demo, not a prospect's — nobody needs to hand over their own live financials just to see what the tool looks like. A prospect's own data only enters the picture later, once they're interested enough to share it (the "free five-minute check" approach established earlier) — not as a prerequisite for the demo itself.

**Validation gate to proceed to Phase 2:**

- At least one finding from the tool led to a documented, real action or deliberate non-action at SAI
- The dashboard was opened and used without being reminded, at a regular cadence (weekly or more), for the full validation month
- The network survey has at least 10–15 responses on what ERP they use

---

### Phase 2 — Alerts & AI Layer

**Goal:** Add the notification layer and the two proven-useful AI tiers, still self-use only at this point.

**Tasks:**

- [x] Build the in-app/browser-visible alert feed and threshold-trigger logic; no external notification provider in the kickstart release
- [ ] Run alerts for at least 2 weeks against known test thresholds, confirm zero false positives/negatives
- [ ] Build Tier 1 (plain-language summary) using a lightweight LLM call
- [ ] Build Tier 2 (in-dashboard chat) using a mid-tier LLM call
- [ ] Add Sales/Purchase voucher pulls (both adapters) to support win-back list and payables ageing

**Validation gate to proceed to Phase 3:**

- Alerts have fired correctly, with no false alarms, for at least one full monitoring cycle
- Summary and chat outputs checked against raw numbers for accuracy on at least 10 sample queries each
- Win-back list and payables ageing produce sensible output on SAI's own data

---

### Phase 3 — SAP Real-World Validation

**Goal:** Prove the SAP adapter works on a real SAP Business One instance, not just a demo environment — this requires finding an actual SAP-using contact, likely surfaced by the Phase 1 network survey.

**Tasks:**

- [ ] From the network survey, identify at least one real distributor-tier contact running SAP Business One
- [ ] Get permission to connect (or receive an export from) their live SAP instance
- [ ] Run the SAP adapter against their real data, reconcile output against their own understanding of their book
- [ ] Walk them through at least one finding, the same way the Sri Raja Rajeswari/VISHNU findings were walked through at SAI

**Validation gate to proceed to Phase 4:**

- SAP adapter pulls and computes correctly against a real, live SAP B1 instance with zero data-integrity errors
- The SAP-using contact confirms at least one finding is accurate and relevant to their business

---

### Phase 4 — Pilot Expansion: First 10 Paying Customers

**Goal:** Convert validated proof into the first real revenue, on both channels.

**Tasks:**

- [ ] Finalize starting price tiers (Section 10) — treated as a starting point for conversation, not fixed
- [ ] Approach network contacts directly, using the specific proof story (findings + decision made), not a pitch deck
- [ ] Onboard the first customer manually, white-glove, on whichever channel (Tally or SAP) they use
- [ ] Decide the delivery model for paying Tally customers (on-site install, or hosted with a connector agent), then set it up per customer and test alert delivery — this is new work not required during self-use at SAI
- [ ] Add minimal multi-tenant data isolation (Tenant model from Section 5.3) before onboarding a second customer
- [ ] Iterate pricing based on real conversations — adjust Section 10's numbers as real answers come in
- [ ] Repeat onboarding up to 10 customers total, across both channels

**Validation gate to proceed to Phase 5:**

- At least 1 of the 10 is an actual paying customer (money changed hands, not "would pay")
- At least 3 of 10 are using the app weekly without reminders after one month
- A tenant-isolation check confirms no data has crossed between customer accounts

---

### Phase 5 — Production Hardening

**Goal:** Make the 10-customer version sustainable before considering further growth.

**Tasks:**

- [ ] Migrate from SQLite to Postgres if concurrent load requires it
- [ ] Add sync-health monitoring per tenant (detect silently-stale connections across all 10, not just one)
- [ ] Document a basic support process (who gets pinged when something breaks, for which channel)
- [ ] Reassess SAP adapter maintenance load based on real experience from Phase 3–4
- [ ] Revisit whether Tier 3 AI (predictive) is now viable, based on accumulated snapshot history across the 10 customers
- [ ] Decide — based on real data, not assumption — whether a third ERP or the Excel/CSV fallback path is worth building next

**Validation gate (for whatever comes after this document):**

- Monitoring and support process both functioning in practice, not just documented
- Revenue from the 10 customers exceeds infrastructure + support time cost (Section 12)

---

## 9. Infrastructure & Production Cost

| Stage | Monthly cost |
| --- | --- |
| Phase 0–1 (self-use at SAI) | \~₹0 — runs on a local machine, no cloud hosting needed |
| Phase 2 (in-app alerts added) | No third-party notification fee; LLM usage at this volume is negligible (low hundreds of rupees at most) |
| Phase 4 (10 paying customers) | \~₹1,500–4,000/month — small VPS + database + LLM usage at low volume |
| Phase 5 (hardening) | \~₹3,000–8,000/month — adds monitoring tooling and possibly managed Postgres |

This stays small because hosting is genuinely cheap at this scale (see earlier analysis) — the real cost throughout every phase is time, which this document doesn't price in, per your instruction to set that aside.

---

## 10. Pricing & Tiers

Anchored to real comparable products (myBillBook ₹199–399/mo, Vyapar \~₹280–350/mo equivalent, Zoho Books ₹749–9,599/mo) — LedgerSense sits below full accounting suites since it's a layer on top of books already kept, not a replacement.

**Gating principle (stated explicitly so it's never accidentally violated):** nothing that is simply Tally or SAP's own native report, redisplayed, is ever paywalled — the core computed engine (grouping, concentration, risk-weighted ranking, anomaly flags, auto-reorder recommendations) is available at every tier, including Starter. What's gated is genuinely new computation or service value: which channels are connected, depth of historical trend analysis, and cross-module correlation — none of which exists anywhere in Tally or SAP at any price. In-app/browser alerts are included at all tiers; no external alert channel is committed or priced yet.

| Feature | Starter (₹499–799/mo) | Business (₹1,299–1,999/mo) | Both Channels (₹1,999–2,999/mo) |
| --- | --- | --- | --- |
| Channels connected | 1 (Tally *or* SAP) | 1 (Tally *or* SAP) | Both |
| Core engine — grouping, concentration, risk ranking, anomaly flags | ✅ | ✅ | ✅ |
| Auto-computed reorder recommendation, dead-stock flag, negative-stock alert | ✅ | ✅ | ✅ |
| Alerts — in-app/browser (while signed in) | ✅ | ✅ | ✅ |
| Alerts — WhatsApp | Deferred; cost and account model TBD | Deferred; cost and account model TBD | Deferred; cost and account model TBD |
| Snapshot/trend history | Last 3 months | Full history | Full history |
| Win-back list, payables ageing | ❌ | ✅ | ✅ |
| Ratio trend alerts (P&L/Balance Sheet) | ❌ | ✅ | ✅ |
| Cross-module correlation (margin × debtor risk, etc.) | ❌ | ❌ | ✅ (only tier where both books exist to correlate) |
| Tier 2 AI chat | ❌ | ✅ | ✅ |
| Seats | 1 | Up to 3 | Up to 5 |

**These are starting points for Phase 4 conversations, not fixed prices.** Per Product Principle 5, actual pricing gets set from what real prospects say, not from this table alone. If a prospect asks "why does this cost money when Tally already shows this" — the honest, defensible answer is: it doesn't, for anything in this table. Every paid feature is genuinely new computation or service value beyond what Tally/SAP already provides. Billing mechanics are in Section 18.

---

## 11. Sales & Go-To-Market Plan

- **Channel:** direct relationships from the existing 100–200 contact network — not advertising, not a funnel.
- **Approach:** lead with a specific finding from the prospect's own data (the "free five-minute check" method), not a feature pitch.
- **Price discovery:** ask directly what they'd pay, in the same conversation where the finding is shown — let early real answers correct Section 10's numbers.
- **Channel-matching:** the Phase 1 network survey determines how many prospects are Tally vs. SAP, which determines onboarding order in Phase 4.

---

## 12. Financial Projection — First 10 Customers

If all 10 customers landed on the ₹1,999/month "Both Channels" tier:

| Item | Monthly |
| --- | --- |
| Revenue (10 × ₹1,999) | ₹19,990 |
| Infrastructure cost | \~₹2,000–4,000 |
| WhatsApp alerts | Deferred; excluded from initial service-cost estimate |
| **Cash remaining before deferred WhatsApp costs** | **\~₹15,990–17,990/month** |

**Two honest caveats, carried from earlier analysis:**

1. This excludes your own time entirely, by your explicit instruction — it is a cash-only projection, not a full cost picture.
2. Every number in this table depends on Section 10's prices actually being accepted by real customers — which hasn't happened yet. This projection becomes real only as Phase 4 converts prospects into payers.

---

## 13. Risks & Open Questions

- **Tally-vs-SAP split in the actual target network is unknown** until the Phase 1 survey runs — building SAP in parallel is a bet until that data comes back.
- **SAP's internet-dependency** means a SAP-based customer's experience will differ from a Tally-based one (no offline fallback at all) — worth setting that expectation with SAP customers specifically during Phase 4 onboarding.
- **Solo-builder single point of failure** — every phase above assumes one person building, testing, and supporting. No redundancy plan exists if that person is unavailable for an extended period.
- **Financial data integrity risk** — a wrong number in concentration or risk scoring is worse than a missing feature; Phase 0's automated-test requirement exists specifically to manage this risk, and should not be skipped under time pressure.
- **Connector maintenance is a standing cost, not a one-time one** — both Tally and SAP can change behavior with their own updates, independent of anything in this plan.
- **Tally licensing for commercial use is unverified (must be checked before charging anyone).** Tally's HTTP/XML interface is documented for integration, and TSS is not needed for it, but whether Tally's terms permit building and selling a commercial service on top of customers' Tally data has not been confirmed. This costs nothing to check and should be resolved from Tally's own terms (or by asking Tally directly) before Phase 4. It does not block building the MVP or self-use at SAI.
- **On-site fallback:** per-customer installs mean many copies to update and support. Updates, backups of each customer's snapshot history, Windows environments, antivirus interference, and PCs that get switched off are all real work. An update mechanism and a backup approach are not yet scoped in any phase.
- **WhatsApp alerts are deferred:** Meta/BSP pricing, customer opt-in, templates, sender/account ownership, and per-tenant onboarding must be resolved before implementation. Initial alert delivery is in-app/browser-visible only; no Telegram channel is planned.
- **Selected deployment model:** paying-customer target is hosted LedgerSense with an outbound office-side connector for Tally. Phases 0-3 continue on-site at SAI for validation. Hosted multi-tenancy, connector operations, and sync-health monitoring are required before hosted rollout and are not implemented yet. Validate Tally reports and commercial-use terms before charging customers.
- **Hosted operating cost and effort:** Supabase Free is for development/prototyping and may pause; Supabase currently lists Pro from US$25/month with compute credits for one Micro instance. This is not the full service cost: application hosting, monitoring, backups, notifications, taxes, and support are additional or usage-dependent. Connector packaging, security maintenance, updates, and customer support are recurring work. Recheck current pricing and produce a full pilot budget before launch.
- **Open:** should the Excel/CSV fallback path (for non-Tally, non-SAP businesses identified in Section 3) be added as a Phase 6, or left out entirely? Not decided in this document.

---

## 14. Glossary

- **Adapter** — the piece of code that translates one ERP's native data format into LedgerSense's shared internal schema
- **Snapshot** — one full sync event's worth of data, saved so future syncs can be compared against it
- **Tenant** — one customer business's isolated data within the multi-customer version of the app
- **Tier 1/2/3 AI** — the three AI capability levels defined in Section 6.5, ranging from simple text generation to (not-yet-buildable) predictive pattern-finding

---

## 15. Task-Centric Breakdown: Epics → Stories → Features → Tasks → Subtasks

### 15.1 Scoping Note

Breaking every phase down to the subtask level today would mean detailing work that's months away and will likely change once Phase 0–1 are actually done — that detail would be speculative, not useful. So this section goes to full **Task → Subtask → Acceptance Criteria** depth for **Epic 0 and Epic 1** (the work starting now), and stops at **Epic → Story → Feature → Acceptance Criteria** for Epics 2–5, which get broken down to task level as each one is actually reached. This mirrors how a real backlog is kept: near-term work detailed, far-term work at roadmap level.

Every Task below carries its own **Acceptance Criteria** — the specific, checkable condition that must be true before the task counts as done. This is deliberately stricter than the Phase-level validation gates in Section 8: a Task's acceptance criteria is about whether *that piece of work* is correct; a Phase's validation gate (Section 8) is about whether the *whole phase* is worth building on top of.

---

### 15.2 Epic 0 — Foundation

**Epic goal:** A working core engine with both adapters, correct on real/available data for each channel. *(Maps to Phase 0, Section 8.)*

#### Story 0.1 — As the builder, I can pull live ledger data from Tally into the shared schema

**Feature 0.1.1 — Tally XML Connector**

- **Task 0.1.1.1 — Build the XML request for Group Outstandings**
  - Subtask: Confirm the exact `ENVELOPE → HEADER → BODY` structure Tally expects for the Group Outstandings report (TDL reference or a known-working example)
  - Subtask: Write a request-builder function parameterized by date range and company name
  - Subtask: Send a test POST to `localhost:9000` and capture the raw XML response
  - **Acceptance criteria:** A POST request built by this function, sent to SAI's live Tally, returns a non-error XML response containing at least one `<LEDGER>` entry.
- **Task 0.1.1.2 — Build the XML response parser**
  - Subtask: Parse the raw XML with `xml.etree.ElementTree`
  - Subtask: Map each parsed ledger into the draft internal schema (name, pending, bucket amounts)
  - Subtask: Handle malformed or missing XML without crashing (log and skip)
  - **Acceptance criteria:** Parsed output on SAI's live data matches the already-verified DEBTORS.xlsx totals exactly — grand total and every bucket total to the rupee.

**Feature 0.1.2 — SAP Service Layer Connector**

- **Task 0.1.2.1 — Build the session/auth handler**
  - Subtask: Obtain a SAP Business One trial/demo tenant
  - Subtask: Implement the login call and session cookie reuse
  - Subtask: Implement re-authentication on session expiry
  - **Acceptance criteria:** 10 consecutive authenticated calls against the trial tenant succeed with no auth errors.
- **Task 0.1.2.2 — Build the Business Partner/balance puller**
  - Subtask: Identify the correct OData entity/query for partner balances
  - Subtask: Map the response into the shared schema
  - **Acceptance criteria:** At least one real or trial Business Partner's balance is pulled and correctly mapped into the shared schema fields.

#### Story 0.2 — As the builder, I have one schema both adapters feed into

**Feature 0.2.1 — Shared schema models (Party, Ledger, Group, Snapshot, SnapshotLine)**

- **Task 0.2.1.1 — Define the models**
  - Subtask: Define fields and relationships for each model
  - Subtask: Write the schema-creation/migration script
  - **Acceptance criteria:** Both the Tally adapter's and the SAP adapter's output can be saved through the same storage code, with no adapter-specific branching in that layer.

#### Story 0.3 — As the builder, I can trust the math

**Feature 0.3.1 — Grouping & concentration**

- **Task 0.3.1.1 — Port grouping/concentration logic from the earlier Excel build**
  - Subtask: Reuse the grouping approach already proven in the Excel workbook
  - Subtask: Write a unit test using SAI's known numbers as the fixture (Sri Raja Rajeswari = 59% concentration)
  - **Acceptance criteria:** The unit test asserts concentration % = 59.0% (±0.1%) on the known fixture, and passes.

**Feature 0.3.2 — Age-weighted risk ranking**

- **Task 0.3.2.1 — Port the risk-weighting formula**
  - Subtask: Implement the weighted-score formula from the earlier analysis
  - Subtask: Write a unit test using the VISHNU-SALEM pattern (small balance, 100% over 90 days) as the fixture
  - **Acceptance criteria:** The test asserts the VISHNU-SALEM-type fixture ranks above a larger, mostly-current fixture account.

**Feature 0.3.3 — Anomaly rules**

- **Task 0.3.3.1 — Build the rule engine and the first rule**
  - Subtask: Implement a simple rule config structure
  - Subtask: Implement the CASH SALES-type aged-balance rule
  - Subtask: Unit test against both a flagged fixture and a normal (non-flagged) fixture
  - **Acceptance criteria:** The known CASH SALES fixture is correctly flagged; a normal ledger fixture is not falsely flagged.

**Feature 0.3.4 — Snapshot & change detection**

- **Task 0.3.4.1 — Build snapshot save and diff logic**
  - Subtask: Save a full snapshot on each sync — existing manual-import snapshot storage is implemented; complete multi-part adapter snapshot validation is still open.
  - Subtask: Implement diff logic between two snapshots — deterministic ledger diff is implemented in `backend/app/core/snapshots.py`.
  - **Acceptance criteria:** Given two fixture snapshots with exactly one known change (e.g., one balance moved buckets), the diff output identifies exactly that change and nothing else. Synthetic unit coverage passes; real Tally change-detection evidence and hosted sync integration remain outstanding.

#### Story 0.4 — As the builder, I have a basic UI to see all of this

**Feature 0.4.1 — Dashboard pages**

- **Task 0.4.1.1 — Build API endpoints and Next.js pages (concentration, priority list, ageing, anomalies)**
  - Subtask: Build the four backend endpoints
  - Subtask: Build the four page components
  - Subtask: Wire fetch calls and error states
  - **Acceptance criteria:** All four views render correctly against SAI's live-synced data with no console errors.

*(Epic 0's overall exit gate is the Phase 0 validation gate already defined in Section 8 — both adapters reconciling with zero errors, all unit tests passing.)*

---

### 15.3 Epic 1 — Self-Validation at SAI

**Epic goal:** Prove the Tally channel changes a real decision at SAI, and come out of this phase with a demo and survey data. *(Maps to Phase 1, Section 8.)*

#### Story 1.1 — As Vijay, I can run this live at SAI without supervision

**Feature 1.1.1 — Always-on local deployment**

- **Task 1.1.1.1 — Deploy to a dedicated always-on machine**
  - Subtask: Set up the backend + frontend on a dedicated local machine (not a daily-use laptop, per the earlier shutdown-risk discussion)
  - Subtask: Configure auto-start on boot
  - Subtask: Simulate a machine reboot and confirm recovery with no manual restart
  - **Acceptance criteria:** The app is reachable on SAI's local network after a simulated reboot, with no manual intervention.

#### Story 1.2 — As Vijay, I can show a finding and log what actually happened

**Feature 1.2.1 — Decision log**

- **Task 1.2.1.1 — Build and maintain a simple decision log**
  - Subtask: A simple structured log (file or table): date, finding shown, decision made, outcome
  - Subtask: Record every finding shown to whoever holds authority at SAI, starting immediately
  - **Acceptance criteria:** At least one entry exists with a real, specific decision recorded — not "TBD," not "pending."

#### Story 1.3 — As Vijay, I know the real Tally/SAP split in my network *(parallel, non-blocking)*

**Feature 1.3.1 — Network survey**

- **Task 1.3.1.1 — Distribute the questionnaire to the contact network**
  - Subtask: Reach at least 15–20 contacts with the questionnaire
  - Subtask: Log every response (system used, pain points, pricing reaction)
  - **Acceptance criteria:** 10–15 logged responses, each with a system-used answer captured.

#### Story 1.4 — As Vijay, I have something concrete to show *(parallel, non-blocking)*

**Feature 1.4.1 — Demo build on SAI's own data**

- **Task 1.4.1.1 — Build a standalone demo of the core dashboard**
  - Subtask: Use SAI's already-collected data (no live connection required at demo time — a frozen/cached snapshot is fine)
  - Subtask: Trim to the two strongest findings only: concentration % and the risk-weighted priority list
  - Subtask: Rehearse walking a contact through it in under two minutes
  - **Acceptance criteria:** The demo runs standalone (no dependency on a live Tally connection at the moment of showing) and surfaces both headline findings clearly within two minutes.

*(Epic 1's overall exit gate is the Phase 1 validation gate already defined in Section 8 — a documented real decision at SAI, regular self-use, and 10–15 survey responses collected.)*

---

### 15.4 Epic 2 — Alerts & AI Layer

**Epic goal:** Add the notification layer and the two proven-useful AI tiers. *(Maps to Phase 2, Section 8.)*

- **Story 2.1 — As Vijay, I get notified instead of having to remember to check**
  - Feature: In-app/browser alert feed and threshold triggers; no third-party channel in the kickstart release
  - **Acceptance criteria:** Alerts fire correctly against known test thresholds for a full 2-week trial with zero false positives/negatives.
- **Story 2.2 — As Vijay, I get a plain-language summary instead of raw numbers**
  - Feature: Tier 1 AI summary layer
  - **Acceptance criteria:** Summary output checked against raw numbers for accuracy on at least 10 sample cases.
- **Story 2.3 — As Vijay, I can ask a question and get an answer from my own data**
  - Feature: Tier 2 in-dashboard chat layer
  - **Acceptance criteria:** Chat answers correctly for at least 10 sample questions against known data.
- **Story 2.4 — As Vijay, I can see payables and inactive customers, not just debtors**
  - Feature: Sales/Purchase voucher pulls (both adapters), win-back list, payables ageing
  - **Acceptance criteria:** Both new reports produce sensible, manually-spot-checked output on SAI's own data.

*(To be broken into tasks/subtasks when Epic 1 is complete.)*

---

### 15.5 Epic 3 — SAP Real-World Validation

**Epic goal:** Prove the SAP adapter on a real SAP B1 instance, not just the trial tenant. *(Maps to Phase 3, Section 8.)*

- **Story 3.1 — As Vijay, I've found a real SAP-using contact** — Feature: sourced from the Epic 1 network survey. **Acceptance criteria:** at least one confirmed SAP B1 user identified and willing to share/connect data.
- **Story 3.2 — As that contact, I can see the adapter works on my real books** — Feature: SAP adapter run against their live/exported data, reconciled by hand. **Acceptance criteria:** zero data-integrity errors against their real data; the contact confirms at least one finding is accurate.

*(To be broken into tasks/subtasks once a real SAP contact is identified.)*

---

### 15.6 Epic 4 — Pilot Expansion

**Epic goal:** Convert validated proof into the first 10 paying customers. *(Maps to Phase 4, Section 8.)*

- **Story 4.1 — As a prospect, I can see a specific finding from my own data before being asked for money** — Feature: white-glove onboarding using the Epic 1 demo pattern.
- **Story 4.2 — As the builder, each customer's data stays isolated from every other's** — Feature: Tenant model, data isolation. **Acceptance criteria:** isolation check confirms zero cross-tenant data access.
- **Story 4.3 — As a Tally-based customer, my Tally data reaches the product reliably and I am alerted when I'm away** — Feature: Tally pairing under the chosen delivery model (Section 5.1, Section 13). **Acceptance criteria:** read-only access to Tally, survives a Tally restart and an internet outage (alerts queue and send afterward), documented at onboarding.
- **Story 4.4 — As Vijay, I know what to actually charge** — Feature: price discovery through direct conversation (Section 10/11), not a fixed table.

*(To be broken into tasks/subtasks once Epic 3 closes and pilot onboarding actually starts.)*

---

### 15.7 Epic 5 — Production Hardening

**Epic goal:** Make the 10-customer version sustainable. *(Maps to Phase 5, Section 8.)*

- **Story 5.1 — As the builder, I know when a customer's sync has gone silently stale** — Feature: per-tenant sync-health monitoring.
- **Story 5.2 — As a customer, I know who to contact when something breaks** — Feature: documented support process.
- **Story 5.3 — As the builder, I can decide if a third ERP or Tier 3 AI is actually worth building** — Feature: review real usage/revenue data from the 10 customers before committing to either.

*(To be broken into tasks/subtasks once Epic 4 closes.)*

---

## 16. Production: Connecting Tally and SAP to the Backend

**Labels used in Sections 16 to 19:** **Decided** (settled), **Option** (valid choice, not chosen), **Verify** (could not be confirmed; check before building on it), **Researched (Oct 2026)** (checked against current web sources).

### 16.1 Delivery model (hosted selected)

|  | A. On-site | B. Hosted |
| --- | --- | --- |
| Where the backend runs | On a PC in the customer's office | On your server |
| Tally reachability | Direct, same office network | Not reachable from outside; a connector on the Tally PC makes outbound authenticated HTTPS connections |
| SAP reachability | Direct if the Service Layer is reachable from the office PC | Must be validated per customer; do not assume the Tally connector can access SAP |
| Data store | SQLite per install | PostgreSQL, many tenants |
| Multi-tenant clash risk | None between customers | Real, see Section 17 |
| Updates | Per install | Once |
| Alerts | In-app/browser feed first; native push and external channels deferred | In-app/browser feed first; WhatsApp deferred |
| Billing enforcement | Signed license token, small license server | Entitlements in your database |

**Decision:** The target paying-customer product is hosted LedgerSense with a secure office-side connector for Tally. SAI continues to run on-site during Phases 0 to 3 for validation. The on-site model remains a possible fallback, not the current product target. Hosted Tally connectivity, multi-tenant safety, and connector operations are not implemented yet; do not represent manual imports or the current ledger-only adapter as hosted sync.

### 16.2 Tally in production

**Decided:** HTTP/XML, no ODBC; the adapter feeds the shared schema.

- **Cadence (Option to tune):** key metrics every 30 to 60 seconds, heavier reports every few minutes. Request and response only, so near-real-time.
- **Incremental sync (Verify):** if Tally exposes an alteration marker, request only changed records after a full baseline. If it does not, fall back to date-windowed pulls with a periodic full refresh.
- **Snapshot manifest:** a snapshot is made of several report parts. It is marked complete only when every part has arrived and the part count and checksums match. Half a snapshot must never reach the metrics engine.
- **States shown to the user:** fresh, synced, stale, with the last successful pull time.
- **Company guard:** every payload carries the Tally company identifier. A tenant is registered to one company. A mismatch is rejected and raises an alert, never silently stored.
- **Hosted target:** a Windows-side connector on the customer's office network reads Tally locally and makes authenticated outbound HTTPS calls. Tally's HTTP/XML port must not be exposed publicly. The connector needs a durable local queue, retries, idempotent uploads, tenant-bound enrollment and credential revocation, health reporting, safe versioning/updates, and remote diagnostics. This work is a prerequisite for hosted Tally sync and must be proven with a single-customer pilot before multi-tenant rollout.

### 16.3 SAP Business One in production

**Decided:** Service Layer (OData over HTTPS), the adapter feeds the same schema, internet required.

- **Reachability (Verify per customer):** a cloud-hosted B1 is normally reachable. An on-premise B1 usually is not exposed to the internet, so Model B would need the customer's IT to expose it securely, or an agent.
- **Session handling:** log in, reuse the session, re-login on expiry.
- **Check before building:** whether Service Layer sessions consume SAP user licenses on the customer's side. If they do, polling frequency and concurrent sessions become a cost to the customer. (Verify)
- **Paging:** large results come back in pages. The adapter must follow the next-page link until done, and the snapshot is complete only after the last page. (Verify the exact mechanism on a trial tenant.)
- **Cadence:** SAP is pulled, not pushed. Use a per-tenant schedule with a per-tenant rate limit so one slow customer cannot starve others.

### 16.4 Hosted feasibility and cost notes

- The connector is technically feasible, but requires Windows service/installer work, secure device enrollment, tenant isolation, queue/retry behavior, safe updates, monitoring, and support. Reusing the existing Tally adapter reduces source-protocol work; it does not provide an agent or hosted sync.
- Supabase Free is for development/prototyping, not an uptime commitment; free projects can pause after inactivity. Supabase currently lists Pro from **US$25/month**, including compute credits for one Micro instance. This is a database/platform floor, not the complete hosted-product cost.
- API/frontend hosting, domain, monitoring, backups beyond included retention, notifications, taxes, and customer support are additional or usage-dependent. Price the total after choosing hosting topology, sync cadence, retention, and pilot scale.
- Pricing reference: [Supabase pricing](https://supabase.com/pricing). Recheck live pricing and quotas before budget approval.

### 16.5 One ingestion contract for both channels

Both adapters produce the same normalized payload:

| Field | Purpose |
| --- | --- |
| `tenant_id` | Whose data it is (the server derives this from credentials and never trusts the payload) |
| `source` | `tally` or `sap` |
| `source_company_id` | Company guard |
| `snapshot_seq` | Monotonic number per tenant and source, for ordering and idempotency |
| `taken_at` | When the adapter read the source |
| `schema_version` | Lets old and new adapters coexist |
| `parts[]` with `part_name`, `checksum`, `data` | Manifest for completeness |

The backend validates, stores the raw payload, then hands it to the shared-schema mapper. The metrics engine only ever sees the shared schema.

---

## 17. Queue Analysis and Preventing Data Clashes

### 17.1 Short answer

- **Do you need a message broker (Redis, RabbitMQ, Kafka) at 10 to 200 tenants? No.**
- **Do you need queues at all? Yes, in two specific places:** the local buffer on the customer's side, and a durable job queue for slow work on the server. The server queue can live in PostgreSQL.

### 17.2 Where a queue is and is not needed

| Place | Queue? | Reasoning |
| --- | --- | --- |
| Customer side: agent (Model B) or the app (Model A), buffering while internet or Tally is down | **Yes** | Sync data must survive an outage and send afterward |
| Server ingestion of snapshots | **No broker** | Rough load: 200 tenants pushing 8 report parts every 30 seconds is about 53 small writes per second, within one PostgreSQL's comfortable range. This is an estimate, so load-test it |
| Metrics recompute after a snapshot lands | **Yes, as a job** | Keeps ingestion fast and lets you retry |
| In-app alert feed | **No external-delivery job for kickstart** | Derive/store alert state with deduplication; no third-party message delivery |
| Future WhatsApp delivery | **Yes, as a job if implemented** | External calls fail and are slow; need retries, deduplication, opt-in and delivery status |
| AI summary and chat calls | **Yes, as a job** (chat can be synchronous with a timeout) | External API latency and cost control |
| SAP pulls | **Yes, scheduled jobs** | Per-tenant schedule and rate limit |
| Payment webhooks | **Store, acknowledge, then process as a job** | Gateways expect a fast reply and will resend |

**Recommended implementation:** a `jobs` table in PostgreSQL. Workers claim rows with `SELECT ... FOR UPDATE SKIP LOCKED`, so two workers never take the same job. Each job has a status, attempt count, next-run time and an idempotency key.

**Triggers to revisit a real broker (estimates):** a sustained job rate well above what one database handles comfortably, many hundreds of tenants, or a need for fan-out to many consumers. Until measured, a broker is extra infrastructure to run and secure for no benefit.

**Model A (on-site):** no server-side multi-tenancy exists. You still need a local job queue for alerts and exactly one scheduler running at a time.

### 17.3 Rules that prevent data clashes (Model B)

1. **`tenant_id` on every table**, with PostgreSQL **row-level security**. The application connects with a role that cannot bypass it. The tenant comes from the authenticated credential, never from request data.
2. **Snapshots are append-only and immutable.** Never update a snapshot in place.
3. **Idempotency:** unique constraint on `(tenant_id, source, snapshot_seq)`. A replayed push is accepted and ignored.
4. **Per-tenant ordering:** process one snapshot per tenant at a time (advisory lock per tenant). Out-of-order arrivals are stored, and "latest" is decided by sequence number, not arrival time.
5. **Derived data is recomputed from snapshots**, written with an upsert keyed on `(tenant_id, snapshot_id, metric)`. No read-modify-write counters.
6. **Grouping edits** use a version column and optimistic concurrency, so two people editing the same group cannot silently overwrite each other.
7. **Alert deduplication:** unique key on `(tenant_id, rule, entity, window)`. Sending moves through guarded states (pending, sending, sent, failed) so a retry cannot double-send.
8. **Caches, files, exports and log lines** are keyed or prefixed by tenant.
9. **Webhook events** are stored under the gateway's event ID with a unique constraint.

### 17.4 Failure cases to test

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

## 18. Payment Gateway and Subscriptions

### 18.1 What the research says (Researched, Oct 2026)

- **UPI AutoPay** is the lowest-cost recurring rail in India for low and mid ticket amounts. RBI allows recurring debits **without additional authentication up to ₹15,000 per transaction**. The planned prices (₹499 to ₹2,999 a month) are far below that limit.
- **Razorpay:** no setup fee and no annual maintenance fee. It charges a platform fee on successful transactions, and 18% GST applies to that fee. Its Subscriptions product supports plans, UPI AutoPay and cards, retries for failed payments, RBI pre-debit notifications and webhooks. The exact percentage figures in the sources found were inconsistent or cut off, so **check the live pricing page** before relying on a number.
- **Cashfree and PayU** were not researched. Compare at least one alternative before committing.
- **International cards** carry a higher fee than domestic payments. Not relevant unless selling abroad.

### 18.2 Design: a gateway-agnostic billing module

Keep gateway specifics behind one interface, so switching later does not touch product code.

| Entity | Notes |
| --- | --- |
| Plan | Starter, Business, Both Channels (Section 10) |
| Subscription | Tenant, plan, status, current period, gateway reference |
| Invoice | Number, GST breakdown, status, PDF |
| PaymentEvent | Raw webhook payload, gateway event ID, processed flag |

**Flow:** choose a plan, create the gateway subscription, the customer authorizes the mandate, the gateway sends a webhook, your database turns the entitlement on. Your database, updated only from **verified** webhooks, is the source of truth for what a tenant may use.

### 18.3 Entitlements

- Enforce the Section 10 tier table **server-side**, never only in the frontend: channels connected, history depth, seats, win-back, ratio alerts, cross-module correlation, chat. Add an external-channel entitlement only if WhatsApp is later approved.
- Each gated feature checks a tenant entitlement record.

### 18.4 Policies still to decide

| Decision | Options | Note |
| --- | --- | --- |
| Free trial | Mandate at trial start, or no card | The questionnaire already offers a free month |
| Failed payment | Gateway retries, then a grace period, then restrict | Suggestion: about 7 days grace, then read-only with alerts paused. Not researched |
| Upgrade and downgrade | Prorate or change at next cycle | Changing at next cycle is simpler to build |
| Cancellation | End of paid period | Keep data for a defined retention window |
| Refunds | Policy text needed | Required for gateway onboarding |

### 18.5 Webhook rules

Verify the signature, store the raw event under its unique event ID, return success quickly, process as a job, and treat subscription status as a state machine that tolerates events arriving late or out of order.

### 18.6 Compliance notes (confirm with a chartered accountant)

- A SaaS subscription is generally subject to **18% GST**, so invoices need a GST breakdown. Whether and when registration is required depends on turnover thresholds, which have not been verified. Ask a CA.
- Never store card details. The gateway hosts payment pages and tokens.
- **Tally's terms for commercial use are still unverified.** Resolve this before charging anyone.

### 18.7 Model A (on-site) billing

There is no server holding entitlements, so a small license service is needed: a **signed license token** with an expiry, refreshed whenever the install is online, with an offline grace period. This is the one server that cannot be avoided if subscriptions are sold to on-site installs.

---

## 19. Task Breakdown: Connectivity, Hosted Foundations, Billing

These epics extend Section 15. Epic C belongs to the Epic 0 and Epic 1 period. Epic H is required for the selected hosted target and belongs to the Epic 4 and Epic 5 period. Epic B belongs to Phase 4.

### Epic C — Live Tally connectivity

**Status (13 Oct 2026):** T1–T7 implementation and synthetic tests are complete; this does not mean Epic C or Phase 0 has passed. The production-like debtor-ageing report, same-period reconciliation, and change-detection evidence are still missing.

| Task | Acceptance criteria | Status |
| --- | --- | --- |
| C1. Write the capture script and request list | Runs against SAI's Tally and saves one file per request | **Partial:** generic private capture tooling exists and the verified debtor-ledger request was captured; the request catalogue is incomplete. |
| C2. Office visit: capture, check the open items, schedule daily captures | Every file contains real data; answers to the open items are written down | **Partial:** Mac-to-PC LAN access and ledger capture verified. No daily schedule; remaining report and operational checks are open. |
| C3. Build the mock Tally server | Replays the right file per request on port 9000 | **Implemented:** SHA-256 registry-backed synthetic replay and unknown-request error covered by tests. |
| C4. Run the adapter against the mock | All parser tests pass; debtor totals match DEBTORS.xlsx to the rupee | **Partial:** synthetic parser/mock tests pass. The available workbook is older (file date 8 Oct) and matching report period is unverified; its totals do not reconcile with the 12 Oct ledger captures. Bill-wise ageing XML is not captured. |
| C5. One live run at the office | Adapter output equals the mock-based output for the same report | **Partial:** live ledger request and parser run succeeded; no bill-wise ageing adapter result exists to compare. |
| C6. Change-detection fixtures | Diff of the two real snapshots reports exactly the known changes | **Not done:** two ledger captures exist, but no known changed source values have been established and no diff acceptance test has been run. |

### Epic H — Hosted-model foundations (required for the selected hosted target)

| Task | Acceptance criteria |
| --- | --- |
| H1. Ingestion API with the Section 16.5 contract | Rejects wrong company, duplicate sequence, incomplete manifest |
| H2. Row-level security on every tenant table | Leak test returns zero rows across tenants |
| H3. PostgreSQL `jobs` table and workers | Concurrency test shows no job processed twice |
| H4. Alert deduplication | Retry test sends exactly one message |
| H5. Connector agent | Survives internet outage and Tally restart, catches up, status shown honestly |
| H6. Load test | 200 simulated tenants at 8 parts per 30 seconds with no errors; result recorded |

### Epic B — Billing

| Task | Acceptance criteria |
| --- | --- |
| B1. Gateway comparison and choice | At least two gateways compared on fees, UPI AutoPay support, webhooks; choice recorded |
| B2. Billing module with plans, subscriptions, invoices | Test-mode subscription goes from signup to active entitlement |
| B3. Webhook handler | Duplicate and out-of-order events leave the correct final state |
| B4. Server-side entitlement checks for every gated feature | A Starter tenant cannot reach a Business feature by calling the API directly |
| B5. Failed-payment flow | Simulated failure follows the chosen grace and restriction policy |
| B6. GST invoice generation | Reviewed and approved by a CA |
| B7. License token (Model A only) | An expired token restricts the install after the offline grace period |

## 20. Implementation Notes — Financial Reports and Replace Workflow

This section records delivery details and constraints added while implementing the financial-report work. It does not mark unrelated PRD features (live Tally/SAP connectors, external notification delivery, or multi-tenant hosting) as complete.

### Repository structure convention

- Continue extending the PRD's separation of route/page entry points from reusable UI components, backend API, channel-agnostic core, adapters, and storage; do not add feature logic to an existing top-level catch-all module when a matching PRD area exists.
- The frontend uses the Next.js App Router, so route entry points stay under `frontend/src/app/<route>/page.tsx` rather than the PRD's framework-neutral `pages/` directory. Keep feature UI and reusable components under `frontend/src/components/<feature>/`; route files should remain thin and delegate to those components. Shared shadcn/ui primitives will live under `frontend/src/components/ui/` as they are introduced. For example, `/payables`, `/balance-sheet`, and `/profit-loss` have separate route entries rendered by `frontend/src/components/financial/FinancialDashboard.tsx` with an explicit report type.
- Backend HTTP routes and app configuration are in `backend/app/api/routes.py`, with `backend/app/main.py` retaining the documented ASGI entry point. Channel-agnostic engine code is in `backend/app/core/engine.py`, exposed through the `core` package facade; persistence is in `backend/app/storage/db.py`, exposed through the `storage` package facade. This increment establishes the PRD's API/core/storage boundaries while preserving existing import paths. Add adapter-specific code under `app/adapters/{tally,sap}` when those connectors are implemented.
- Do not move or rename unrelated code solely for cosmetic conformity; preserve imports and test coverage during each structural change.

### Delivered

- Creditor imports use the Tally Group Outstandings export and mirror debtor balance, supplier concentration, ageing, and age-weighted priority analysis. Debtors use debit minus credit; creditors use credit minus debit. Both layouts reconcile the report's age buckets to its pending-bills balance before saving.
- Added separate Payables, Balance Sheet, and Profit & Loss pages for their respective snapshots. Tally statement detail is displayed for review, while ratio outputs remain derived deterministically from source lines.
- Balance Sheet detail preserves Tally's side-by-side Liabilities and Assets presentation; Profit & Loss preserves the Expenses and Income sides. Do not flatten the two-sided reports into one section/particular/amount list.
- Balance Sheet current ratio is current assets divided by current liabilities, and working capital is their difference; both are unavailable if the required Tally subtotals are absent or current liabilities are zero.
- P&L gross margin and net margin are gross/net profit divided by the Sales Accounts total. Nett Loss is treated as a negative result. A ratio is omitted when its source value is unavailable or sales is zero.
- Financial history is compared only across distinct, non-empty report periods. The first import is a baseline; multiple imports of a corrected file for the same period do not produce a misleading trend.
- Configurable in-app minimum thresholds support gross margin, net margin, and current ratio. A compound in-app alert compares the configured gross-margin minimum with the configured debtor-concentration trigger. No Telegram, email, or push-delivery service was added in this implementation.
- Debtor, creditor, Balance Sheet, and P&L latest-import cancellation is scoped by report type, restores the preceding snapshot, and permits re-importing the cancelled statement file.

### Import interpretation and limitations

- The supplied Tally Group Outstandings reports use `<29 days`, `29 to 60 days`, `60 to 90 days`, `>90 days`, and `On Account`, rather than the app's standard receivables buckets. For the shared prioritisation engine, `<29 days` and `On Account` map to Current, `29 to 60 days` maps to 31–60, `60 to 90 days` maps to 61–90, and `>90 days` maps to Over 90. There is no exact source 1–30 bucket, so it is zero. This is an explicit approximation near bucket boundaries, not a claim that Tally supplied matching day cut-offs.
- Current ratio and working-capital measures rely on Tally's `Current Assets` and `Current Liabilities` subtotals; the parser does not attempt to infer liquidity classifications from arbitrary ledger names.
- P&L measures rely on Tally's `Sales Accounts`, `Gross Profit c/o` / `Gross Profit b/f`, and `Net Profit` / `Nett Loss` lines. Unsupported or absent totals remain unavailable rather than being inferred.
- Threshold warnings are in-app only. Threshold defaults are unset; users choose business-specific values before alerts can fire.
- Added typed, SHA-256-deduplicated financial snapshot storage and persistent ratio thresholds in Supabase PostgreSQL. The existing manual import flow remains the source of data; files in `templates/` are format fixtures and are not silently re-imported on application startup.

## 21. Implementation Notes — Navigation, State, and Business Insights

### Business-workflow navigation

- A shared, responsive sidebar links to the implemented destinations only: Home (`/`), Receivables (`/receivables`), Insights & suggestions, Payables, Inventory, Balance Sheet, and Profit & Loss. Home is the general business landing page; Receivables is solely responsible for debtor ageing, concentration, and collection priority. Do not advertise planned features as working menu destinations.
- Financial menu responsibilities are split into distinct destinations: `/payables` is creditor ageing/payment priority only, `/balance-sheet` is Balance Sheet liquidity and working-capital analysis only, and `/profit-loss` is P&L margin/trend analysis only. These entries are visually grouped under Operations and Financial Statements, without combining their report tabs into one screen.
- `/financial` is retained only as a compatibility redirect for old links: creditor links go to `/payables`, P&L links to `/profit-loss`, and other requests to `/balance-sheet`. New navigation and source links must use the feature-specific URLs.
- Next.js App Router entry files stay thin under `frontend/src/app/`; feature screens and navigation live under `frontend/src/components/<feature>/`, with shared shadcn/ui primitives under `frontend/src/components/ui/` as they are added.
- Keep the current route/report visibly selected, keyboard-accessible, and navigable on both desktop and mobile. `.next/` is generated, ignored build/cache output; never hand-edit it.

### Persistent feature views

- Preserve user-selected feature sub-tabs and applicable searches, filters, sorts, and pagination when navigating away, returning, or reloading.
- URL query parameters are the shareable source of state when present; local storage retains each feature's state when a route is revisited without explicit query values.
- Do not persist transient state such as uploads in progress, confirmation dialogs, and temporary notifications. Initialize browser-only state after hydration to avoid server/client markup mismatches.
- Keep report-loading distinct from an empty-report result. Do not show the upload/empty state until the API has successfully confirmed that no saved snapshot exists; show a loading or retry state otherwise.
- For generic Excel ageing imports, identify the header row by recognized ledger and amount columns followed by numeric ledger data. Ignore report preambles and repeated header rows; reject workbooks where no valid table is found.
- Home now summarizes imported report coverage and the highest-priority deterministic actions using the existing Insights API; it remains a manual-snapshot overview, not a live freshness monitor or consolidated financial KPI calculation.
- The greeting uses the `Asia/Kolkata` time zone, regardless of the browser's local time zone, and is updated while the page remains open.

### Insights and suggestions

- `/insights` evaluates explainable, deterministic rules over the latest imported debtor, creditor, inventory, Balance Sheet, and P&L reports. It presents the observed evidence, a suggested review/action, source links, and a priority.
- Initial rules flag overdue receivables/payables, customer groups at or above 50% of receivables, inventory valued over 90 days, negative inventory quantity, configured deadstock inactivity, declining gross margin across distinct periods, and configured financial-ratio thresholds.
- Displayed amounts are source balances, quantities, or book values—not promised recoveries, savings, or revenue. The interface must not convert them into financial outcomes without supported inputs and a documented calculation. No AI-generated recommendations are included in this increment.
- The source panel distinguishes imported from missing modules and identifies report period/name when available. These are manual imports; do not describe them as live or fresh. Automatic freshness monitoring remains dependent on the future ERP connector/sync state.
- An empty insights list means only that no implemented rule triggered for the available snapshots; absent reports are never treated as zero risk or as an all-clear.

## 22. Implementation Notes — Tally Adapter and Office Verification (13 Oct 2026)

This checkpoint updates the live Tally adapter status in Epic 0. It records verified connectivity evidence without treating it as completion of the report-specific adapter.

### Verified

- Tally on the shop PC answered an XML-over-HTTP request on port 9000. A full-ledger request returned HTTP 200 in approximately 1.9 seconds; the response was approximately 16 MB, UTF-8, contained 721 ledgers, and reported zero errors.
- A separate wide ledger-list response identified the active company as `SAI AUTO SPARES (2026-27)` and showed `ALTERID`/`GUID` fields. Repeated-capture stability and safe use for incremental sync have not yet been demonstrated. The narrow debtor-ledger response captured for the current parser did not include `SVCURRENTCOMPANY`.
- Office LAN access from the Mac to the PC at `192.168.1.15:9000` is now verified. A narrowly scoped Windows inbound allow rule permits the Mac's current IP; a conflicting explicit block rule was disabled. Windows Firewall remains enabled. Reserve the Mac IP if this access must persist; do not port-forward Tally's port.
- The captured response requires deliberate UTF-8 handling, trimming whitespace around padded numeric values, and handling the rupee symbol rendered as `?`.
- Only the ledger master is proven among the eight report families in the capture plan. The verified debtor-ledger request returns balances, not the bill-wise dates/ageing required for debtor risk analysis.

### Adapter status and next acceptance gate

T1–T7 are implemented with tests: read-only serialized HTTP/XML transport with configurable timeouts/retries, the exact verified debtor-ledger request, BOM/UTF-16-aware response decoding and control sanitization, Decimal ledger parsing, a company guard, a SHA-256 fixture-backed mock server, and a timestamped private capture CLI. At this checkpoint, the full backend test suite reports **52 passed, 1 skipped**; the skipped test requires a private sample capture that is intentionally not committed. Synthetic mock replay and backend regression tests pass.

Two office captures of the ledger request were made, but the result did not reconcile to the available `DEBTORS.xlsx`. The workbook file is dated 8 Oct, while the XML captures were made on 12 Oct; the Tally report period was not verified. Therefore this is an unresolved non-matching comparison, not a completed reconciliation or evidence of a parser defect. Keep raw customer data and exact customer-level comparisons private.

The captured response to this request did not include `SVCURRENTCOMPANY`. The company guard passes synthetic matching/mismatch tests, but live company guarding is not demonstrated for this response. Do not silently bypass that requirement.

The next blocking task is to obtain the verified bill-wise debtor outstanding/ageing XML response for the correct company and report period, inspect its actual structure, and reconcile the grand total and each ageing bucket against a matching export. Do not guess request names or XML tags. After that, adapt the observed sample, add protected mock fixtures, test a live/mocked equivalent, and capture a second known-different snapshot to validate change detection. The implemented ledger-only transport/parser does not complete Feature 0.1.1, Phase 0, or live dashboard sync.