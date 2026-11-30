# Data handling

This document describes the current LedgerSense pilot handling of business data. Items marked **TODO** require an owner decision; they are not established policy.

## Retention

- Imported report contents are parsed and persisted as report snapshots and operational records in the PostgreSQL database configured by the server-side `SUPABASE_URL` or `DATABASE_URL`.
- The original uploaded file contents are processed in memory and are not intentionally written to application storage. File names, SHA-256 digests, import counts, and import timestamps are retained with records.
- Tally XML captures are private diagnostic artifacts. Keep them out of source control and use only the private, ignored capture folders.
- **TODO (owner):** Set and approve a retention period for snapshots, audit records, diagnostic captures, and database backups.

## Deletion on request

- An authorized operator can remove the latest imported report through the application; this is not equivalent to deleting all historical records or database backups.
- **TODO (owner):** Define who may approve a deletion request, how to identify all records for a subject/company, the response deadline, and how backup copies are handled.
- **TODO (owner):** Define an auditable full-tenant deletion procedure and test it before accepting a deletion request.

## Storage location

- Business records are stored in the PostgreSQL database selected by server-only environment configuration. Confirm the hosting project, region, backup configuration, and data-processing terms with the owner before production use.
- Browser requests reach the backend through the Next.js server proxy. The pilot access secret is held in server environment variables and an HttpOnly, SameSite session cookie; it is not a `NEXT_PUBLIC_*` setting.
- **TODO (owner):** Record the approved database region, backup location, and any approved local/diagnostic storage paths.

## Access roles

- The pilot uses a shared secret and a configured tenant ID. It does not yet provide individual user accounts or fine-grained role-based access.
- The backend API is restricted to authenticated requests. Queries include the active tenant explicitly and database row-level security policies add defense in depth.
- **TODO (owner):** Name the people authorized to administer the secret, operate imports, review reports, and approve deletion requests. Replace the shared pilot credential with individually attributable accounts before broader deployment.
- **TODO (owner):** Verify the configured PostgreSQL role is not a superuser or `BYPASSRLS` role, then validate the migration against a dedicated synthetic-data test database. Do not use the customer database for this check.

## Breach handling

- Do not include report rows, balances, ledger names, file contents, credentials, or raw Tally responses in application logs or incident tickets.
- **TODO (owner):** Define the incident owner, internal escalation contacts, evidence preservation steps, customer/partner notification thresholds and deadlines, and applicable legal/regulatory reporting obligations.
- **TODO (owner):** Rotate the pilot secret and database credentials after suspected exposure; document and verify the rotation procedure.
