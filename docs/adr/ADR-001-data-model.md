# ADR-001 — Six-table relational data model

**Status:** Accepted. The human explicitly approved this ADR in the final design request.

[ADR-005](ADR-005-administrator-account-management.md) extends this baseline with account fields and the seventh application table, account audit history.

## Context

HostelSphere needs durable, scoped records on SQLite locally and Supabase PostgreSQL in deployment. The human approved six application-domain tables under DB01–DB12. An unallocated student still belongs to a hostel and department.

## Decision

Use users, rooms, complaints, hostel_activities, fee_ledger and notices. Use integer primary keys and UTC timestamps. Use foreign keys for actual row relationships, including nullable users.room_id → rooms.id. Omitted room assignment defaults to NULL. A check allows a non-NULL room only for students. Manage hostel and department membership through canonical validated codes and service-level authorization. Keep attendance sessions, check-ins, manual corrections and visitor visits as persistent, conditionally constrained activity rows. Retain annual assessments and payment history as related ledger rows. Keep Notice separate because publication, language, approval and withdrawal form a distinct lifecycle.

Use portable FK, CHECK and uniqueness constraints, including attendance per student/session and assessment per student/year. Restrict direct writes. Serialize capacity and payment operations with PostgreSQL row locks or SQLite immediate write transactions. Enable SQLite FK enforcement on every connection. The Phase 2 amendment adds a non-null, default-true users.is_active through a follow-up revision. It preserves the existing users and relationships and adds no table. See the full design in [DATA_MODEL_SPEC.md](../DATA_MODEL_SPEC.md).

## Alternatives considered

- Nine tables with normalized hostels, departments and warden assignments would improve referential integrity and rename handling. The approved one-hostel warden scope and physical table limit favor validated fields.
- Combining Notice with HostelActivity would approach the three-to-five model recommendation. It would mix document publication with operational events and increase conditional validation.
- Separate activity subtype and payment tables would simplify individual row schemas and increase table count. Use type checks and self-references within the approved tables.

## Consequences

The six-table limit preserves one separate notice lifecycle. Code allowlist changes and scoped history need explicit governance because codes have no FK targets. Conditional event rows and two database locking paths need future boundary and concurrency verification. The earlier reopening and visitor correction persistence concerns are resolved in the G01–G02 specification through complaint metadata and typed activity audit rows. G03 adds a warden-confirmed type independent of room allocation.

## Review trigger

Review when scope assignments become many-to-many, code history requires referential integrity, activity subtypes outgrow shared constraints, or approved API behavior requires additional persistence.
