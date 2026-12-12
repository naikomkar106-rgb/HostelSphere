# HostelSphere verification report

## Final UAT release evidence

| Check | Actual result |
| --- | --- |
| Full pytest suite on isolated SQLite | 240 passed in 39.31 seconds. |
| Headless Chromium | 16 passed, 0 failed, 0 skipped in 97.84 seconds. |
| Responsive matrix | Five roles across 320×568, 375×812, 390×844, 430×932, 768×1024, 1280×800, 1440×900 and 1920×1080. The browser checked page overflow, visible control bounds and mobile menu interaction. |
| Cross-device payment | A real QR decoded to the local checkout URL. A second, independently authenticated mobile browser context posted ₹20,000 once against a ₹80,000 assessment. Both contexts showed ₹60,000 outstanding. The laptop updated by polling. The mobile context downloaded the demonstration PDF and refreshed the completed order. |
| Attendance | Verified real QR generation, decode and rotation, simulated camera permission denial and a synthetic camera QR scan with camera teardown, simulated GPS, duplicates, supervised check-in, correction and closure. |
| Migration and mapping | 0005→0006 preserved five fixture accounts, password hashes and historical finance rows. SQLite foreign-key checks passed. Deployment patch applies cleanly and PostgreSQL DDL compiled offline. |
| Security | Bandit zero findings, errors, skipped checks or exclusions across 76 files and 5,574 lines. Dependency check passed. Secret scan reported zero findings across 197 files. |
| Groq | Transport-blocked model preflight, 8 skipped live checks, 1 passing isolated manual fallback. No live provider workflow was reported as passing in this run. |

The migration raises the schema to nine domain tables and 51 total versioned API operations, including the PDF receipt route. The retained SQLite digest matched its pre-test value. The reported hosted release and production records were outside execution. Physical camera and GPS UAT, live PostgreSQL concurrency and staged production rollout remain pending. The PDF built-in font may render replacement marks for some non-Latin names. The original spelling remains in the checkout and accessible PDF text.

- [Full pytest output](regression-uat.txt)
- [Payment success on mobile](screenshots/20261212T051236Z-b3b872/payment-mobile-success-passed.png)
- [Laptop result](screenshots/20261212T051236Z-b3b872/cross-device-payment-passed.png)
- [Previous checkout readiness failure](browser-results-uat-checkout-readiness.json)
- [Security output](security-audit.json)
- [PostgreSQL DDL](migration-0006-postgresql.sql)
- [Staged deployment runbook](../docs/DEPLOYMENT.md#final-uat-release-on-render)

<details>
<summary>Exact workspace files changed (26 added, 63 modified)</summary>

### Added

- `app/core/institution.py`
- `app/core/receipt_pdf.py`
- `app/map_hostel_scopes.py`
- `app/models/hostel_settings.py`
- `app/models/payment_order.py`
- `app/repositories/hostel_settings.py`
- `app/repositories/payments.py`
- `app/repositories/scope_transition.py`
- `app/routers/academic_year.py`
- `app/routers/payments.py`
- `app/services/academic_year.py`
- `app/services/payments.py`
- `app/static/css/institution.css`
- `app/static/js/attendance_daily.js`
- `app/static/js/institution.js`
- `app/static/js/payment_checkout.js`
- `app/static/vendor/jsQR.LICENSE`
- `app/static/vendor/jsQR.js`
- `app/templates/attendance_daily.html`
- `app/templates/institution_assets.html`
- `app/templates/payment_checkout.html`
- `app/templates/section_menu.html`
- `docs/adr/ADR-006-sandbox-payment-and-hostel-operations.md`
- `docs/deployment-expand-health.patch`
- `migrations/versions/0006_hostel_operations.py`
- `tests/test_final_operations.py`

### Modified

- `.env.example`
- `PROJECT_SPEC.md`
- `README.md`
- `app/core/config.py`
- `app/core/database.py`
- `app/main.py`
- `app/models/__init__.py`
- `app/models/notice.py`
- `app/models/user_account.py`
- `app/repositories/account_management.py`
- `app/repositories/attendance.py`
- `app/repositories/dashboard.py`
- `app/repositories/fees.py`
- `app/repositories/notices.py`
- `app/routers/accounts.py`
- `app/routers/attendance.py`
- `app/routers/auth.py`
- `app/routers/hostel_records.py`
- `app/routers/notices.py`
- `app/routers/rooms.py`
- `app/seed_demo.py`
- `app/services/account_management.py`
- `app/services/ai_privacy.py`
- `app/services/attendance.py`
- `app/services/dashboard.py`
- `app/services/fees.py`
- `app/services/notices.py`
- `app/static/js/accounts.js`
- `app/static/js/attendance.js`
- `app/static/js/auth.js`
- `app/static/js/dashboard.js`
- `app/static/js/fees.js`
- `app/static/js/hostel_records.js`
- `app/static/js/notices.js`
- `app/templates/accounts.html`
- `app/templates/attendance.html`
- `app/templates/complaints.html`
- `app/templates/fees.html`
- `app/templates/landing.html`
- `app/templates/login.html`
- `app/templates/notices.html`
- `app/templates/rooms.html`
- `app/templates/visitors.html`
- `docs/API_SPEC.md`
- `docs/DATA_MODEL_SPEC.md`
- `docs/DEPLOYMENT.md`
- `docs/DESIGN_REVIEW.md`
- `docs/IMPLEMENTATION_PLAN.md`
- `docs/ROLE_AUTHORIZATION.md`
- `engineering_log/AI_USE_DISCLOSURE.md`
- `engineering_log/ASCR.md`
- `engineering_log/DEBUGGING_RECORDS.md`
- `engineering_log/INSPECTION_RECORDS.md`
- `engineering_log/PROMPT_RECORDS.md`
- `engineering_log/REVIEW_RECORDS.md`
- `engineering_log/TEST_DESIGN_RECORDS.md`
- `render.yaml`
- `testing/browser_workflows.py`
- `testing_evidence/REPORT.md`
- `tests/test_account_management.py`
- `tests/test_attendance.py`
- `tests/test_dashboard_and_room_search.py`
- `tests/test_fee_notice.py`

</details>

Latest automated browser run `20261212T051236Z-b3b872` took 97.84s. Passed 16, failed 0, skipped 0.

| Case | Result | Failed operation | Evidence |
| --- | --- | --- | --- |
| authentication | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/authentication-passed.png) |
| rooms | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/rooms-passed.png) |
| room-name-search | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/room-name-search-passed.png) |
| complaints | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/complaints-passed.png) |
| visitors | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/visitors-passed.png) |
| attendance | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/attendance-passed.png) |
| fees | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/fees-passed.png) |
| notices | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/notices-passed.png) |
| security | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/security-passed.png) |
| dashboards | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/dashboards-passed.png) |
| admin-creates-staff | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/admin-creates-staff-passed.png) |
| warden-registers-student | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/warden-registers-student-passed.png) |
| registered-student-login | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/registered-student-login-passed.png) |
| admin-reset-and-status | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/admin-reset-and-status-passed.png) |
| cross-device-payment | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/cross-device-payment-passed.png) |
| responsive-shell | passed | — | [Screenshot](screenshots/20261212T051236Z-b3b872/responsive-shell-passed.png) |

