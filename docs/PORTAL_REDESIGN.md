# Portal redesign and simplified workflows

The redesign was implemented in a separate clean checkout outside OneDrive, based on the GitHub main commit `bdba648`. It covers login, all five dashboards, account management, registration, password settings, rooms, attendance, complaints, visitors, fees, notices and sandbox checkout.

## Design and behavior

- Authenticated pages share a header with the current scope, account menu and sign-out, plus role-specific sidebar navigation with an active-page indicator and a mobile toggle. The sign-in page and payment checkout share the design tokens and keep their task-specific layout.
- The previous global form grid, full-width field rules and separately defined workspace widths caused inconsistent rows and alignment. The component stylesheet defines the shell, surfaces, table containers, status labels, touch controls, dialog bounds and focus states. Scheduling groups date and time controls explicitly and keeps geofence settings collapsed.
- Attendance roster and history use tables with IST date and time. Search and status filtering apply to the selected Warden roster, and the record table can query an IST calendar date. Historical voided records remain visible as voided. Wardens schedule, show the common QR and close sessions. New marks require authenticated student QR plus GPS. There is no supervised manual alternative, and no role has an attendance correction privilege.
- Complaints are manual. Wardens see scoped student name, USN and current room where available. The table opens one detail dialog for description and allowed actions. Resolved is final, and historical Reopened items can complete their previous lifecycle. Existing reopening and AI-related data remain stored.
- The notice assistant accepts one public instruction. Its preliminary preview and Regenerate action do not save or publish. Use Notice asks before replacing entered content. Manual writing shares the same editor. Drafts and existing publication actions still enforce audience scope and explicit approval. Existing four-language support uses explicit language cues and script inference. If a short Devanagari instruction is ambiguous, specify Hindi or Marathi in the text.
- AI privacy screening rejects recognizable private patterns and known account details locally. It cannot identify every way free text could contain confidential information. Enter public announcements only. Human review is required to catch any missing condition or inaccurate language in generated prose.
- Visitors use the existing student, name, contact, purpose and timestamp fields. Language is absent from registration and its contract. The existing schema has no separate relationship field. Checkout and visitor-specific audit correction remain available to the assigned hostel manager.
- The payment engine, ledger, receipt renderer and schema were preserved. The production schema stays at `0006_hostel_operations`. The 51-operation catalogue includes five authenticated compatibility stubs that return HTTP 410.

## Evidence and rollout

Local browser and pytest evidence is stored under ignored `testing_evidence/redesign-*` directories. Visual testing uses only synthetic data and checks all eight requested viewport sizes. The full-suite run and the focused retests are reported separately in the consolidated evidence. The [deployment runbook](DEPLOYMENT.md#portal-redesign-rollout-from-bdba648) includes the release checks. Hosted verification and a physical camera check remain separate.


## Verification results

| Check | Actual local result |
| --- | --- |
| Existing full pytest suite, run once | 248 passed and 1 failed in 82.36 seconds. The failing test expected an absolute room-management link. The shared navigation intentionally uses an equivalent same-origin relative link. |
| Focused retest after updating that assertion | 34 passed in 10.41 seconds, including the formerly failing case, notice and approval behavior, and the multilingual PDF receipt tests. |
| Affected Chromium workflows | 13 passed, 0 failed and 0 skipped in 111.48 seconds. Covers attendance QR renewal, complaints, notice writing, visitors, rooms, accounts, dashboards, both payment flows, responsive navigation and live cross-context simulator synchronization. |
| Final Chromium regression subset | Attendance, mocked notice assistant and responsive shell all passed. |
| Additional targeted QA | Admin search and Cancel, HOD and Principal scope, payment receipt, priority forms and Warden quick actions passed. |
| Security and dependency checks | Bandit found zero issues in 77 files and 5,513 lines, with no exclusions or scanner errors. pip check exited 0 with no declaration mismatches. The secret check scanned 187 files with zero findings. |
| Database and release validation | Disposable fixtures used 0006. Offline migration and data-preservation tests ran in pytest. The checkout still has 51 versioned operations. Alembic revisions, deployment settings and the receipt build smoke check remain unchanged. |

The Chromium screenshots use synthetic accounts. The payment workflow used two independent browser contexts and a real generated QR image. Attendance used synthetic geolocation and camera input. Live Groq, production and physical device behavior were outside this verification. No commit, push, production connection or deployment occurred.

The visual evidence includes baseline and updated screenshots for the sign-in page, all five dashboards, operational pages and payment checkout and confirmation, at mobile, tablet and desktop sizes. Keep screenshots private to the local checkout. Long or complex tables outside the mobile list layouts use internal scrolling.
