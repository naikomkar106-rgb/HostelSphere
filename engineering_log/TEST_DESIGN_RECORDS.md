# Test Design Records

## Final independent QA audit

Current candidate execution recorded 240 pytest passes in 39.21 seconds, 16 standard Chromium passes in 95.92 seconds, 15 targeted Chromium cases (14 PASS, one UI ISSUE) and a passing cross-device recheck in 6.44 seconds. The audit added canonical two-hostel and two-department fixtures, email session recreation for all five roles, receipt content and permissions, and network recovery checks. The per-case CSV also records separate PDF and layout issues, blocked hosted results, and unexecuted checks. [Final QA evidence](../testing_evidence/final_qa/FINAL_QA_REPORT.md).

## Final UAT execution design

Run the retained regression suite with new isolated cases for five-account migration preservation, authorized scope mapping, canonical labels, academic-year write denial for Admin, planned attendance ranges, daily scope and expiry, safe AI topics, department notice publication and sandbox transactions. Two concurrent payment attempts against one balance exercise SQLite locking. PostgreSQL output is compiled offline and does not demonstrate PostgreSQL contention.

The Chromium harness covers the original workflows with updated interaction contracts, plus QR cross-device checkout and responsive coverage at eight specified viewports. It decodes generated QR images with the locally installed JavaScript decoder and uses independent browser contexts for laptop and mobile. Attendance uses browser geolocation and a synthetic video stream. This evidence cannot establish physical-device camera performance.

The live Groq harness verified manual fallback locally. It reported one transport-blocked preflight and eight provider-dependent skips. The ten previous developer-reported live checks remain separate evidence.

Final execution used `python -B -m pytest tests -q --tb=short --color=no` with a unique temporary base directory (240 passed in 39.31 seconds). `python -B -m testing.browser_workflows` recorded 16 passes in 97.84 seconds with revision 0006. `python -B -m testing.security_review` completed successfully. The migration SQL rendered through `python -B -m alembic upgrade 0005_account_management:0006_hostel_operations --sql`.

## Administrator and onboarding verification design

`tests/test_account_management.py` exercises explicit one-time provisioning, authentication by identifier or case-insensitive email, ambiguous legacy login, account type and warden restrictions, Admin hostel selection and cross-hostel isolation, checkbox activation and password reset/change, bcrypt 72-byte boundaries, duplicate email and ID rejection, captured-session revocation, last-admin protection under contention, audit rows, legacy users and notice FK preservation on SQLite, and PostgreSQL migration SQL compilation. Original automated tests remain unchanged.

`testing/browser_workflows.py` retains the ten original headless Chromium workflows and adds Admin staff creation (including explicit hostel management), warden student registration, registered-student email login, and Admin password reset plus deactivation/reactivation. All fixtures are synthetic. Browser screenshot masks cover account listing and credential inputs. Live PostgreSQL and hosted provisioning require separately approved verification.

Agent execution: the final `python -B -m pytest tests -q --tb=short --color=no` run used a unique workspace-local temporary directory and reported **211 passed in 45.06 seconds**. `python -B -m testing.browser_workflows` reported **14 passed, zero failed and zero skipped in 96.49 seconds** with Playwright 1.66.0. `python -B -m alembic upgrade 0004_attendance_settings:0005_account_management --sql` exited zero against an offline-only PostgreSQL configuration. The previous developer-reported 192 regression, 10 Chromium and 10 live Groq checks retain their separate attribution.

## TD-001 — Configuration and baseline migration

**Status:** Prepared. Human inspection and execution pending. Tests use temporary SQLite files and render PostgreSQL migration SQL offline in memory. No PostgreSQL server is contacted by the suite.

| Requirement | Cases and expected result | Test location |
| --- | --- | --- |
| Configuration defaults and supported database engines | Missing DB configuration in test mode gives SQLite. A PostgreSQL URL normalizes to psycopg. Five malformed, incomplete or unsupported URLs fail validation. | tests/test_config.py |
| Production safeguards | Reject missing or placeholder JWT secret, demo opt-in, invalid codes and PostgreSQL URL without TLS. | tests/test_config.py |
| Migration inventory and SQLite FKs | Apply baseline to an empty temporary DB. Expect six domain tables and Alembic bookkeeping. Assert SQLite foreign keys are active. | tests/test_foundation.py |
| PostgreSQL DDL generation | Compile the initial migration offline. Expect all six domain CREATE TABLE statements. This is a compilation check, not server compatibility proof. | tests/test_config.py |

