# Tally requests and evidence

Only the verified request template already present in the repository is described
here. No report fields or collection structures are inferred or proposed.

| Request | What it returns | Repository evidence | Status |
|---|---|---|---|
| `DebtorLedgers` — [debtor_ledgers.xml](../../backend/tally-requests/debtor_ledgers.xml) | A `Ledger` collection under `Sundry Debtors`, fetching `Name`, `Parent`, `ClosingBalance`, and `AlterID` in XML. The private capture tools can add the onboarding-selected `SVCURRENTCOMPANY` value without editing the verified base request. | The base template is an `Export`; adapter tests verify the base and selected-company request XML, including XML escaping. This is not a live test of Tally's company selection. Inspected prior capture XML does not contain `SVCURRENTCOMPANY` or `GUID`. | The brief records an HTTP 200 live debtor-ledger response. The repository template and inspected captures support the listed report fields, but do not establish a GUID field path, live selected-company behavior, a live company guard, same-period reconciliation, or dashboard synchronization. |

## Not implemented or verified

- No bill-wise debtor-ageing request template exists. The parser is an explicit
  `NotImplementedError` stub until a verified live sample and approved request
  structure are provided.
- Bill due dates and live ageing buckets have not been verified.
- The existing Group Outstandings parser is exercised with synthetic XML only.
- Current capture evidence is insufficient to compare GUID stability or to confirm
  live selected-company behavior. Do not infer missing report fields or extend the
  request collection.
- No matching-period printed report has been confirmed for reconciliation.
- No live Tally polling/session behavior or dashboard sync has been observed.
