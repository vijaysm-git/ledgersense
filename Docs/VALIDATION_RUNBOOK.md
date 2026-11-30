# Safety-gate validation runbook

This runbook separates checks that can be performed locally from evidence requiring
an authorized Tally operator or partner. Never use the customer database for test
data, and never place raw captures, report files, ledger names, balances, or
credentials in source control, logs, screenshots, or partner tickets.

## 1. Tenant/RLS integration test

The test uses the existing tenant migration and synthetic rows only. It refuses to
run unless both PostgreSQL URLs are explicitly provided, target the same local
database whose name starts with `ledgersense_test`, and the confirmation variable is
set. Use a fresh disposable local cluster/database; do not point either URL at a
customer, staging, or hosted database.

From `backend/`, one safe local setup is:

```sh
TEST_PG_DIR="$(mktemp -d /tmp/ledgersense-test-pg.XXXXXX)"
initdb -D "$TEST_PG_DIR/data" --username=postgres --auth=trust
pg_ctl -D "$TEST_PG_DIR/data" -o "-h 127.0.0.1 -p 55439" -l "$TEST_PG_DIR/postgres.log" start
psql -h 127.0.0.1 -p 55439 -U postgres -d postgres -v ON_ERROR_STOP=1 \
  -c "CREATE ROLE ledgersense_rls_test_app LOGIN NOSUPERUSER NOBYPASSRLS"
psql -h 127.0.0.1 -p 55439 -U postgres -d postgres -v ON_ERROR_STOP=1 \
  -c "CREATE DATABASE ledgersense_test_rls"
```

In the same shell, set only local test URLs and run the test:

```sh
export LEDGERSENSE_TEST_DATABASE_CONFIRM=synthetic-local-only
export LEDGERSENSE_TEST_DATABASE_ADMIN_URL=postgresql://postgres@127.0.0.1:55439/ledgersense_test_rls
export LEDGERSENSE_TEST_DATABASE_URL=postgresql://ledgersense_rls_test_app@127.0.0.1:55439/ledgersense_test_rls
export SUPABASE_SSLMODE=disable
PYTHONPATH="$PWD" .venv/bin/pytest -q tests/test_tenant_rls_postgres.py
```

The check verifies that the application role is neither superuser nor `BYPASSRLS`,
applies the existing migration as the bootstrap role, grants the app role ordinary
table access, and proves that a `sai` synthetic row is invisible to another tenant
and cannot be overwritten by it. The database is disposable; stop it with
`pg_ctl -D "$TEST_PG_DIR/data" stop` and remove only the exact temporary directory
created for this run after confirming its path.

The test is opt-in and is skipped during the ordinary suite when test URLs are absent.
It does not validate any hosted or customer database.

## 2. Git hook

This workspace has no Git metadata. In an actual LedgerSense Git clone, from the
repository root:

```sh
git config core.hooksPath .githooks
git config --get core.hooksPath
```

Then run the existing tests for the rejection behavior:

```sh
cd backend
PYTHONPATH="$PWD" .venv/bin/pytest -q tests/test_pre_commit_guard.py
```

The test creates temporary Git repositories and synthetic files; it must not stage
customer exports. The hook guards staged XML, Excel, and CSV files outside
`tests/fixtures`, plus likely hard-coded secrets.

## 3. Tally live evidence: authorized operator only

No live Tally polling or operator-session observation was performed during the
latest troubleshooting. Earlier project notes document an office HTTP/Export
success, but this does not establish current reachability. Before repeating a live
check, agree on a window with the Tally owner/partner, use only the existing
documented `Export` request, and confirm the operator will not enter or modify
business transactions during the observation. Do not change Tally settings, invent
request tags, or add a request template.

### Company selection and identity

1. During onboarding, have the customer list the exact active company names shown
   in Tally and choose which one LedgerSense is authorized to query. Do not infer a
   name from ledger data or a file name.
2. Obtain the current Windows Tally PC IPv4 address from `ipconfig`. Historical
   addresses may now belong to another device. Confirm that the Mac can reach this
   PC on TCP port 9000 before running any capture.
3. The capture CLI can target that company by adding `SVCURRENTCOMPANY` to the
   existing read-only debtor-ledger `Export` request:

   ```sh
   python -m tools.capture \
     --host "$TALLY_PC_IP" \
     --port 9000 \
     --requests-dir tally-requests \
     --company-name "Exact Tally company name"
   ```

   The command scopes only the verified `DebtorLedgers` request; it refuses to
   apply the option to a different or modified request. The base request file
   remains unchanged. Keep the resulting request and response private.
3. This proves which company name LedgerSense asked Tally to use, not that a live
   Tally instance honored it. Validate the first scoped request with the authorized
   operator. If the response includes one non-empty `SVCURRENTCOMPANY`, compare it
   with the selected company. A missing, ambiguous, or different identity remains
   a stop condition for snapshot writes; do not bypass the company guard.
4. Record only the selected-company match/status outside the private environment.

