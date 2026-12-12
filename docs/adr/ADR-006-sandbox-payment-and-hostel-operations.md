# ADR-006 — Sandbox payments and hostel operations

**Status** Accepted scope, production verification pending.

- Persist sandbox orders separately from immutable fee ledger entries. Orders expire after ten minutes. Limit pending orders per student to ten across workers and short-window creation attempts to twenty per process. A QR encodes an authenticated internal checkout URL only. The order owner explicitly authorizes the demo. Use the order reference as the unique ledger idempotency key. A locked order and assessment, or a SQLite immediate write, protect completion. An order never changes the balance until successful completion.
- Keep prior APIs and records compatible. New tables are additive. Deploy with both legacy and canonical scopes available to the running application until an operator explicitly maps existing records. No migration guesses account assignments.
- Store per-hostel academic year independently of historical records. Only the native assigned warden can change it. Use the Indian institutional timezone in date-based views with UTC persistence.
- Build daily attendance from underlying sessions. For a given date and hostel, any effective present record makes the student present. Absence is final only once every scheduled opportunity at that hostel has ended. Without a session use unrecorded.
- Keep Groq prompts limited to fixed public topic terms. Audience selection and exact details stay in the app.

Revisit after physical-device UAT or any change to retention, billing or attendance eligibility. The QR and downloadable receipts are demonstrations without banking integration.