## TD-002 — Identity, rooms, scope and UTC

| Requirement | Cases and expected result | Test location |
| --- | --- | --- |
| Optional room and student-only allocation | Read a student and staff account with NULL room IDs. Assign a real room to the student after confirmation. Reject staff allocation, nonexistent room, invalid role, missing required scope, duplicate USN and duplicate staff ID, and partial room-type confirmation. | tests/test_foundation.py |
| Canonical scope codes | Reject unknown hostel and unknown department codes independently in application sessions. | tests/test_foundation.py |
| Password storage | Reject plaintext at ORM bind time. Generate test-only bcrypt hashes; seed hashes use independent salts. | tests/test_foundation.py |
| Room boundaries | Capacity 1 passes. Reject 0, negative and fractional capacity, invalid room type and duplicate room number in the same hostel. | tests/test_foundation.py |
| UTC | Write an offset-aware timestamp and read the same instant with UTC awareness. | tests/test_foundation.py |
| Seed repeatability and safety | First opted-in local seed creates all four roles. Repeating with a different supplied password creates zero and preserves hashes and the nullable room relationship. Production seed opt-in is rejected by settings. | tests/test_foundation.py and tests/test_config.py |

## TD-003 — Operational records, amounts and G01–G03

| Requirement | Cases and expected result | Test location |
| --- | --- | --- |
| Reopening and AI approval | Persist a pending request, approved transition and associated audit row. Reject a missing request tuple, reopening without approval, a partial decision, unapproved AI complaint and invalid category. | tests/test_foundation.py |
| Attendance persistence and uniqueness | Store a session and check-in, reject a second check-in through a different method, and reject a session with unrelated event fields. | tests/test_foundation.py |
| Checkout correction | Require reason, preserve the original NULL exit, accept a correction at the inclusive entry-time boundary, and reject a second correction. Earlier-than-entry validation across rows belongs to the future service. | tests/test_foundation.py |
| Annual fee assessment and amount precision | Persist both approved room rates with a NULL room ID after confirmation. Reject duplicate annual assessments, negative and zero values, the one-paise rate mismatch and a fractional value. Verify a later type change leaves the existing rate unchanged. | tests/test_foundation.py |
| Payment history and duplicate prevention | Minimum positive payment of one paise is accepted. Zero and reuse of a simulation reference are rejected. Remaining-balance and concurrency checks belong to future services. | tests/test_foundation.py |
| Notices | Reject publication without approval. Persist and retrieve an approved Kannada notice. | tests/test_foundation.py |

## Deferred service and environment verification

Exercise concurrent last-bed allocation, competing payments, duplicate reopening requests, scoped warden decisions, checkout races and cross-row time ordering after those services exist. Planned invalid cases include out-of-scope actions, mismatched room type or hostel, wrong activity parent kind, overpayment and invalid assessment confirmation. Verify populated role projections and production behavior only with separately authorized environments. No results are recorded here.

## Phase 1 execution results — human-reported

This entry updates the verification status of TD-001 through TD-003 while retaining the original test designs.

| Run | Human-reported result |
| --- | --- |
| Targeted SQLite regression | `test_visit_correction_keeps_source_and_is_unique` PASSED. Exact invocation and elapsed time were not supplied. |
| Full foundation suite | `.\.venv\Scripts\python.exe -m pytest -v` using Python 3.12.10 and Pytest 9.2.0. 48 collected, 48 passed, 0 failed, no warnings reported, 4.97 seconds. |
| Previous foundation suite | 47 passed, 1 failed, 37 warnings, 6.05 seconds. |
| PostgreSQL migration | Offline compilation passed. Live PostgreSQL execution and concurrency verification remain pending. |

- **TD-001:** The full foundation suite passed, including offline PostgreSQL migration compilation. Live PostgreSQL execution remains pending.
- **TD-002:** The full suite passed; individual case timing was not provided.
- **TD-003:** The targeted G02 regression passed independently and the full foundation suite passed. DR-001 is closed on SQLite.

The agent transcribed the reported results without executing tests. Future service concurrency verification remains pending.

## TD-004 — Phase 2 authentication and authorization

**Status:** Prepared, awaiting developer review and execution authorization. Existing foundation results remain separate.

