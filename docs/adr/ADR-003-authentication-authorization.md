# ADR-003 — Cookie JWT authentication and scoped authorization

**Status:** Accepted. The human explicitly approved this ADR in the final design request.

[ADR-004](ADR-004-ai-provider-selection.md) supersedes the Gemini provider choice. The security controls below still apply.

[ADR-005](ADR-005-administrator-account-management.md) extends the original role set and supersedes the prototype account-reactivation limitation. Security-sensitive account changes now advance a database-backed session version. Single-session logout still clears the browser cookie, and throttling remains process-local.

## Context

Students authenticate by USN. Staff use unique staff IDs. Sensitive records and state-changing requests require consistent protection in a same-origin Jinja2 application.

## Decision

Verify passwords with bcrypt and put a signed, eight-hour JWT in an HttpOnly cookie. Use Secure cookies in HTTPS production. Keep signing credentials and Gemini credentials in environment variables. Return generic login failures. Initially provide no self-service password recovery. Enforce server-side CSRF validation on authenticated writes and rate-limit login and both AI generation routes. Cookie attributes beyond the approved requirements, revocation and CSRF mechanics require implementation review.

Each account holds one of Student, Warden, Principal or HOD. Resolve the current account and scope on the server. Both login and token use require the persisted users.is_active flag. Activation and deactivation are authorized maintenance, without a role or endpoint addition. Students access own records. Wardens manage their assigned hostel. The Principal has campus-wide read-only access. HODs have read-only access for their department. Check access at resource, query and response-field boundaries.

Use redacted necessary input and validated Gemini outputs. Do not expose credentials, confidential student information or logs containing sensitive personal details. Require student approval before AI-assisted complaint submission and warden approval before notice publication. Keep manual workflows available.

## Alternatives considered

- Browser-managed bearer tokens would expose token handling to frontend code. HttpOnly cookies fit same-origin browser authentication and require CSRF protection.
- Server-side session storage could simplify immediate revocation but would introduce session state outside the approved JWT design.
- UI-only authorization would omit access checks when clients call APIs directly. Scoped server checks apply equally to Jinja2 and JSON operations.

## Consequences

Cookie-based authentication reduces exposure to script access but requires CSRF controls. Role and scope checks must remain current after assignments change. Configured rate limits and secret rotation require operational ownership. Logout clears the browser cookie. Inactive account status rejects later requests across workers after commit. The developer accepted the possibility of token reuse on account reactivation for the academic prototype only. Before production, persist a per-account revocation version, advance it atomically on deactivation, and require each JWT to match the current version. Reactivation then requires a fresh login.

## Review trigger

Revisit on revocation or account-lifecycle requirements, cross-origin clients, institutional identity integration, or changes to AI data handling.
