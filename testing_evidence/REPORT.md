# HostelSphere verification report

## Administrator release candidate

- Full isolated regression suite: **211 passed in 45.06 seconds**. Includes SQLite migration and history preservation, account-level revocation, last-active-admin contention, and PostgreSQL SQL compilation.
- Chromium: **14 passed, 0 failed, 0 skipped** in **96.49 seconds** using Playwright **1.66.0** on isolated revision **0005_account_management**. This includes the original ten workflows and four account-management workflows.
- Local audit: Bandit completed with **0 high, 0 medium, 0 low** findings across **63 files and 4,822 lines**, with no errors, exclusions or skipped tests. Dependency integrity passed, and the configured-secret scan reported zero findings across 168 files.
- Isolated Alembic metadata check detected no new upgrade operations. The production-style health check returned 200 for revision 0005 and 503 for the old revision marker in a disposable SQLite test. PostgreSQL SQL rendered offline successfully.
- The retained SQLite file digest was unchanged. The last 10 live Groq checks were developer-reported pre-enhancement evidence. This batch made no live AI calls. Actual hosted migration and PostgreSQL concurrency remain pending.
- [Regression console output](regression-admin.txt), [browser diagnostics](browser-results.json), [security audit](security-audit.json) and the masked screenshots below are local evidence.

Latest automated browser run `20261211T141029Z-fc7f3a` took 96.49s. Passed 14, failed 0, skipped 0.

| Case | Result | Failed operation | Evidence |
| --- | --- | --- | --- |
| authentication | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/authentication-passed.png) |
| rooms | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/rooms-passed.png) |
| room-name-search | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/room-name-search-passed.png) |
| complaints | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/complaints-passed.png) |
| visitors | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/visitors-passed.png) |
| attendance | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/attendance-passed.png) |
| fees | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/fees-passed.png) |
| notices | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/notices-passed.png) |
| security | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/security-passed.png) |
| dashboards | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/dashboards-passed.png) |
| admin-creates-staff | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/admin-creates-staff-passed.png) |
| warden-registers-student | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/warden-registers-student-passed.png) |
| registered-student-login | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/registered-student-login-passed.png) |
| admin-reset-and-status | passed | — | [Screenshot](screenshots/20261211T141029Z-fc7f3a/admin-reset-and-status-passed.png) |

The developer’s earlier run reported 9 TimeoutErrors in 78.84s. All screenshots showed signed-in dashboards. The shared helper expected `/home/{role}` although login opened `/home`.

The first corrected run confirmed authentication, then stopped on a Windows sharing violation during fixture cleanup. The harness now closes the Uvicorn server and its database pool before deleting the temporary database.

Attendance evidence covers QR rendering and rotation and simulated geolocation. Physical camera scanning and device location accuracy remain unverified. Live AI verification is tracked separately.

- [Latest browser diagnostics](browser-results.json)
- [Developer timeout run and original screenshots](browser-results-developer-9-timeouts.json)
- [First corrected run and cleanup interruption](browser-results-cleanup-failure.json)
- [Earlier verification evidence](REPORT-previous-verification.md)
- [Latest regression output](regression-admin.txt)
- [Current Groq verification](live-groq.json)
- [Historical Gemini evidence](live-gemini.json)