| Requirement | Cases and expected result | Source |
| --- | --- | --- |
| Account types and safe login failures | Sign in with student USN or one of the three staff IDs. Unknown account, wrong password, blank input, wrong identifier kind and configured inactive ID fail generically. Invalid payload and media type do not reflect submitted credentials. | tests/test_auth_http.py |
| Password boundary | Accept exactly 72 UTF-8 bytes for ASCII and multibyte inputs. Reject 73 bytes with the same prefix, without truncation. | tests/test_auth_http.py |
| JWT integrity and lifetime | Issue an eight-hour token with no role/scope claims. Reject missing, expired, tampered and malformed tokens or claims. Reject a different incarnation of the same account ID. Resolve role changes from the database and reject a previously issued cookie for an inactive ID. | tests/test_auth_security.py and tests/test_auth_http.py |
| Cookie and write protection | Check local HttpOnly, SameSite and expiry attributes. Simulate the production Secure flag without connecting to PostgreSQL. Deny missing or wrong origin, missing/invalid CSRF and CSRF from another session. Accept a same-origin write with valid proof. Logout clears the cookie. | tests/test_auth_http.py |
| Scope and protected views | Unallocated student can sign in. Unauthenticated users redirect to login; wrong role denied. Own student, assigned warden hostel, principal campus read-only and HOD department read-only cases include cross-scope and write denial boundaries. | tests/test_auth_http.py and tests/test_auth_security.py |
| Throttle boundary and contention | Fifth attempt is admitted, sixth returns 429 and Retry-After. Test clock expiration, store cap and ten simultaneous reservations yielding five accepted. | tests/test_auth_http.py and tests/test_auth_security.py |

Future verification should use a developer-approved dependency install and disposable SQLite fixtures. A production HTTPS cookie/proxy inspection and cross-worker throttling review remain pending. No results have been recorded for these Phase 2 cases.

## TD-004 addendum — account status, expiry and limiter boundaries

**Status:** Prepared, not executed.

| Area | Prepared verification |
| --- | --- |
| Persisted inactivity | Sign in and prove the cookie works, change only is_active to false, then expect denial with the same still-valid JWT and with a fresh login attempt. |
| Additive migration | Upgrade a disposable baseline database containing all four roles and a student-to-room and confirmation relationship. Compare original rows and references, verify foreign keys, and expect all existing accounts to default to active. |
| New account defaults | Verify a legacy-column insert gets the database default, an ORM insert gets the ORM default, and a direct NULL fails. |
| PostgreSQL scope | Compile only the follow-up revision offline and check for a default-true non-null Boolean addition, without connecting to PostgreSQL. |
| JWT expiry | Freeze PyJWT's clock one millisecond before expiration, exactly at expiration, and one millisecond after. Expect HTTP 200, 401, 401 for the same login-issued token. |
| Default-window throttle | Admit five attempts, deny the sixth at 59.999 seconds, and admit the same source IP at 60 seconds. Existing concurrent assertions admit five of ten reservations within a process. |

See [test_auth_http.py](../tests/test_auth_http.py), [test_auth_security.py](../tests/test_auth_security.py) and [test_account_status_migration.py](../tests/test_account_status_migration.py). The policy for token use after reactivation remains open.

## TD-004 execution results — developer-reported

The developer reported running .\.venv\Scripts\python.exe -m pytest -v with Python 3.12.10 and Pytest 9.2.0: 90 collected, 90 passed, 0 failed, no warnings reported, 17.67 seconds. This includes all 48 original foundation tests and 42 additional authentication and migration tests. The agent did not rerun the suite.

The persisted inactive-account regression, exact JWT expiry boundary, default-window rate limit, and additive account-status migration cases are verified by that report. These cases close previously identified coverage and specification gaps. No earlier runtime failure is attributed to them. The agent separately verified the local migration against an integrity-checked SQLite backup and recorded the results in [INSPECTION_RECORDS.md](INSPECTION_RECORDS.md). An offline PostgreSQL compilation case is part of the reported suite; live PostgreSQL execution and database concurrency verification remain separate.

## TD-004 addendum — homepage navigation regression

**Status:** Prepared, not executed. See [test_auth_http.py](../tests/test_auth_http.py). The tests use the isolated authentication fixture and follow redirects, asserting exactly one hop, a 303, the expected Location, a no-store header and a final HTTP 200.