### Mac-to-PC network troubleshooting

The earlier successful office-LAN check recorded the Windows PC at
`192.168.1.15:9000` and the Mac at `192.168.1.6`; the Windows inbound allow rule
was restricted to the Mac's then-current IP. The latest operator diagnostics instead
show the Mac at `192.168.1.15/24` and a probe to `192.168.1.10` failing with
“No route to host,” with no ARP neighbor for `.10`. Do not assume either old address
is still correct.

1. On the Windows Tally PC, run `ipconfig` and identify its active LAN adapter's
   IPv4 address, subnet mask, and gateway. Check that address against the office
   router's DHCP lease/reservation list; resolve any duplicate address before
   continuing.
2. On the Mac, confirm its current IP/subnet and `route -n get <Windows-PC-IP>`.
   If the PC should be on the same subnet, attempt one ping and inspect `arp -an`
   for that exact PC IP. A missing or incomplete ARP entry means the Mac has not
   resolved the PC as a local network neighbor; investigate a wrong/stale address,
   offline/disconnected PC, different VLAN/subnet, or Wi-Fi client isolation first.
   The gateway responding proves only that the Mac reaches the router, not the PC.
3. If the PC's MAC address resolves but TCP 9000 still fails, then inspect the
   Windows Tally service/listener and inbound firewall rules. Update the narrowly
   scoped allow rule for the Mac's **current** IP and check for a conflicting block
   rule. Keep Windows Firewall enabled; do not expose port 9000 beyond the office
   LAN.
4. Retry `nc -vz -w 3 <Windows-PC-IP> 9000`. Only after this TCP check succeeds
   should the authorized operator run the existing private Export capture. Do not
   infer Tally availability from a successful gateway ping or an old test.

### Capture metadata and identifiers

1. Obtain partner guidance on where GUID is expected and whether the existing
   verified response already contains it. Prior capture inspection did not establish
   a GUID field path; reconcile that evidence with any newly supplied sample before
   reaching a conclusion.
2. Store two approved captures privately, from the same registered company and the
   same existing export. Do not print or copy their XML.
3. Run `python -m tools.compare_tally_captures <private-first.xml> <private-second.xml>`
   from `backend/`. Its current GUID result counts XML GUID nodes and remains
   blocked; it does not compare GUID values. Do not claim GUID stability until a
   verified GUID-to-ledger structure and a value-comparison test exist.
4. The tool can report aggregate ALTERID stability only when company identity is
   present and equal. Retain the output privately; report only pass/blocked status
   outside the private environment.

### Session/licence behavior

With the Tally owner/partner's approval, record the Tally version, observation
timestamps, number of existing sessions before and after, operator actions, and
whether repeated read-only exports changed or interrupted session availability.
Do not record user names, ledger information, balances, or screenshots. Ask the
partner to interpret licensing implications; do not infer license policy from a
mock-server test.

Do not induce a live timeout, malformed response, company switch, or concurrent
business entry for testing. Existing failure-mode tests use local mock servers.
Report those as simulated checks only.

### Bill-wise ageing request

The bill-wise parser remains an intentional `NotImplementedError` stub. Ask the
partner for the supported request definition and a verified synthetic or safely
redacted response with due dates and expected bucket meaning. Do not guess XML tags
or request structure. After evidence arrives, document the proposed parser mapping
and obtain explicit user approval before changing any Tally request template.

## 4. Matching-period reconciliation

Run only when an authorized owner supplies a printed report and snapshot for the
same registered company and date. The unconfirmed `DEBTORS.xlsx` is not matching
period evidence.

1. Keep the private report YAML, manifest, and checksummed JSON parts under
   `backend/reconciliation-private/`, which is git-ignored.
2. Verify report company/date against snapshot company/date; the harness rejects a
   mismatch and missing or corrupt parts.
3. Run the existing tool locally:

   ```sh
   cd backend
   .venv/bin/python -m tools.reconcile_tally_snapshot \
     --manifest reconciliation-private/manifest.json \
     --report reconciliation-private/report.yaml
   ```

4. Keep output local because it contains company and aggregate amounts. Do not paste
   it in a ticket or partner pack. Record only that the exact comparison passed or
   list the metric identifiers that differ without amounts or customer references.
5. Preserve the documented bucket-approximation disclosure. This is Group
   Outstandings bucket mapping, not verified bill-wise due-date ageing.

## 5. Scope boundary

There is no live Tally-to-dashboard snapshot writer, and adding dashboard sync is
outside the approved scope. The company guard's tests prove the helper blocks its
writer callback when identity is missing or different; they do not prove an
end-to-end live write. Keep that path disabled unless the scope is explicitly
re-approved after verified identity evidence exists.

Until the live scoped request has been validated, mark Tally company identity, GUID
stability, live session/licence behavior, bill-wise ageing, and matching-period
reconciliation as **blocked/unverified**. Do not change the required exact partner
status line; keep this caveat alongside it.
