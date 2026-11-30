# Snapshot reconciliation

The reconciliation harness compares a printed Tally Group Outstandings report with a
checksummed JSON snapshot package. It is not evidence that a report and snapshot match
unless the printed values, company, and date are supplied from the same named company
and reporting date.

Keep the report YAML, snapshot manifest, and snapshot parts under
`backend/reconciliation-private/`, which is git-ignored.
Do not include ledger names, balances, or capture contents in tests or documentation.
The harness emits aggregate comparison values to the local terminal; do not paste its
output into tickets or public logs.

The manifest is JSON with `company`, ISO `as_of`, and a non-empty `parts` array. Every
part declares a safe relative `file` path and its lowercase or uppercase SHA-256 hex
digest. Part files contain arrays of serialized ledger records. All declared parts must
exist and pass checksum validation before reconciliation proceeds.

The private printed-report YAML uses this shape:

```yaml
company: "<registered company>"
as_of: "YYYY-MM-DD"
report_total: "<printed total>"
buckets:
  pending_bills: "<printed amount>"
  under_29: "<printed amount>"
  days_29_60: "<printed amount>"
  days_60_90: "<printed amount>"
  over_90: "<printed amount>"
  on_account: "<printed amount>"
```

Run from `backend/`:

```sh
python -m tools.reconcile_tally_snapshot --manifest reconciliation-private/manifest.json --report reconciliation-private/report.yaml
```

Amounts are compared as decimal values without rounding. The reported difference is
`snapshot - printed report`. The app mapping is approximate: `under_29 + on_account`
maps to Current; the app's `1_30` bucket is zero because this mapping does not provide
it; Tally 29–60 maps to app 31–60; Tally 60–90 maps to app 61–90; and over 90 maps to
over 90. This is not bill-wise due-date ageing.

Use quoted decimal strings for report amounts and decimal-string totals/buckets in every
snapshot part. Floating-point amounts are rejected so a reconciliation does not imply
precision that its inputs did not preserve.

No report-data export endpoint currently exists. If one is added, it must disclose this
same bucket approximation alongside the exported ageing values.

**TODO:** The owner must provide a private printed report and a snapshot for the same
company and date before any live reconciliation result can be claimed. No matching
period report has been verified in this repository.