| Case | Setup | Expected path |
| --- | --- | --- |
| Anonymous | No authentication cookie | GET / → /login |
| Invalid session | Supply a malformed authentication cookie | GET / → /login |
| Authenticated | Sign in successfully using the test fixture | GET / → /home |
| Expired session | Sign in, prove the cookie works with /me, then freeze PyJWT's clock at the token's exact expiration while retaining the same cookie | GET / → /login |

The developer-reported baseline 404 motivated these cases. No post-correction browser or automated result was supplied.

## TD-004 execution addendum — homepage regression

**Status:** Developer-reported automated verification passed. The developer reported running the complete regression suite under Python 3.12.10 and Pytest 9.2.0. All 94 tests passed, zero failed, no warnings were reported, and the run took 19.72 seconds. The result includes the previous 90 cases and all four homepage redirect cases. The exact invocation for this run was not supplied.

The four cases verified one redirect and the final page for no cookie, a malformed cookie, a valid session and a session at its expiration boundary. Browser verification of the corrected root URL remains pending. DR-002 is closed for automated regression. The previous test results remain part of the historical record.

## TD-005 — Phase 3.1 room-management verification design

**Status:** Prepared, not executed. The existing 94-pass suite is historical developer evidence. The additional signed-out root browser check was also developer-performed and passed. The new room cases use disposable fixtures only. See [test_room_management.py](../tests/test_room_management.py).

| Area | Prepared cases and expected result |
| --- | --- |
| Scope and CSRF | Anonymous listing denied; write without CSRF denied; student, principal and HOD cannot use warden routes; foreign hostel rooms and students are hidden; an unallocated student sees room:null. |
| Room validation | Zero, negative, fractional, Boolean, string and out-of-range capacities fail. Invalid type and blank number fail. A capacity-one room starts empty. Duplicate within the same hostel conflicts while the same number in another hostel is allowed. |
| Suggestions | Preferred type and available beds rank ahead of the room-number tie-break. An existing type confirmation constrains results. Full and foreign rooms are excluded, empty results are valid, signed pagination rejects cross-listing reuse, and suggestions never allocate. |
| Confirmation, occupancy and transfer | Reject unconfirmed type, different hostel, mismatched type, full destination, capacity reduction below occupancy and occupied-room type edit. Verify same-room retry consumes no extra bed, transfer updates both room counts, a failed transfer preserves occupancy, and student view exposes no individual occupant details. |
| Contention | Coordinate two independent SQLite transactions attempting the last bed. Expect one committed allocation, one ROOM_FULL result and exactly one allocated student. Port the same assertion to an authorized PostgreSQL fixture before claiming cross-engine runtime verification. |

## TD-005 developer-review follow-up — proposed checks

The Phase 3.1 cases remain unexecuted. Proposed additions are mixed room labels spanning multiple cursor pages after the sorting policy is approved; persistent occupancy and confirmation snapshots around the final bed and same-room retries; a warden PUT targeting a student from another hostel; preservation of a posted INR 70,000 assessment across a confirmed transfer to an attached room and across a failed transfer; and controlled lock overlap on separate connections. Confirm one committed occupant, a rejected or temporarily unavailable second writer, and no partial loser state. Live PostgreSQL requires separate verification.

## TD-005 addendum — natural sorting and strengthened room coverage

**Status:** Prepared, not executed. See [test_room_management.py](../tests/test_room_management.py).

| Case | Expected verification |
| --- | --- |
| Mixed labels across pages | Room listings and suggestions both yield 1, 2, 10, A02, A2, a2, A10 on tied preference and available beds. Check equivalent keys and page boundaries. The prior ranking case retains coverage for preference and availability priority. |
| Capacity and idempotency | Populate the sole remaining bed, reject the next request, retry the committed student and compare stored allocation, confirmation, occupancy and capacity. |
| Controlled contention | Hold SQLite's first write lock, force a separate connection to attempt BEGIN IMMEDIATE with zero busy timeout, and observe SQLITE_BUSY. Release the first after contention is observed. Expect the winner to commit, the loser to return ROOM_FULL after a retry, and the loser's stored allocation and confirmation fields to match the starting state. |
| Cross-type transfer | A posted non-attached assessment of INR 70,000 retains its entire row after a confirmed attached transfer and after rejection of a subsequent full-room transfer. No new ledger row is expected. |
| Foreign student PUT | A signed-in, CSRF-authorized warden targets a foreign-hostel student directly. Expect a scoped 404, unchanged target fields and unchanged room occupancy. |

