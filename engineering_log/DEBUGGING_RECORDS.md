# Debugging Records

## Final UAT findings and correction

The old fee QR encoded a simulation label and the browser held a signed intent, so no second device could open or observe checkout. The old notice editor sent only its separate AI fields, and the fixed topic vocabulary missed valid rules, attendance, holiday, fee and inspection language. Attendance only created sessions relative to the server's current time, and the roster labelled open-session non-check-ins as absent. Corrections retain fixed-topic projection, replace browser-only checkout with durable state, and add scheduled attendance and distinct pending status. A new receipt test exposed inconsistent clocks between the injected checkout service and ledger creation. The payment row now uses the same service clock as checkout. The legacy fee contract test was updated for the new additive student-count field. A later Chromium run timed out waiting for checkout authorization. Its screenshot still showed the first checkout screen after Playwright clicked Pay Now. The server-rendered button was actionable before the deferred JavaScript registered listeners. Checkout controls are now disabled until handlers are attached. The failed browser report and screenshot are retained.

## Post-deployment onboarding gap and verification findings

The developer reported a working production deployment without provisioned user accounts. The old role constraint and the lack of self-service or authorized operator onboarding explained the gap. This is a scope/specification discovery, not a previously failed runtime test. Administrator and onboarding functionality was subsequently authorized by the developer and documented in ADR-005.

The first 11-case Admin verification run recorded 9 passes and two new fixture failures. Both HTTP test clients shared the simulated IP, causing an expected 429 on the sixth login, and the role/scope history fixture supplied a naïve timestamp to the UTC ORM type. Distinct simulated client IPs and an explicitly UTC fixture fixed the tests. The next full suite passed 210 cases in 72.14 seconds. The first security run reported two B105 warnings on boolean success fields; the password endpoints were simplified to HTTP 204 and the repeated Bandit scan reported zero findings without suppressions. A later extension of the Admin scope test sent an API GET to the HTML fee page path and correctly received 404. The test was corrected to use `/api/v1/fee-assessments`, with route diagnostics on failure. These observations do not change the earlier deployed baseline.

## DBG-001 — Valid visitor checkout correction rejected

**Status:** Root cause confirmed by source inspection. Proposed fix awaits human review. Application, migration and test sources were left unchanged.

### Human-reported reproduction

Command reported by the human:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

The human reported 48 collected, 47 passed, 1 failed, 37 warnings, and 6.05 seconds. The failed test was `tests/test_foundation.py::test_visit_correction_keeps_source_and_is_unique`. Reported error: `sqlite3.IntegrityError: CHECK constraint failed: ck_hostel_activities_text_kind`. The agent did not reproduce the test or execute a migration.

### Initial hypothesis

Before any source changes, the named text check suggested the valid G02 event discriminator exceeded its configured maximum length. A second possibility was that the model and the migrated schema disagreed about the limit. Compare both definitions, the test value and the approved G02 event shape.

### Source evidence and confirmed cause

- [HostelActivity model](../app/models/hostel_activity.py) includes `visit_checkout_correction` in the allowed kinds and defines `kind = mapped_column(String(24), nullable=False)`. The named check is `length(trim(kind)) > 0 AND length(kind) <= 24`.
- [Initial revision](../migrations/versions/0001_foundation.py) creates the same `String(24)` column, allowlist and named check. The model and migration agree with each other.
- The [test](../tests/test_foundation.py) inserts `kind="visit_checkout_correction"` with the correction actor, target visit, reason and timestamps. It expects that valid insert to succeed, a duplicate to fail, and the source visit's exit to remain NULL. This agrees with approved G02.
- The [data model specification](../docs/DATA_MODEL_SPEC.md) contains the same contradiction: its field specification says `String(24)` while its G02 activity row specifies `visit_checkout_correction`. The literal is **25 characters**, so the check evaluates false. PostgreSQL also enforces the declared varchar bound. The defect is a domain-length mismatch propagated into the ORM and frozen migration. It is independent of the Alembic warning or test assertions.

### Smallest proposed fix

Set the declared type to `String(25)` and change the named length check to `length(trim(kind)) > 0 AND length(kind) <= 25`. Align the data model field description. Keep the explicit kind allowlist, correction-shape checks, actor requirements, foreign keys, uniqueness and test expectations unchanged. The new bound fits the longest approved literal exactly.

