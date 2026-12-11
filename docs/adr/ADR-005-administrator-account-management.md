# ADR-005 — Administrator role and account management

**Status:** Accepted in the developer's administrator enhancement request. Implementation review and production rollout are pending.

## Context

After the initial Render deployment, the developer identified that the application had no way to provision real local accounts. The original design excluded an administrator role and relied on pre-provisioned or synthetic accounts. The deployed revision was reported as `0004_attendance_settings`.

## Decision

Add a fifth role, Administrator, with institution-wide aggregates and management of the six hostel modules. When an operation uses a warden-style scope, Admin supplies exactly one allowlisted hostel. Authorize on the server and revalidate active role and session version inside write transactions. Record the real actor on operational writes.

Keep direct student registration with scoped wardens and direct staff registration with administrators. Use an interactive, one-time operator bootstrap, then allow authorized Admins to edit eligible role assignments. Validate a contact email, accept email as a sign-in identifier within the selected account type, and reject ambiguous account matches. Enable authenticated password changes, audited resets, and atomic version advancement on security-sensitive account changes. Preserve bcrypt, cookie and CSRF policies.

Add nullable email, non-null session version, expanded role and scope checks, plus one account audit table in revision `0005_account_management`. Keep preexisting IDs and historical records. Serialize account changes with SQLite `BEGIN IMMEDIATE` or PostgreSQL a transaction advisory lock plus row locks to prevent simultaneous removal of the last active administrator.

## Alternatives considered

- Continue operator SQL provisioning. This would avoid application changes but leave onboarding, authorization enforcement, and audit consistency dependent on manual SQL.
- Use public registration, email verification or a hosted identity provider. These require workflows or external services outside the approved scope.
- Use expiring JWTs alone. The version check supports account-wide revocation without a new session table.
- Store account history in hostel activities. Campus-scope account events and the underlying operational activity constraints favor a dedicated table.

## Consequences

- Six existing operational tables and 39 original method/path pairs are retained. The audit table and five account-management pairs bring the totals to seven and 44.
- Account passwords, contact values and hashes remain outside audit details. The checked-in tests use synthetic accounts.
- The new version of the app requires fresh sign-in. Old application workers can use the migrated columns for their existing roles but lack the new session-version checks. Provision and begin account operations after the new release is healthy and the old workers have drained.
- Promotion or scope changes that would affect allocated rooms or referenced hostel history are rejected. Contact verification and account correction requests happen outside the app. No public recovery, SMTP, OTP or invitations are introduced.
- Application-enforced last-admin protection assumes account writes use the service. Database operators remain responsible for privileged maintenance and restore procedures.

## Review trigger

Revisit if hosted identity, shared throttling, account recovery, audit retention, per-session revocation, or formal student transfer workflows are approved.