SQLite and live PostgreSQL results are pending. These entries correct coverage gaps and do not record runtime defects.

## TD-005 addendum — fixed floor layout and warden configuration

**Status:** Prepared, not executed. Existing 94-pass results remain historical evidence. See [test_room_management.py](../tests/test_room_management.py).

| Case | Expected verification |
| --- | --- |
| Empty hostel and view access | Unauthenticated access redirects to login; a student is denied; an authorized warden sees exactly four tabs with 18 cards each and a landing-page link. Rendering all 72 virtual positions does not create database rows. |
| Labels and sharing bounds | Accept G, F, S and T at valid positions including 1 and 18. Reject invalid prefix, lowercase, leading zero, 0 and 19. Accept sharing 1, 2, 3, reject 0 and 4, and verify independent attached/non-attached configurations. |
| Complete and partial configuration | Create all 72 canonical rows on a disposable fixture; confirm complete ordered listing, mixed settings, duplicate rejection and fixed identifiers. Partial listing and suggestions must follow G9, G10, G18, F1, S1, T1 ordering across cursor pages. |
| Allocation boundaries and existing rooms | Reject missing or out-of-scope room IDs, ineligible legacy rows and full rooms. Read an existing legacy allocation without converting it; transfer out safely. Retain foreign-student, CSRF, same-room retry and last-bed regressions. |
| Configuration versus allocation | Hold SQLite's write lock on a separate connection and observe contention with both orderings. If reduction commits first, reject allocation at capacity. If allocation commits first, reject a reduction below occupancy. Preserve the earlier two-allocation contention case. |
| Fee history | Verify unchanged assessment after a sharing-capacity edit, a successful cross-type transfer and a rejected transfer. |

Browser checks to prepare at the verification gate: floor keyboard navigation, save and edit, status counts, empty suggestions, explicit allocation confirmation, validation messages, and refresh. PostgreSQL execution and concurrency remain separate verification items.

## TD-005 addendum — student USN selection

Developer-reported pre-correction baseline: 112 passed, 0 failed, no warnings reported, in 30.94 seconds. The exact command was not provided.

Prepared but unexecuted cases cover successful selection with a hyphenated USN, current allocation status, preference, read-only suggestions, explicit confirmation and CSRF, malformed USNs, identical no-match results for unknown, inactive, staff and foreign-hostel subjects, and rejection of a direct numeric-ID attempt for an inactive student. A browser recheck should use the previously rejected demo USN after approval. The name requirement is pending an approved data source.

## TD-006 — User name migration

Prepared a disposable 0002 → 0003 migration test comparing prior row fields and foreign-key integrity, verifying the exact four synthetic names and NULL for an unrelated account. The approved backlog remains unapplied to the real database.

## TD-007 — Complaints

Prepared cases for valid and invalid fields and length bounds, CSRF, owner and foreign-hostel access, Principal/HOD direct-route denial, filters, stale/illegal transitions, repeated reopening and ordered request/decision audit history. The AI verification feature is deferred; runtime checks for future proof handling and contention remain separate.

## TD-008 — Visitors

Prepared cases for scoped USN selection with a stored host name and room, valid/invalid contacts, CSRF, active/history search, cross-hostel denial, ordinary and duplicate checkout, earlier-than-entry validation, and correction persistence without rewriting original entry/exit fields.

All six new test functions are unexecuted. The developer's 118-pass baseline applies to the prior work, including automated USN regression. Duration, warnings and browser confirmation of that correction were not supplied.


## Developer baseline and Attendance Management test design

The developer reported **124 automated tests passed** for the existing application, including the previous name, complaint and visitor batch. The report supplied neither execution duration nor warning count. Complaint and visitor browser verification remains pending.