If the current baseline has been applied only to disposable databases, align the ORM and initial migration for fresh installs. If an existing database and its revision history must be retained, leave the applied revision immutable and use a narrowly scoped follow-up migration. PostgreSQL can alter the column and replace the named CHECK. SQLite requires table recreation for those changes, with named checks, indexes, self-references and foreign key handling verified during migration. Existing database retention status is unknown. No database has been changed by this investigation. See [Alembic batch migration guidance](https://alembic.sqlalchemy.org/en/latest/batch.html).

### Verification plan after approval

1. Check that the approved kinds all fit the declared width and that ORM and migrated definitions agree.
2. Rerun the single failed test on a disposable migrated SQLite database and retain its assertions for the valid insert, rejected duplicate and unchanged source visit. Confirm unknown or invalid event kinds still fail.
3. Rerun the full suite and record actual counts and warnings. Render PostgreSQL migration DDL and check the width and named CHECK. If an authorized PostgreSQL test environment is available, verify the same positive and negative cases there. An offline render does not verify live behavior.
4. If a follow-up revision is required, verify rows, self-referential FKs, indexes and checks survive the SQLite upgrade and that foreign key enforcement is restored and verified.

### Separate Alembic warning investigation

`alembic.ini` sets `prepend_sys_path = %(here)s` and omits `path_separator`. Installed Alembic 1.20.1 emits a deprecation warning from its legacy `prepend_sys_path` splitter when that key is absent. The legacy splitter also treats spaces and colons as separators, which is unsuitable for this Windows project path. Propose `path_separator = os` under `[alembic]` as a separate configuration change. Installed Alembic supports it. The documented option was introduced in 1.16.0, so verify behavior with the currently permitted 1.15.x lower bound before claiming this applies to every supported version. Full warning output was unavailable, so the 37 warnings cannot all be attributed to this source. After approval, verify the relevant warning disappears and compare any remaining warnings independently. See the [Alembic configuration tutorial](https://alembic.sqlalchemy.org/en/latest/tutorial.html).

### Human-approved correction and static inspection

The human approved the exact-width correction and the Alembic configuration change in the prompt recorded in [PROMPT_RECORDS.md](PROMPT_RECORDS.md). The confirmed root cause is an approved 25-character discriminator constrained to 24 characters. Classification remains a schema constraint and portability defect. The corresponding allowed-kind branch and the test expectation are valid.

**Migration decision:** No SQLite database file was found in the project workspace outside the virtual environment. The configured default is `./hostelsphere.db`, no project `.env` was present, and the current shell had no `DATABASE_URL`. The human-reported suite uses disposable SQLite files under pytest's `tmp_path`. The available records show no deployment of the baseline or other persistent application database. On that evidence the initial migration was amended for fresh installs. External databases were not queried. If a retained database with the old revision is identified, it requires a separately reviewed follow-up migration.

**Before and after:**

```diff
- kind = mapped_column(String(24), nullable=False)
+ kind = mapped_column(String(25), nullable=False)
- sa.Column("kind", sa.String(24), nullable=False),
+ sa.Column("kind", sa.String(25), nullable=False),
- "length(trim(kind)) > 0 AND length(kind) <= 24",
+ "length(trim(kind)) > 0 AND length(kind) <= 25",
+ path_separator = os
```

The named CHECK was updated in both ORM and migration. The specification now says `String(25)`. The exact bound fits the longest allowed kind on SQLite and PostgreSQL without accepting an additional discriminator. `path_separator = os` makes Alembic use the Windows path separator in the current environment, addressing the warning separately.

**Agent static inspection:** Compared each edited file to its original text plus only the approved substitutions. Allowed-kind and activity-shape checks, correction requirements, FK definitions, unique constraints and the test file were unchanged. This was a source inspection. Tests, migrations and application initialization were not run.

**Verification plan:** After human approval, run the existing focused test on its disposable SQLite fixture, then the full suite. Confirm a valid correction persists, duplicate correction fails, and the source visit remains unchanged. Compile the PostgreSQL DDL and verify the same cases on an authorized PostgreSQL environment if available. Confirm the `path_separator` warning is gone with the installed Alembic and record any other warnings separately.

## DR-001 closure — SQLite regression verification

**Current status: Resolved and regression-tested on SQLite.** DR-001 refers to the incident originally filed above as DBG-001. The earlier status records the state at investigation time. The human reported that the targeted test passed after the approved widening to 25 characters.

| Run | Human-reported result |
| --- | --- |
| Targeted SQLite regression | `test_visit_correction_keeps_source_and_is_unique` PASSED. Exact invocation and elapsed time were not supplied. |
| Full foundation suite | `.\.venv\Scripts\python.exe -m pytest -v` using Python 3.12.10 and Pytest 9.2.0. 48 collected, 48 passed, 0 failed, no warnings reported, 4.97 seconds. |
| Previous foundation suite | 47 passed, 1 failed, 37 warnings, 6.05 seconds. |
| PostgreSQL migration | Offline compilation passed. Live PostgreSQL execution and concurrency verification remain pending. |

The agent recorded the supplied results and verified this entry was appended. The agent did not rerun tests or inspect a complete test transcript. The PostgreSQL result is compilation evidence only.

## DR-002 — Homepage navigation returned 404

**Status:** Root cause confirmed and the approved source correction prepared. Developer regression execution is pending.

**Developer-reported browser observations:** The login page rendered. Student, Warden, Principal and HOD signed in successfully. Logout succeeded, and visiting `/home` afterward returned the login page. Incorrect credentials displayed "Invalid login credentials." Only the reported root navigation returned `{"detail":"Not Found"}`. The agent did not repeat the browser run.

**Root cause and classification:** The navigation specification omitted a homepage route. Before correction, [app/main.py](../app/main.py) included the page router, and [app/routers/auth.py](../app/routers/auth.py) registered `/login`, `/home` and `/home/{role}`. It did not register `GET /`. Static inspection confirmed the unmatched path independently of cookie validation.

**Approved correction:** Register `GET /` on the existing page router. Call `authenticate_request` and issue a no-store HTTP 303 to `/home` for a valid session, or to `/login` when there is no valid session. The destinations do not redirect back to the root. Invalid and expired cookies follow the existing unauthenticated path. The 39 JSON API pairs are unchanged.

**Expected verification:** On the disposable authentication fixture, follow the homepage redirect for no cookie, a malformed cookie, a login-issued valid cookie, and the same kind of valid session at the exact expiry boundary. Expect one 303, followed by HTTP 200 at the specified destination. No regression result has been observed for this correction.

## DR-002 closure — automated regression verified

**Current status: Resolved and automated regression-verified.** The developer reported running the complete regression suite under Python 3.12.10 and Pytest 9.2.0. All 94 tests passed, zero failed, no warnings were reported, and the run took 19.72 seconds. The result includes the previous 90 cases and all four homepage redirect cases. The exact invocation for this run was not supplied.

The four passing cases cover anonymous, invalid-cookie, authenticated and expired-session navigation. In the earlier developer browser session, the login page rendered and Student, Warden, Principal and HOD sign-ins succeeded. Logout succeeded and a subsequent visit to the protected `/home` returned the login page. Incorrect credentials displayed “Invalid login credentials.” The original root URL returned `{"detail":"Not Found"}`. Browser verification of the corrected root URL remains pending. The agent recorded the supplied results without running tests or browser checks.

### DR-002 browser follow-up

The developer manually verified the corrected root URL directs a signed-out user to the login page. This completes the pending browser verification for the reported defect. DR-002 remains resolved and automated regression-verified. The agent did not run a browser session.

## DR-003 — Numeric input blocked student USN selection

The developer reported “Please enter a number.” after entering DEMO-STUDENT-001. Source inspection confirmed that the HTML used type=number, JavaScript sent the value as a database ID and the backend path accepted integer IDs. The browser prevented submission before backend lookup. This is a usability and specification gap. The correction adds scoped USN selection through the existing HTML route and preserves numeric downstream APIs. Student names lack a schema field or approved source and are shown as unavailable. Regression cases are prepared. Developer verification remains pending.

### DR-003 regression follow-up

The developer reported that all 118 automated tests passed. This supports automated regression closure for the previously prepared USN lookup cases. Execution duration and warnings were not supplied. Browser verification of the corrected USN selection remains pending. This result predates the name, complaint and visitor batch.

## Browser runner — shared signed-in URL mismatch and Windows teardown

The developer reported 0 passed, 9 failed and 0 skipped in 78.84 seconds with Playwright 1.66.0 and migration revision `0004_attendance_settings`. All nine recorded failures were TimeoutError. Inspection opened all nine original screenshots. Authentication, complaints and security had reached Student home. Rooms, room-name-search, visitors, attendance, fees and notices had reached Warden home. The prior helper called `page.wait_for_url("**/home/" + role)` immediately after login. The application success handler calls `window.location.replace("/home")` and the authenticated `GET /home` renders directly. The first wait in the helper was the shared failing operation. The active landing screens rule out initial login and server readiness failures for those cases.

Classification: test-infrastructure defect. Corrected the assertion to require the canonical origin and `/home`, the role data marker and the exact role heading. Authentication and the existing timeout remain in force. The original report and screenshots were retained. The first corrected run recorded one authentication pass then stopped during test cleanup with WinError 32. Replaced abrupt process termination with a per-case loopback Uvicorn server in a managed thread. The runner requests graceful shutdown and joins the server before disposable database cleanup. This addresses the observed sharing violation without changing application behavior.

Verification: the complete corrected headless Chromium run passed all 10 workflows in 81.77 seconds, with 0 failed and 0 skipped. The current report links that run, the original developer evidence and the intermediate cleanup interruption.

## Gemini metadata success and generation error classification

The developer reported a successful model metadata check and `503 AI_MODEL_UNAVAILABLE` in student complaint generation with `gemini-3.8-flash`. The subsequent `live-gemini.json` confirms the same application outcome with `gemini-2.5-flash`, SDK 3.9.0 and revision 0004_attendance_settings. That attempt recorded one pass, one failure and two skips in 2.91 seconds. Both subsequent cases were labeled as authentication or quota skips by the old runner. No upstream status or RPC details were saved.

Initial hypotheses were a provider request rejection, unsupported method or model, credential restrictions, quota, or configuration drift. Source inspection confirmed two reporting defects. The adapter mapped upstream HTTP 400 and 404 to the same model-unavailable code, and the runner mislabeled all stop reasons as authentication or quota. The developer's historical output cannot distinguish which provider status occurred. The underlying Google generation rejection is unresolved.

The adapter now distinguishes request rejection, missing model or method, invalid credentials, access denial, quota and transient network errors. It categorizes allowlisted provider status, reason and field types while excluding provider text, metadata values, request content and credentials. The live runner records the preceding sanitized cause on skipped workflows and validates the model in the isolated app. The standalone script compares plain generation with production structured generation using at most two requests and no retries.

Agent diagnosis: `.\.venv\Scripts\python.exe -B -m testing.diagnose_gemini` resolved `gemini-2.5-flash` and attempted one plain generation request. The SDK reported `ConnectError` without an HTTP response. Structured generation was skipped. A separate keyless TCP connection check returned WinError 10013. The diagnostic's output is recorded in `testing_evidence/gemini-diagnostic.json`. Next live evidence must come from a network-enabled normal PowerShell run using the same command.

Regression verification of the classification and harness changes passed 184 tests. Ten Playwright workflows also passed. The original live generation incident remains open pending the provider response from the standalone comparison.


## Gemini SDK-default generation succeeds outside the app

The developer ran the installed SDK directly in normal PowerShell. They entered the key through a hidden prompt and used `genai.Client(api_key=...)`, model `gemini-3.5-flash-lite`, and the text “Say hello”. The observed response was “Hello! How can I help you today?” The earlier diagnostic, using the same model, reported HTTP 400, INVALID_ARGUMENT and AI_REQUEST_REJECTED on a plain request. Structured generation was skipped. The developer's original diagnostic remains archived in `testing_evidence/gemini-diagnostic-developer-v1beta.json`. No credential value was supplied or recorded.

Initial hypothesis: different SDK defaults or environment values affected the basic request. The installed SDK 3.9.0 source and official documentation show that the Developer API's default is `v1`. The app adapter, diagnostic and integration metadata probe were explicitly selecting `v1beta`. An isolated settings check confirmed the effective model and private key source match the workspace .env, with no outer credential whitespace or relevant process overrides. This confirms a version-selection mismatch, without independently attributing Google's 400 to it. The successful command uses a bare model identifier and the SDK builds its models/ path. The earlier diagnostic failed before its structured configuration was sent.

Correction: pin the app's Developer API to `v1` for both features and the live runner. Keep `gemini-3.5-flash-lite` selected. The diagnostic first uses SDK-default version selection, then optionally runs plain v1 and v1beta requests with matching app options to isolate the API version. Structured output is validated with the production schema. The private .env file, timeout bounds, retry policies, rate limits, output constraints, privacy projection and approvals were retained. The transport still uses a 6500 ms timeout and SDK-generated seven-second server timeout header for app requests, with a separate eight-second application deadline. The diagnostic has no retries.

Agent diagnosis: the SDK-default plain request was blocked with ConnectError before a Google HTTP response. A credential-free TCP probe returned WinError 10013. Explicit stable and legacy comparisons require the normal PowerShell path. The causality of the historical 400 remains pending controlled live verification.


The corrected regression suite passed 186 in 52.35 seconds, with 184 prior cases retained and two new cases for version-only comparison and stopping after authentication failure. The corrected headless Chromium run passed every one of its 10 workflows in 88.34 seconds. The configuration mismatch is corrected. The historical Google rejection remains open until the controlled live comparison returns provider evidence.

## Gemini investigation ended by human decision

The human directed the project to stop Gemini debugging and approved Groq Cloud as the active provider. The historical evidence includes a successful direct greeting and subsequent application-style HTTP 400 INVALID_ARGUMENT. The remaining incompatibility was never attributed to a specific provider setting. This investigation is closed by provider replacement. The previous reports remain available, and both legacy verification commands are retired without network activity.


## Final QA corrections, QA-001 through QA-003

The original final QA evidence identified three issues. QA-001 reopened an existing dialog with the unsaved DOM values still present. QA-002 drew WinAnsi text after CP1252 substitution despite retaining the original in extraction metadata. QA-003 inherited end alignment from the controls' wrapping flex layout. All three locally reproduced findings were corrected and passed the targeted browser retest. The independent PDF extraction and Windows rendering checks also passed. Hosted retesting remains pending. The issue IDs refer to the original QA report.


## Portal redesign verification findings

The browser baseline harness initially expected a retained SQLite file, so it could not start from a clean checkout. The fixture now handles an absent retained database and still verifies that its state remains unchanged. A subsequent visual run exceeded the legitimate login limit by opening a sixth fixture session. The runner now reuses the existing Student context for checkout. Earlier local integration exposed global JavaScript name collisions when the logout script entered the shared shell, and the required historical `ai_assisted` field was missing from the new manual insert. Scoped the auth script to a private function and explicitly set the flag false. The targeted visual retest also identified the 42 px control minimum, corrected to the intended 44 px minimum.


## AI Notice Writing Assistant rejects equivalent clock formatting

**Reported observation.** On release `0ac0738`, the supplied outage instruction produced “The AI response could not be used. Continue manually or regenerate.” No raw hosted response was available.

**Confirmed reproduction.** In the clean baseline checkout, the request passed local privacy/language preparation. A deterministic valid English Groq-shaped JSON reply passed the response schema. It failed the old `validate_suggestion` when formatted as `06:00 AM` and `6:00 PM`, and passed when only those times were returned to `6am` and `6 pm`. The old validator compared digit substrings, so it treated leading zeroes and zero minutes as unsupplied facts. This confirms an application validation defect that produces the reported error. The exact hosted provider reply could not be inspected.

**Correction and inspection.** Match normalized calendar dates, times and ranges, rupee amounts, other digit quantities and supported relative-day cues. Keep comparison by type so the same digits cannot change from an hour or date into a fee. Compare occurrence order of distinct dates and times, and verify the range separately so repetition in a restoration sentence cannot mask a missing end time. The first focused run exposed that exact missing-endpoint case, which is now covered. Test output diagnostics distinguish invalid JSON, duplicate keys, schema, language, numeric facts, unsafe or private output, truncation and provider failures. They omit raw instructions, responses and credentials. Strict Groq structured output and the configured model were retained. A corrective retry shares the existing two-attempt request budget.

**Live evidence.** Both the original bounded provider probe and the corrected local endpoint runner stopped at transport with no HTTP response. The corrected run used the configured `openai/gpt-oss-20b`, one actual outbound attempt, and a disposable SQLite database at `0006_hostel_operations`. Live Groq status is BLOCKED. No hosted failure cause beyond the confirmed local defect is inferred.