Latest regression result from the linked output: `240 passed in 39.31s`.

The developer’s earlier run reported 9 TimeoutErrors in 78.84s. All screenshots showed signed-in dashboards. The shared helper expected `/home/{role}` although login opened `/home`.

The first corrected run confirmed authentication, then stopped on a Windows sharing violation during fixture cleanup. The harness now closes the Uvicorn server and its database pool before deleting the temporary database.

Attendance evidence covers QR rendering, rotation, simulated camera permission and synthetic camera scanning, and simulated geolocation. Physical camera scanning and device location accuracy remain unverified. Live AI verification is tracked separately.

- [Latest browser diagnostics](browser-results.json)
- [Developer timeout run and original screenshots](browser-results-developer-9-timeouts.json)
- [First corrected run and cleanup interruption](browser-results-cleanup-failure.json)
- [Earlier verification evidence](REPORT-previous-verification.md)
- [Latest regression output](regression-uat.txt)
- [Current Groq verification](live-groq.json)
- [Historical Gemini evidence](live-gemini.json)


## Follow-up correction retest

QA-001, QA-002 and QA-003 passed isolated targeted retests. The focused checks produced 9 passing PDF tests and 3 passing QA browser cases. The complete regression run finished with 249 passed in 62.57 seconds. Affected Chromium workflows for cross-device payment, fees, dashboards and Admin reset/status produced 4 passed, 0 failed and 0 skipped in 18.53 seconds. Independent extraction preserved the synthetic names for all four supported languages. Windows PDF visual inspection covered Hindi, Marathi and Kannada. Bandit reported zero findings across 76 files and 5,675 lines, the 228-file secret scan reported zero findings, and dependency integrity passed. These runs occurred before the final documentation and Render build-only changes. A separate database-free smoke test rendered with all three fonts. The raw correction reports are kept in ignored local `testing_evidence/qa_corrections/`.

The correction retest used disposable SQLite and synthetic records. The retained SQLite SHA-256 was unchanged. No production database, Render deploy, Git index or remote was changed. Hosted verification and physical-device checks remain pending. No additional migration is required for the corrections. The complete UAT release still requires the reviewed migration and scope mapping at revision 0006.


## Deployed baseline portal redesign

A distinct isolated verification batch covered the professional portal at baseline `bdba648`. See [the implementation and verification report](../docs/PORTAL_REDESIGN.md). The full pytest invocation yielded 248 passes and one obsolete absolute-link expectation. The focused 34-test rerun passed with the updated same-origin navigation expectation. The affected browser run yielded 13 passes and its final focused check yielded 3 passes. Paired private visual evidence covers 25 pages at eight viewport sizes. The local Bandit, dependency and secret checks passed. These are local findings, with hosted verification pending.


## Targeted notice generation correction

Reproduced rejection of a valid English outage notice when its formatted clock times introduced digit substrings absent from the original instruction. The revised validator compares normalized dates, times, ranges and amounts. Final isolated verification passed 282 full pytest cases, 71 focused AI cases and both notice Chromium workflows. Bandit, dependency integrity and the secret scan passed. The live Groq outage request was blocked before any HTTP response. Full local evidence is Git-ignored under `testing_evidence/notice-bugfix/`. No hosted publication or migration was performed.
