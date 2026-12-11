# HostelSphere verification report

Latest automated browser run `20261211T110034Z-96f4bc` took 84.41s. Passed 10, failed 0, skipped 0.

| Case | Result | Failed operation | Evidence |
| --- | --- | --- | --- |
| authentication | passed | — | [Screenshot](screenshots/20261211T110034Z-96f4bc/authentication-passed.png) |
| rooms | passed | — | [Screenshot](screenshots/20261211T110034Z-96f4bc/rooms-passed.png) |
| room-name-search | passed | — | [Screenshot](screenshots/20261211T110034Z-96f4bc/room-name-search-passed.png) |
| complaints | passed | — | [Screenshot](screenshots/20261211T110034Z-96f4bc/complaints-passed.png) |
| visitors | passed | — | [Screenshot](screenshots/20261211T110034Z-96f4bc/visitors-passed.png) |
| attendance | passed | — | [Screenshot](screenshots/20261211T110034Z-96f4bc/attendance-passed.png) |
| fees | passed | — | [Screenshot](screenshots/20261211T110034Z-96f4bc/fees-passed.png) |
| notices | passed | — | [Screenshot](screenshots/20261211T110034Z-96f4bc/notices-passed.png) |
| security | passed | — | [Screenshot](screenshots/20261211T110034Z-96f4bc/security-passed.png) |
| dashboards | passed | — | [Screenshot](screenshots/20261211T110034Z-96f4bc/dashboards-passed.png) |

Latest regression result from the linked output: `192 passed in 45.78s`.

The developer’s earlier run reported 9 TimeoutErrors in 78.84s. All screenshots showed signed-in dashboards. The shared helper expected `/home/{role}` although login opened `/home`.

The first corrected run confirmed authentication, then stopped on a Windows sharing violation during fixture cleanup. The harness now closes the Uvicorn server and its database pool before deleting the temporary database.

Attendance evidence covers QR rendering and rotation and simulated geolocation. Physical camera scanning and device location accuracy remain unverified. Live AI verification is tracked separately.

- [Latest browser diagnostics](browser-results.json)
- [Developer timeout run and original screenshots](browser-results-developer-9-timeouts.json)
- [First corrected run and cleanup interruption](browser-results-cleanup-failure.json)
- [Earlier verification evidence](REPORT-previous-verification.md)
- [Latest regression output](regression.txt)
- [Current Groq verification](live-groq.json)
- [Historical Gemini evidence](live-gemini.json)
