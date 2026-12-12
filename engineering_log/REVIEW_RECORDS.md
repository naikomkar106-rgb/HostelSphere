# Review Records

## Final independent release QA

Release classification: NOT READY. The local candidate passed its full regression and standard browser suites. Remote main was still compatibility commit 06151fd. Hosted public HTTPS and Groq live preflight were transport-blocked, and no authorized private production database connection was available. No hosted write, migration, publish, deployment or commit action was performed. The isolated schema was 0006 with nine domain tables, 51 versioned operations and zero SQLite foreign-key violations. [Consolidated QA report](../testing_evidence/final_qa/FINAL_QA_REPORT.md).

## Final UAT review gate

The current release addresses manual UAT findings in the deployed role pages. ADR-006 records the checkout, attendance, scope and academic-year decisions. Migration 0006 is additive. Production remains operator-controlled and requires a verified backup, compatibility health release, an approved row mapping, audited migration and a coordinated automatic deploy. Access to existing user accounts, external deployment and unmasked real student records was outside local testing. Final results were 240 regression passes, 16 browser passes, zero Bandit findings and a passed SQLite upgrade of populated fixtures. The checkout readiness race was verified by the final full browser rerun. Browser, regression and security evidence are summarized in the [verification report](../testing_evidence/REPORT.md).

## Administrator account management — release review

The developer reported the existing Render/Supabase deployment at revision 0004 without onboarding and authorized account management. ADR-005 documents this scope change. Added release deliverables include the operator bootstrap, explicit Admin hostel selection, account version checks, and a credential-free audit trail. The previous verified baseline remains separately attributed to the developer. The developer's new production review and rollout authorization are pending.

Agent verification for this batch: 211 regression cases passed, 14 Chromium workflows passed, SQLite migration and FK checks passed in isolation, PostgreSQL SQL compiled offline, dependencies passed, the secret scan reported zero findings across 168 files, and Bandit found zero issues. The seven-table and 44-operation counts were confirmed through the migrated schema and OpenAPI. The retained SQLite file was unchanged. Evidence is summarized in the [verification report](../testing_evidence/REPORT.md).

