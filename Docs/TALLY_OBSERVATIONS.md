# Tally observations

## Evidence from this repository

- The synthetic-data tenant/RLS integration test passed against a disposable local PostgreSQL cluster with a non-superuser, non-`BYPASSRLS` application role. This is not a check of the configured hosted or customer database role.

- The client serializes requests and the synthetic mock-server tests verify that it sends the existing debtor-ledger template as an `Export`. This establishes client behavior only; it is not evidence about Tally user or license-session behavior.
- The private capture CLI can now add `SVCURRENTCOMPANY` to the verified debtor-ledger request using an exact company name supplied during onboarding. Tests verify the generated request and XML escaping only; they do not prove that a live Tally instance honors the selector.
- The four private capture manifests present in the workspace have response hashes matching their referenced response files. The XML responses are well formed and contain `ALTERID`; these responses do not contain `SVCURRENTCOMPANY` or `GUID`.
- The request template in `backend/tally-requests/debtor_ledgers.xml` fetches the fields declared in the existing code. It was not changed during this work.
- No live Tally polling or operator-session observation was performed during this troubleshooting. Earlier project notes document an office HTTP/Export success, but that does not establish current reachability or any user/session, company-switch, or license-session behavior.
- The company-check helper's synthetic tests prove that the snapshot writer callback is not invoked for missing or different identities. There is no live Tally-to-dashboard snapshot-write path in the current app, so this is not an end-to-end live company guard.
- The debtor-ageing parser exercises only a synthetic Group Outstandings XML shape. It is not a verified bill-wise ageing parser and is not evidence that live due dates or ageing buckets have been captured.
- The operator's latest LAN diagnostics show the Mac at `192.168.1.15/24`, with a route through `en0` and a responding gateway at `192.168.1.1`. Attempts to reach `192.168.1.10` return “No route to host,” and no ARP neighbor for `.10` appears after the probes. No TCP/Tally response was received, so this is not evidence of a Tally request or application failure; the tested address is not currently reachable as a local neighbor.
- Earlier project notes record the Windows Tally PC at `192.168.1.15:9000` and the Mac at `192.168.1.6`, with the Windows inbound allow rule scoped to the Mac's then-current IP. The latest Mac address is now `.15`, so the prior address and firewall scope must be rechecked. The current `.10` target is not established by that earlier successful test. A duplicate address or stale project note is possible, but must be verified against the Windows PC's active `ipconfig` and office DHCP records.

## Live-only checks not performed

- Tally availability and timeout/truncation behavior were exercised only against local test servers. No live failure was induced.
- Currency-placeholder and whitespace parsing checks used synthetic XML, not an actual live response.
- No live polling, company switch, concurrent operator entry, or license-session behavior was observed.

## TODOs before relying on live behavior

- **TODO:** Observe and record whether a read-only HTTP export consumes, shares, or changes a Tally user/license session during repeated polling. Record Tally version, operator actions, timestamps, and expected/observed session state without including ledger data or screenshots containing business information.
- **TODO:** During onboarding, record the exact active Tally company names and select the one LedgerSense should query. Validate the company-scoped Export request with the authorized operator. The current captures predate this selector and omit `SVCURRENTCOMPANY`; until company targeting and identity behavior are verified live, snapshot writes must remain blocked.
- **TODO:** Obtain a verified debtor-ledger response containing `GUID` and document its XML placement relative to a ledger record. Current captures omit `GUID`; the comparison tool reports GUID comparison as blocked rather than inferring a structure or changing the request.
- **TODO:** Before adding any live Tally-to-dashboard snapshot path, route all writes through the company-check helper and test the complete path with a verified response. No such path is enabled now.
- **TODO:** Re-run the aggregate-only capture comparison after two captures from the same registered company include verified company identity and GUID structure. Without company identity, the tool blocks ALTERID stability conclusions rather than assuming both captures are for the same company.
- **TODO:** Ask the Tally partner/licensing contact how this polling pattern affects the applicable license and user session. This is separate from selecting the company's name during onboarding.
- **TODO:** Obtain a verified live bill-wise debtor response and approved request structure before implementing the bill-wise parser. No request template has been created for this.
- **TODO:** Follow [the safety-gate validation runbook](VALIDATION_RUNBOOK.md) with an authorized Tally operator and partner before upgrading any live Tally evidence from blocked to verified.
- **TODO:** Confirm the current Windows Tally PC IPv4 address, subnet, and gateway on the PC itself; compare them with office DHCP records and the Mac's current address. Confirm the Windows inbound TCP 9000 allow rule permits the Mac's current IP and no conflicting block rule takes precedence. Do not run a capture until the target is confirmed and the TCP connection succeeds.