| Prepared attendance cases | Boundary or observable outcome |
| --- | --- |
| Session start, persistence and manual close | Verify 15-minute duration, 100-metre radius, inactive session errors, missing/invalid center handling, scoped close, and retrieval by a fresh service instance. |
| QR expiration | Accept one millisecond before expiry. Reject at and one millisecond after expiry. Reject a tampered token. |
| Session expiration | Accept a valid supervised password one millisecond before session expiry. Reject at and one millisecond after expiry even with the same credentials. |
| Haversine and radius | Check the distance calculation, then isolate the comparison at 99.999, 100 and 100.001 metres to cover the exact boundary. Reject out-of-range coordinates. |
| Password, identity and duplicate control | Reject invalid password, cross-hostel student or session and student attempts to use the warden route. Check that a successful password record blocks QR attendance for the same student and session. |
| Corrections and projections | Verify current present/absent totals, compare the original record before and after corrections, inspect both correction rows, reject repeat/foreign corrections, and verify Principal/HOD/student read scope. |
| Same-student concurrent submissions | Synchronize the start of independent SQLite operations. Require one accepted result, one duplicate response and a single persisted row. This case covers simultaneous starts without instrumenting lock acquisition. |
| HTTP and CSRF | Cover signed-out page access, role controls, malformed coordinates, CSRF omission, valid authorized QR submission and omission of student coordinates from history. |

The 14 cases were counted from `tests/test_attendance.py` source. The QR image renderer is stubbed in the prepared tests. Verify real QR generation, camera/geolocation permission scenarios, restart behavior and live PostgreSQL concurrency separately. Pytest was not invoked during this task.


## Attendance — developer regression report

The developer reported **138 automated tests passed**, including the 14 prepared attendance cases and the preceding baseline. Execution duration and warning count were not provided. Camera, GPS and live PostgreSQL verification remain pending. The agent separately verified the live local SQLite schema migration.

## Fee Management — prepared test design

Six cases are present in `tests/test_fee_notice.py` after parameter expansion. Three sharing-capacity cases cover both fixed bathroom rates, an assessment for an unallocated student, duplicate assessment, unconfirmed type, cross-hostel denial and preservation of the posted amount after transfer. The remaining cases cover zero and negative amounts, fractional and Boolean values, excessive and exact-outstanding amounts, QR training payload, partial/full payments, expiry and retry at the exact boundary, conflicting references, simultaneous overpayment attempts using independent sessions, and server-side CSRF, roster search, status and totals. The concurrency case starts both threads at a barrier after both intents are issued. It requires one recorded payment and one overpayment rejection.

## Notice Management — prepared test design

Six cases are present after parameter expansion. Four cover English, Hindi, Marathi and Kannada and plain-text preservation. Two HTTP workflows cover unsupported language and invalid inputs, draft invisibility, edit and stale approval digest, role and hostel checks, explicit approval, immutability, idempotent withdrawal, preserved audit fields and scoped Principal/HOD reads. Synthetic fixtures loosen the test-instance login limit to switch roles from one IP while keeping authentication and CSRF enabled.

The new cases were counted and parsed from source. They were not executed. Browser and live PostgreSQL exercises require separate evidence.

## Fee and notice regression evidence

The developer reported **150 automated tests passed**. The report provides neither duration nor warning count. Fee Management and Notice Management are automated regression-verified from the developer report. Browser verification for each remains pending.

## Shared Gemini and AI Complaint Assistant — prepared test design

Prepared strict successful and rejected structured responses, with checks for category, priority, malformed JSON, duplicate or unexpected fields, markup and numeric identifiers. Provider simulations cover missing key, timeout, quota, unavailable model, temporary network failures, a successful retry and account throttling. Deterministic receipt tests cover wrong actor, wrong purpose and language, and the exact expiry boundary. HTTP workflows cover role, authentication, CSRF, hostel scope, sanitized concept projection, prompt override attempts, manual fallback and explicit human actions. The student and warden scenarios inspect rows before approval and assert the complaint remains absent or unresolved, respectively. The solution scenario also checks changed content and a stale case snapshot.

## AI Notice Generator — prepared test design

Check four supported languages, rejection of unsupported input and a response with a mismatched body script, no row after generation, persistence as an unapproved draft, cross-hostel receipt rejection, separate digest-bound publication, stale digest denial, and manual saving with provider disabled.

A source-level inventory expands the parameterized tests in `tests/test_gemini_features.py` to 23 prepared cases. Mock transports replace the network and require no real key. The current task did not invoke pytest. Coverage of the SDK adapter against a live provider, visual interaction, real multilingual generation and cross-worker limits remains pending.

## Playwright and live Gemini verification

Nine end-to-end workflows were prepared for authentication, room configuration and allocation, name search, complaints, visitors, attendance, fees, notices and browser-context security. They were skipped before browser launch. The attendance case uses actual token rotation, token text entry, simulated browser geolocation and supervised password fallback. Physical camera scanning and real device positions require separate checks. The live Gemini model probe was blocked and all three live generation workflows were skipped. Manual fallback passed in isolated HTTP verification. The existing regression suite independently passed 173 cases in 29.98 seconds.