Use the [deployment runbook](../docs/DEPLOYMENT.md#account-management-rollout) for the ordering and commands. Keep auto-deploy paused, rotate any previously exposed credentials, verify an authorized backup, migrate first, deploy and drain old code, and then provision the first hosted administrator. Process-local throttling, cookie-only logout, and live PostgreSQL transaction and locking verification remain documented limits.

## RR-002 — Phase 2 authentication and authorization

**Status:** Implementation complete and automated regression passed. Developer closeout review and browser verification of the corrected root URL remain pending. Phase 3 has not started.

### Scope and findings

| Finding | Correction and evidence |
| --- | --- |
| Account-status specification gap | Added a non-null, default-true Boolean to the existing users table through the local follow-up revision. Authentication checks the stored status at login and on protected requests. Local migration verified four active accounts, unchanged legacy fields and relationships, and zero foreign-key violations. Six domain tables remain. |
| Inactive-account and expiry test gaps | Revised the inactivity case to revoke access for a previously working cookie after deactivation. Used a valid login-issued token to test immediately before, exactly at, and after expiry. These were coverage gaps, with no earlier runtime failure attributed to them. |
| Rate-limit verification gap | Verified the reported suite covers five admitted attempts, a rejected sixth, admission at the exact window boundary and simultaneous single-process reservations. |
| Logout catalogue discrepancy | Added the explicitly authorized logout endpoint to the original 38-route catalogue. The approved design baseline is 39 JSON method-and-path pairs. |
| Homepage navigation incident | Missing GET / caused the developer-observed 404. Added a page-only redirect using existing authentication. Anonymous, malformed-cookie and expired-session requests reach /login. Valid sessions reach /home. DR-002 is resolved and automated regression-verified. |

### Verification evidence

- **Developer-reported automated execution.** The developer reported running the complete regression suite under Python 3.12.10 and Pytest 9.2.0. All 94 tests passed, zero failed, no warnings were reported, and the run took 19.72 seconds. The result includes the previous 90 cases and all four homepage redirect cases. The exact invocation for this run was not supplied.
- **Developer-reported browser execution.** In the earlier developer browser session, the login page rendered and Student, Warden, Principal and HOD sign-ins succeeded. Logout succeeded and a subsequent visit to the protected `/home` returned the login page. Incorrect credentials displayed “Invalid login credentials.” The original root URL returned `{"detail":"Not Found"}`. Browser verification of the corrected root URL remains pending.
- **Prior agent checks.** Source inspection confirmed the homepage redirect was outside the JSON API catalogue. Earlier local SQLite migration verification compared existing account fields to the backup. Live PostgreSQL and database concurrency verification remain separate.
- **Records.** [Prompt Records](PROMPT_RECORDS.md), [Inspection Records](INSPECTION_RECORDS.md), [Debugging Records](DEBUGGING_RECORDS.md), and [Test Design Records](TEST_DESIGN_RECORDS.md).

### Accepted scope choices and retained limitations

- The six domain tables are retained. The separately authorized logout accounts for the change to 39 JSON routes. Homepage navigation is outside that count.
- The developer accepted possible reuse of an otherwise valid unexpired JWT after account reactivation **for the academic prototype only**. Logout clears the browser cookie. Before production, persist and advance an account revocation version on deactivation and validate it on each authenticated request. See [ADR-003](../docs/adr/ADR-003-authentication-authorization.md).
- The login limit is five attempts per source IP per 60 seconds **per process**. Cross-worker enforcement and trusted proxy identity remain deployment review items.

The agent did not rerun tests or browser checks, modify application code, change the database or start the next phase.

## RR-002 completion update — signed-out root browser check

**Phase 2 is complete.** The developer reported that the corrected root URL redirects to the login page while signed out. This closes the previously pending browser check. The earlier developer-reported automated baseline remains 94 passed, 0 failed, and no warnings reported in 19.72 seconds. The developer did not report a separate signed-in root browser check. Authenticated and expired-session root routing remain covered by the automated cases. The existing prototype JWT reactivation limitation and per-process login throttling limitation still apply.

## Phase 3 batch review handoff — user names, complaints and visitors

**Status:** Source, interfaces, migration and tests prepared. Developer review pending. The developer's 118-pass report applies to the prior baseline only.

- **User names:** Additive nullable column preserves legacy fields and names only reserved demo identities. Apply the prepared migration only after approval. A missing real name stays missing until provided through an authorized source.
- **Complaints:** Manual lifecycle and audit operations use existing models and scope rules. The AI solution route preserves the contract surface but is unavailable pending Gemini/proof integration. No dashboard scope was expanded.
- **Visitors:** Scoped host lookup, masked contacts, live filters/history and append-only corrections use existing activity types. The developer's duplicate-checkout rejection supersedes prior retry behavior.

No new JSON endpoints, new tables, live execution or deployment. See the inspection and test design entries for actual coverage and remaining verification.


## User names, complaints and visitors — follow-up review

- The developer reported **124 automated tests passed**. Execution duration and warning count were not supplied. Mark complaint and visitor regression as automated-verified from the developer report. Browser verification for both modules remains pending.
- The agent applied only the authorized local user-name migration. Verified backup integrity, revision `0003_user_full_name`, preservation of four accounts and three room configurations and all existing allocations, the four synthetic names, six domain tables, and foreign-key integrity. See the corresponding [Inspection Record](INSPECTION_RECORDS.md).

## Attendance Management — prepared for developer review

The source and 14 prepared cases use six existing domain tables and seven existing attendance routes within the 39-pair catalogue. The additive `0004_attendance_settings` revision and QR renderer dependency await runtime authorization. Static verification covered parser checks, route parity, authorization and transaction wiring. Browser device and permission checks, live PostgreSQL transaction verification, and the production implications of process-local throttling and spoofable client location remain pending.


## Attendance Management — automated regression verified

The developer reported 138 automated passes. No duration or warning count was reported. The agent verified the authorized local backup and upgrade to `0004_attendance_settings`, preservation of all pre-existing domain records and SQLite foreign-key integrity. Browser camera, device GPS and live PostgreSQL verification remain pending. Complaint and visitor browser checks are also pending.

## Fee Management — implementation review pending

Five existing API routes and the student/warden views are implemented. Same-year assessments use a fixed rate snapshot, and append-only simulated confirmations use a transactional balance recheck. The warden roster and annual summary extend the existing list contract. A plain-text training QR avoids real bank routing. Chosen limits and outstanding verification are described in the Inspection and Test Design Records. No new fee schema or runtime result is reported.

## Notice Management — implementation review pending

Six existing API routes and role-scoped views are implemented. The warden records explicit approval against the displayed content digest, and withdrawal preserves audit state. The HOD audience is derived from active department students in the target hostel. Principal and HOD access is read-only for active publications. AI validation, published notice revision workflows, browser validation and live database verification remain pending. No new notice schema or runtime result is reported.

## Fee Management and Notice Management — automated regression verified

The developer reported **150 automated tests passed**, covering the existing suite including fee and notice regression. Duration and warning count were not reported. Browser verification remains pending for both modules.

## Gemini AI Complaint Assistant — source review pending

Agent static checks verified the protected route and review boundaries, safe input projection, manual fallback and syntax. The student's approval persists with the final submitted fields. The warden approves a reviewed solution without changing the complaint lifecycle. The developer has not yet run the mocked tests or verified this component in a browser.

## Gemini AI Notice Generator — source review pending

The existing notice editor accepts an editable AI draft in four languages. Only an explicit publication action can approve and publish a saved revision. Agent static checks covered shared SDK configuration, response validation and protected interfaces. Live Gemini and browser flows remain unverified. No live provider call, dependency installation, test execution, database change or deployment took place.

## Browser and live Gemini follow-up — partial verification

Developer-reported baseline: 173 passes in 28.22 seconds. Agent regression: 173 passes in 29.98 seconds after selecting an authorized workspace-local temp location. The retained SQLite database was unchanged. Nine browser workflows and three live generation workflows remain pending because this environment blocked Playwright installation, native Chromium rendering and Gemini connectivity. The configured key was never logged. Automated local HTTP confirmed manual fallback and the room USN-versus-name search gap. This is agent execution evidence and does not constitute manual browser verification. See [the consolidated report](../testing_evidence/REPORT.md).

## Browser infrastructure, room search and dashboards — review evidence

The original developer run had nine timeouts from a shared assertion that expected a role-specific URL after login. Screenshots confirm signed-in pages, and the corrected runner checks the application’s canonical /home and role. A first agent run passed authentication and stopped on Windows cleanup. Graceful isolated Uvicorn shutdown enabled the full rerun. Agent verification: 176 regression passes in 31.17 seconds and 10 Playwright workflows passed in 81.77 seconds. The room search gap is corrected and the four dashboard views are browser-verified. Physical attendance hardware, live Gemini and live PostgreSQL remain separate verification items. These observations are automated agent evidence.

## Gemini diagnosis — provider response pending

Both developer attempts produced the same application error. The old mapping prevented reliable attribution to an upstream cause. Agent verification confirmed the model reaches the isolated application and both manual flows work. The diagnostic now reports sanitized Google status and field categories. The agent's plain live request was blocked before a provider response; the network-enabled diagnostic is the remaining review checkpoint.

Final agent regression evidence for this review is 184 pytest passes in 41.84 seconds and 10 Playwright passes in 85.91 seconds, with zero failures or skips in either run. Provider diagnosis is still pending in normal PowerShell. The local database, model configuration, privacy projection and human approval rules remain intact.

## Groq Cloud and deployment readiness review

The human-approved provider decision is documented in [ADR-004](../docs/adr/ADR-004-ai-provider-selection.md). Gemini stopped being an active provider and its failure evidence was preserved. Agent verification recorded 192 regression passes and ten browser passes. The optional live key, Bandit execution and an authorized live PostgreSQL/Render verification remain pending. The deployment package and runbook are prepared for developer review.


## Final QA correction review

Agent verification resolved the three scoped defects. The complete regression suite passed 249 tests in 62.57 seconds. Four affected browser workflows passed in 18.53 seconds, including independent laptop/phone checkout contexts. Bandit reported no findings, no scanner errors and no exclusions. Dependency integrity and the secret scan passed. The operator's successful backup/restore, local PostgreSQL 0006 migration and 12-field mapping rehearsal are separately human-reported. The correction retest used disposable SQLite and synthetic records. The retained SQLite SHA-256 was unchanged. No production database, Render deploy, Git index or remote was changed. Hosted verification and physical-device checks remain pending. No additional migration is required for the corrections. The complete UAT release still requires the reviewed migration and scope mapping at revision 0006.


## Professional portal redesign review

Agent verification covered the approved local redesign, the retired routes, scoped attendance, manual complaint workflows, mocked notice writing, visitor management, two-context sandbox payments and multilingual receipts. The single full pytest run produced 248 passes and one stale absolute-link assertion, corrected and passed in the focused 34-test rerun. The affected Chromium run passed all 13 cases, and the final focused browser subset passed all three. Visual evidence used paired synthetic screenshots. Local security checks found no Bandit findings, dependency conflicts or secret findings. No new schema revision is required. The operator has not yet approved publication from this checkout.


## Targeted AI notice correction review

The single full pytest run passed all 282 tests in 91.88 seconds. The final focused AI suite passed 71 and Chromium passed both isolated notice workflows in 10.88 seconds. Bandit reported zero findings, skipped tests or scanner errors across 78 files and 5,678 lines. Dependency integrity passed and the 194-file secret scan reported zero findings. The observed checkout began at clean `0ac0738`. No migration, frontend change or production write was made. The exact live Groq outage probe was blocked at network transport. Run it from an authorized PowerShell terminal with private configuration before approving rollout.