## Scoped student search and dashboard verification

Three new pytest cases cover exact USN compatibility, Unicode and partial names, scoped active matches, multiple results, invalid/empty/no-match cases, unauthorized search, unauthenticated dashboard access, invalid academic years, null room allocation and empty figures, cross-hostel aggregate isolation, department scope, paid and unpaid balances, notice visibility and effective attendance/visitor corrections. The existing 173 cases remained in the suite. Actual result: 176 passed in 31.17 seconds.

The updated browser suite checks canonical authenticated navigation, all four dashboard views, role-specific controls, academic-year refresh, empty states and mobile width, alongside the existing workflows. Actual headless Chromium result: 10 passed in 81.77 seconds, 0 failed, 0 skipped. See the [verification report](../testing_evidence/REPORT.md).

## Gemini SDK diagnostic regression cases

Eight new offline cases passed in the targeted run. Six verify classification and redaction for HTTP 400 INVALID_ARGUMENT, 404 NOT_FOUND, invalid-key 400, 401 UNAUTHENTICATED, 403 PERMISSION_DENIED and 429 RESOURCE_EXHAUSTED. One uses the installed SDK and mocked HTTP transport to compare the plain and structured request URI, JSON schema, dedicated instructions, lack of tools and local validation. One verifies environment model precedence over a synthetic .env. The standalone integration probe was separately blocked by Windows socket policy.

The complete suite passed 184 in 41.84 seconds, with all 10 headless browser workflows passing in 85.91 seconds. Actual provider responses remain pending because the direct diagnostic was denied outbound socket access.

## Groq cutover verification

The provider-specific mocked suite now checks Groq wire format, the strict response schema, empty/refused/truncated/tool-call responses, transport classification, preflight stop behavior, configured model precedence and optional credentials. The full mocked live harness checks protected complaint/solution actions and all four notice languages, including separate publish approval. Health tests verify both the normal readiness response and a generic database error response outside the JSON catalogue. Full outcome: 192 pytest passes in 45.78 seconds, and 10 Chromium workflows passed in 84.41 seconds. The direct live runner exercised the manual fallback and skipped nine Groq calls with no key configured. Live provider quality and quota remain unverified.


## Final QA correction regression design and execution

- Admin edit cancellation covers all editable fields, Cancel, Escape, Close, a different selected account, an intervening database change and successful save. DB reads confirm the discarded edits were never persisted.
- Receipt tests cover shaped English, Hindi, Marathi and Kannada bytes, independent Xpdf text extraction, and rejection of an unsupported glyph. The browser case checks transaction data, authorization and idempotency. Windows PDF rasterization was visually inspected for the three Indic fixtures.
- Warden quick actions check seven equal-height controls, touch sizing, wrapping and overflow at 320, 375, 390, 430, 768 and 1440 px. The narrow and desktop layouts were visually reviewed.

Actual local results were 9 passing focused PDF tests, 3 passing targeted browser cases, 4 passing affected workflows and 249 passing full regression tests. Browser and audit run groups overlap in functionality and are reported separately.


## Professional portal verification design

Verify that retired attendance correction and password routes reject authorized writes and that historical rows remain available and scoped. Verify manual complaint lifecycle, final resolution, route retirement, old audit preservation and hosted identity display boundaries. Exercise the single notice input with retained consequences, privacy gates, language, manual fallback, preview, replacement confirmation, regeneration and explicit publication. Compare paired synthetic browser screenshots across the five roles and requested widths. Verify password touch targets, existing Admin dialog cancel, a real decodable simulator QR with two contexts, receipts and ledger idempotency.


## Notice outage regression cases

The 71-test focused run passed in 17.20 seconds. It covers all eight supplied instructions, Unicode digits, moved or invented dates and years, changed amounts, altered times, missing end times, swapped endpoints, wrong language, malformed JSON, duplicate fields, schema and provider rejections, private content, XSS-like text, quota, timeout and sanitized logs. Two actual isolated Chromium workflows passed. The AI browser workflow mocks only the transport and exercises the real notice route, validator, signed draft, preview, explicit confirmation and draft publication. The manual workflow exercised drafting, visibility, publication and withdrawal on synthetic records.
