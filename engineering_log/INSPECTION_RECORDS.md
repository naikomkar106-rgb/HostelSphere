# Inspection Records

## Final QA inspection

The targeted audit reproduced three application issues: Admin Cancel retains the unsaved name when reopening, the PDF visible text substitutes question marks for a Devanagari name while accessible text preserves it, and Warden mobile quick actions bottom-align unevenly when a label wraps. The correction backlog records steps, evidence and source locations. QA changes were confined to test harness and evidence; no product fixes were applied. [Defect backlog](../testing_evidence/final_qa/DEFECT_REPORT.md).

## Final UAT static and rendered inspection

- Payment writes check authenticated ownership and session version, lock the order and assessment, and retain the ledger's unique reference. Failed, cancelled and expired orders have no payment link. A valid pending order survives reloading the checkout. The QR uses the configured origin and an unpredictable reference with no personal or authentication information. One browser run identified the Pay Now readiness race. The DOM now disables checkout controls until they are wired.
- Attendance checks scheduled opening and cutoff against UTC in the backend. Presence comes from effective records after corrections. Active or future sessions mark eligible non-present students as pending. A date without sessions is unrecorded. The scope of historical summaries is the current authorized active roster.
- Only a native assigned warden can write the active year. A fresh hostel defaults to the academic year beginning in June. The daily scheduling form uses a range on one IST date.
- Account search is server-side and bounded. Password reset validates the authenticated admin's password separately from a target account's new password. Status changes require an explicit browser confirmation.
- The first browser run identified two stale assertions after visible copy changed. Exact navigation selectors and the year-range heading assertion were updated. No authorization or business assertion was bypassed.
- Visual inspection used masked 320-pixel warden and mobile checkout screenshots and a wider checkout screenshot. The shared accessibility rules reserve states for navigation, reduced motion, keyboard focus and order results. Physical-device acceptance is still open.
- Demo receipts use a built-in PDF font. Unicode is retained as accessible text, but some non-Latin names may render with replacement marks. The authenticated checkout keeps the original name visible.
- The vendored jsQR decoder and license were verified by upstream Git blob hashes. Live Groq preflight stopped at transport failure. Manual fallback passed.

## Administrator and onboarding — static inspection

- Inspected `app/routers/accounts.py`, `app/routers/auth_dependencies.py`, `app/repositories/accounts.py` and the domain actor checks. Admin operations preserve origin and CSRF checks, use exact allowlisted hostel scope and record the authenticated administrator. A warden cannot use Admin endpoints or register staff.
- Inspected `app/services/account_management.py` and `app/repositories/account_management.py`. Bootstrap and account updates are transactional. Scope changes are rejected if allocations or linked records exist. Password, activation, identifier, role or scope changes invalidate account sessions. The last-admin count is checked while changes are serialized.
- Inspected `migrations/versions/0005_account_management.py` and `migrations/env.py`. Legacy users are compatible with default NULL email and version zero. The SQLite rebuild preserves rows and checks FK integrity before commit. PostgreSQL SQL compiles offline. Live PostgreSQL application, lock behavior and concurrent rollout are pending human release verification.
- Implementation choices include lowercase ASCII contact storage, legacy ID-compatible login with generic rejection of ambiguous matches, an audit table with no contact/credential values, no destructive downgrade, and operator-only first bootstrap followed by authorized role promotion. Historic accounts remain addressable by their original IDs.
- An initial automated test run exposed test-fixture issues (rate-limit source and a naïve test timestamp). The test corrections preserve production authorization and validation. The initial Bandit warnings concerned the success response key, which was replaced by conventional empty HTTP 204 responses. No scanner suppressions were added.
- The final Bandit run completed with no findings, reported 63 files and 4,822 lines, and skipped no tests or exclusions. An isolated Alembic check found no schema drift. `/healthz` returned 200 at the expected revision and 503 with the older revision marker. The retained database digest was unchanged.

## Design inspection — six-table database specification

**Scope:** [DATA_MODEL_SPEC.md](../docs/DATA_MODEL_SPEC.md), including DB01–DB12 and the additional human finding. This was a document inspection.

### Human-identified edge case

A student can register before receiving a room. Wardens, HODs and the Principal do not require room allocations. The approved relationship is nullable users.room_id with default NULL, a foreign key to rooms.id, and a student-only check for non-NULL values.

### Agent inspection

| Check | Observation |
| --- | --- |
| Original design | The nine-table draft called the field current_room_id under user_accounts. It was a nullable FK to rooms.id, restricted to students, with NULL meaning unallocated. The shared field conventions specified NULL as the default for optional fields, and the diagram already showed zero or one room per account. The finding confirms an existing behavior. No prior defect was identified. |
| Revised design | The approved users.room_id naming makes the NULL default and student-only check explicit. The ER diagram retains zero or one room per user and zero or more users per room, with student-only occupancy and capacity documented in prose. |
| Model scope | The specification retains the six approved tables. Validated codes replace the hostel, department and warden assignment tables. |
| Concurrency and event shapes | The design specifies PostgreSQL row locking and SQLite immediate write transactions for allocation and payments. The activity matrix separates session, attendance, correction and visitor fields. These mechanisms were inspected in the document only. |
| Planned coverage | Test omitted or NULL room IDs for students, NULL room IDs for staff, staff rejection with valid non-NULL room IDs, nonexistent FK targets, valid student allocation, hostel mismatch and capacity exhaustion. Include concurrency and event-shape tests on both engines. |

### Pending human verification

Review the revised fields, optional relationship, transaction design, event checks and the remaining technical ambiguities. The human approval of DB01–DB12 and the human-identified room edge case are recorded in [PROMPT_RECORDS.md](PROMPT_RECORDS.md). A human verification result for this revised document is not recorded. No database or concurrency tests were executed.

## API and architecture design inspection

**Agent inspection:** Compared the approved project requirements, data model, revised API catalogue and engineering records. This was a document inspection.

- Counted 38 distinct method-and-path pairs across the approved modules. A student reopening request needs a separate authorized action from the warden's complaint status change. The visitor checkout contract reuses its existing route for scoped corrections.
- Confirmed the documented nullable student-only room FK, role and scope checks, cookie JWT lifetime, CSRF, login and Gemini rate limiting, simulated payment labels, and manual AI fallback.
- Found a persistence gap for pending complaint reopening and its disposition. The current complaint schema stores lifecycle and resolution metadata.
- Found a persistence gap for durable visitor correction actor and reason. The visit row can store the corrected exit time. Trusted assessment room-type selection before allocation also needs clarification.
- Confirmed three proposed ADRs and a design review covering SQLite, Supabase PostgreSQL and Render readiness. Runtime behavior, migration execution and deployment readiness were not verified.

**Pending human verification:** Review the proposed ADRs, revised API and route-count deviation. Approve six-table persistence choices and confirm remaining technical details before implementation. No human inspection result for this revision, debugging incident, test result or deployment result is recorded.

## Final design inspection — G01–G03 reconciliation

**Human approval evidence:** The final design request approves G01–G03, three ADRs, six tables and 38 API endpoints. See [PROMPT_RECORDS.md](PROMPT_RECORDS.md).

| Prior finding | Agent verification of revised documents |
| --- | --- |
| G01 — Complaint reopening persistence | The complaint fields represent pending and decided states. Owner-only request, scoped warden decision and approval-only transition are defined. The same transaction records audit events in HostelActivity. |
| G02 — Missing checkout evidence | A linked correction keeps the original visit and stores actor, mandatory reason, correction time and effective exit. Ordinary checkout and correction serialize on the same visit. |
| G03 — Rate selection before allocation | Preference and warden confirmation are distinct from the nullable room FK. Assessment uses a confirmed type, snapshots the approved amount, and subsequent allocation must match the current confirmed type without changing posted assessments. |
| Baselines and ADRs | Six table specifications and 38 distinct method-and-path pairs are retained. All three ADRs show Accepted per the human approval. |

**Remaining technical limitations:** Configure and verify phase-level operating details such as audit retention, geofence and password verification, rate limits, CSRF mechanics, academic-year boundaries and production settings. Validated scope codes depend on consistent allowlist enforcement. Verify constraints and concurrency on both database engines after implementation.

**Verification boundary:** These are agent document findings. No human runtime verification, test results, debugging incidents or deployment results were recorded. Phase 1 remains on hold.

## Phase 1 foundation — static inspection

**Scope and evidence.** The human authorized Phase 1 source generation in the exact prompt recorded before writing code. Compared the approved six-table specification, G01–G03, API design and accepted ADRs against the actual Python and migration text. A read-only source comparison found six model tables, the expected columns in both representations, matching nullability in the frozen revision, and 74 matching named CHECK expressions. Reviewed FK targets, uniqueness, indexes, configuration and test inputs. The prepared suite contains 21 test functions, several parameterized. No Python application code, migration, dependency installation, seed, test or scan was run.

| Inspection area | Agent finding |
| --- | --- |
| Optional room and role constraints | users.room_id is nullable, references rooms.id, and must be NULL for staff. A populated room requires a confirmed type. Cross-row matching of type, hostel, confirmer role and capacity remains a future transactional service check. |
| G01–G03 | Reopening fields, additional activity row kinds, correction actor/reason/time and independent room-type preference/confirmation are present. Fee amounts are integer paise. Row constraints cover shape, uniqueness and approved fee rates. Cross-row authority, audit writes, time ordering and payment balance are future service responsibilities. |
| Database baseline | The frozen Alembic revision creates only the six application tables. Alembic bookkeeping is framework metadata. The engine enables SQLite FKs on connect. PostgreSQL is configured as READ COMMITTED. No schema is created at import or startup. |
| Configuration and credential safety | Production requires PostgreSQL TLS, explicit scope code lists and a JWT secret. Gemini is optional and unused until its approved implementation phase. URL validation sanitizes parsing failures. ORM bcrypt validation and database shape checks reject ordinary plaintext values. Seed hashes are generated from hidden input using independent salts. |
| Layering | The entry point configures the session factory. Router, service and repository packages are scaffolds. No functional routes, external Gemini calls or application workflows were introduced. |
| Test scope | Specification-derived cases cover positive, boundary and invalid cases. Runtime compatibility, dependency resolution, migration execution, PostgreSQL behavior and concurrency are unverified. |

### Implementation decisions and reasons

- Use Python 3.11/3.12 and synchronous sessions because the foundation has no asynchronous persistence requirement.
- Store aware UTC at the ORM boundary and naive UTC in both database engines. Reject naive application timestamps to prevent ambiguous storage.
- Use a frozen migration and named checks so future model edits cannot change baseline DDL. Its downgrade is restricted to an empty schema to avoid accidental data loss.
- Validate membership in configured allowlists during ordinary ORM flushes and use portable null, length and row-shape checks in the database. Bulk SQL and maintenance paths can bypass application membership checks and must use equivalent validation. Production scope configuration is explicit.
- Restrict demo seeding to opted-in local SQLite. Take a development-only operator password through hidden input, use bcrypt cost 12, seed four synthetic role accounts, and preserve existing hashes and assignments on repeats. The sample student is unallocated.
- Require PostgreSQL TLS and a high-entropy operator-managed JWT secret for production configuration. The minimum length check cannot establish entropy. Actual JWT issuance, CSRF, role enforcement and service transactions belong to later approved phases.
- Prepare tests with temporary SQLite files and PostgreSQL DDL rendered offline. Live PostgreSQL compatibility must be verified separately with authorization.

### Deviations and potential security issues

No application table or approved API scope change was identified. The stricter local-only seed and empty-schema downgrade are operational choices for review. Production role checks, geofence and verifier security, password policy, scoped logs, transactional capacity checks and overpayment prevention are not implemented in Phase 1. Do not expose this foundation as a production application. Source-level checks cannot establish that a bcrypt-looking value was generated correctly through an uncontrolled maintenance path.

**Pending human verification:** Inspect the generated code, inspect the migration and confirm dependency selection, environment settings and operational choices before authorizing any execution. No human verification result, tests, debugging incident, database migration outcome or deployment result is recorded.

## Local virtual environment creation and verification

The human authorized creation of `.venv` using the verified Python 3.12.10 interpreter. The target did not exist before creation.

```powershell
& 'C:\Users\OMKAR\AppData\Local\Programs\Python\Python312\python.exe' -m venv --without-pip .venv
& 'C:\Users\OMKAR\OneDrive\Desktop\AISD project\.venv\Scripts\python.exe' -I -B -c 'import sys; print(sys.version.split()[0]); print(sys.executable); print(sys.prefix != sys.base_prefix)'
```

Creation exited with code 0. The verification command used the resolved absolute path to the executable shown below and exited with code 0.

```text
3.12.10
C:\Users\OMKAR\OneDrive\Desktop\AISD project\.venv\Scripts\python.exe
True
```

The final value confirms that the interpreter is running with a virtual environment prefix. The `--without-pip` option omitted pip bootstrapping. No project dependencies were installed, and no application code, migrations or tests were executed.

## Phase 1 dependency installation attempt

The human authorized dependency installation only in the existing project virtual environment. The first attempt found no pip. After reporting that error, the agent bootstrapped pip locally with ensurepip and retried the unchanged requirements. The retry could not reach the package index due to WinError 10013. The final resolution error follows those connection failures and is not evidence of a version conflict. Requirements were not changed.

### Command 1

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Exit code: 1

```text
C:\Users\OMKAR\OneDrive\Desktop\AISD project\.venv\Scripts\python.exe: No module named pip
```

### Command 2

```powershell
.\.venv\Scripts\python.exe -m ensurepip --upgrade
```

Exit code: 0

```text
Looking in links: c:\Users\OMKAR\AppData\Local\Temp\tmpsve4p7o4
Processing c:\users\omkar\appdata\local\temp\tmpsve4p7o4\pip-25.0.1-py3-none-any.whl
Installing collected packages: pip
Successfully installed pip-25.0.1
```

### Command 3

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Exit code: 1

```text
WARNING: Retrying (Retry(total=4, connect=None, read=None, redirect=None, status=None)) after connection broken by 'NewConnectionError('<pip._vendor.urllib3.connection.HTTPSConnection object at 0x00000207BEE40470>: Failed to establish a new connection: [WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions')': /simple/fastapi/
WARNING: Retrying (Retry(total=3, connect=None, read=None, redirect=None, status=None)) after connection broken by 'NewConnectionError('<pip._vendor.urllib3.connection.HTTPSConnection object at 0x00000207BEEF6BD0>: Failed to establish a new connection: [WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions')': /simple/fastapi/
WARNING: Retrying (Retry(total=2, connect=None, read=None, redirect=None, status=None)) after connection broken by 'NewConnectionError('<pip._vendor.urllib3.connection.HTTPSConnection object at 0x00000207BF10A090>: Failed to establish a new connection: [WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions')': /simple/fastapi/
WARNING: Retrying (Retry(total=1, connect=None, read=None, redirect=None, status=None)) after connection broken by 'NewConnectionError('<pip._vendor.urllib3.connection.HTTPSConnection object at 0x00000207BF10A2A0>: Failed to establish a new connection: [WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions')': /simple/fastapi/
WARNING: Retrying (Retry(total=0, connect=None, read=None, redirect=None, status=None)) after connection broken by 'NewConnectionError('<pip._vendor.urllib3.connection.HTTPSConnection object at 0x00000207BF10A4B0>: Failed to establish a new connection: [WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions')': /simple/fastapi/
ERROR: Could not find a version that satisfies the requirement fastapi<1,>=0.115 (from versions: none)
ERROR: No matching distribution found for fastapi<1,>=0.115
```

### Command 4

```powershell
.\.venv\Scripts\python.exe -m pip list --format=columns --disable-pip-version-check
```

Exit code: 0

```text
Package Version
------- -------
pip     25.0.1
```

### Command 5

```powershell
.\.venv\Scripts\python.exe -m pip check
```

Exit code: 0

```text
No broken requirements found.
```

### Command 6

```powershell
.\.venv\Scripts\python.exe -m pip cache list
```

Exit code: 0

```text
Cache contents:

 - autograd_gamma-0.5.0-py3-none-any.whl (4.1 kB)
```

The success of pip check only covers installed packages. Only pip 25.0.1 was installed. The wheel cache did not provide the required packages. Dependency compatibility is unverified. No application code, migrations, seeding or tests executed.

## Manual dependency installation follow-up

The human reported successful manual PowerShell installation into the project virtual environment and a successful pip check after the earlier restricted-environment failure. The manual transcript, exact command arguments, exit codes and package versions were not supplied for this follow-up. The manual result is attributed to the human.

The agent independently ran `.\.venv\Scripts\python.exe -m pip check` against the current environment. Actual exit code: 0. Actual output:

```text
No broken requirements found.
```

The human supplied a foundation test run with 48 collected, 47 passed, 1 failed, 37 warnings, and 6.05 seconds. The failure and source investigation are recorded in [DEBUGGING_RECORDS.md](DEBUGGING_RECORDS.md). The agent did not execute the test suite or change code.

## Phase 1 regression verification — human execution

The human executed the targeted regression and full foundation suite after the approved schema and Alembic configuration fixes. The following results are human-reported.

| Run | Human-reported result |
| --- | --- |
| Targeted SQLite regression | `test_visit_correction_keeps_source_and_is_unique` PASSED. Exact invocation and elapsed time were not supplied. |
| Full foundation suite | `.\.venv\Scripts\python.exe -m pytest -v` using Python 3.12.10 and Pytest 9.2.0. 48 collected, 48 passed, 0 failed, no warnings reported, 4.97 seconds. |
| Previous foundation suite | 47 passed, 1 failed, 37 warnings, 6.05 seconds. |
| PostgreSQL migration | Offline compilation passed. Live PostgreSQL execution and concurrency verification remain pending. |

The targeted pass closes DR-001 (previously DBG-001 in the debugging log) on SQLite. No warnings were reported in the rerun. This is not a per-warning root-cause attribution. The agent checked the existing records and appended this report without running tests, migrations, seeding or application code. Phase 2 was not started.

## Local SQLite initialization and verification

**Authorization:** The human approved local SQLite initialization only. No seed, production or Supabase connection, or Phase 2 work was authorized or performed.

### Preflight and local configuration

The workspace had no `.env`, `hostelsphere.db` or SQLite sidecar files. The shell had no database-related override. The agent created `.env` using `[IO.File]::Open($envPath,[IO.FileMode]::CreateNew)` with only these non-secret settings:

```dotenv
APP_ENV=development
DATABASE_URL=sqlite:///./hostelsphere.db
HOSTEL_CODES=DEMO-HOSTEL
DEPARTMENT_CODES=DEMO-DEPT
ENABLE_DEMO_SEED=false
```

A PowerShell here-string piped into `.\.venv\Scripts\python.exe -B -` loaded the validated settings, checked the workspace path and verified the interpreter. Exit code: 0.

```text
Python: 3.12.10
Environment: development
Database backend: sqlite
Database target: C:\Users\OMKAR\OneDrive\Desktop\AISD project\hostelsphere.db
Demo seeding enabled: False
Preflight done without opening a database connection.
```

### Migration

Rechecked the configuration and the absence of the database and its sidecars. Reserved the new database path with `[IO.File]::Open($db,[IO.FileMode]::CreateNew)` to prevent overwriting an existing database, closed the empty reservation and ran:

```powershell
.\.venv\Scripts\python.exe -B -m alembic upgrade head
```

```text
Alembic upgrade exit code: 0
```

### Verification

Ran `.\.venv\Scripts\python.exe -B -m alembic current`. Then piped a verification script into `.\.venv\Scripts\python.exe -B -`. The script validated the local target before connecting with the application engine. It executed `PRAGMA query_only=ON`, `PRAGMA database_list`, `SELECT version_num FROM alembic_version`, `PRAGMA foreign_keys`, `PRAGMA foreign_key_check`, and row counts for the six expected tables. It also inspected the table names through SQLAlchemy. The verification exited with code 0.

```text
0001_foundation (head)
Database file: C:\Users\OMKAR\OneDrive\Desktop\AISD project\hostelsphere.db
File size: 110592 bytes
Revision: 0001_foundation
Domain tables: complaints, fee_ledger, hostel_activities, notices, rooms, users
PRAGMA foreign_keys: 1
PRAGMA foreign_key_check violations: 0
Domain row counts: {'complaints': 0, 'fee_ledger': 0, 'hostel_activities': 0, 'notices': 0, 'rooms': 0, 'users': 0}
```

The seventh table is Alembic's revision bookkeeping table. Foreign-key enforcement was confirmed on the application-engine connection. No data was seeded and no errors occurred.

## Local synthetic demo seeding and verification

**Scope:** Human-authorized seeding of the existing local SQLite file only. The inspected module creates synthetic user accounts for the four roles, validates the configured demo codes, uses bcrypt with independent salts, and commits atomically. It creates no rooms or other domain rows. No application source was edited.

### Commands and seed result

PowerShell generated a local-demo password in memory. It set process-local `ENABLE_DEMO_SEED=true` and supplied the password to the child process via `HOSTELSPHERE_LOCAL_SEED_PASSWORD`. No plaintext password or hash is stored in this engineering record. Both process overrides were removed in a `finally` block. The persistent `.env` seed flag remained false.

The command was `.\.venv\Scripts\python.exe -B -`, fed a PowerShell here-string. The script checked Python 3.12.10 and the virtual environment, resolved and validated the local SQLite target, and queried the revision and initial user count before calling the existing seeding function:

```python
count = seed_demo(settings, os.environ["HOSTELSPHERE_LOCAL_SEED_PASSWORD"])
```

Seed command exit code: 0. Non-secret output:

```text
Verified local target: C:\Users\OMKAR\OneDrive\Desktop\AISD project\hostelsphere.db
Revision: 0001_foundation; existing accounts: 0
Created 4 synthetic demo accounts.
```

### Account, foreign-key and occupancy verification

Ran `.\.venv\Scripts\python.exe -B -` with a verification here-string. It loaded the disabled seed configuration, queried users and all six domain counts, matched identifiers and scopes to the inspected seed module, and used bcrypt to verify the supplied local password against each stored hash. No hash values are included here. The script ran `PRAGMA foreign_keys`, `PRAGMA foreign_key_check` and an occupancy comparison against room capacities.

```text
Account: hod DEMO-HOD-001; hostel=None; department=DEMO-DEPT; room=NULL
Account: principal DEMO-PRINCIPAL-001; hostel=None; department=None; room=NULL
Account: student DEMO-STUDENT-001; hostel=DEMO-HOSTEL; department=DEMO-DEPT; room=NULL
Account: warden DEMO-WARDEN-001; hostel=DEMO-HOSTEL; department=None; room=NULL
Bcrypt hash format and password match: 4/4; distinct hashes: 4
Domain row counts: {'complaints': 0, 'fee_ledger': 0, 'hostel_activities': 0, 'notices': 0, 'rooms': 0, 'users': 4}
Allocations: 0; rooms over capacity: 0
PRAGMA foreign_keys: 1; foreign-key violations: 0
Effective demo seeding enabled: False
Traceback (most recent call last):
```

The initial verification process then exited 1 on the capacity probe with `sqlite3.OperationalError: attempt to write a readonly database`. The probe reused a pooled SQLite connection on which read-only query mode had been enabled. The seed had already committed; the probe wrote no row. The agent reported the problem before repeating only the probe in a fresh Python process.

The second `.\.venv\Scripts\python.exe -B -` verification attempted a capacity-zero insert through the application engine in a rollback-only transaction. Exit code: 0.

```text
Capacity probe: zero capacity rejected by ck_rooms_capacity.
Rooms after rollback: 0
Effective demo seeding enabled: False
```

No rooms or allocations were created by the seed. The capacity boundary check verified the row constraint and the occupancy query found no over-capacity rooms. Actual allocation behavior and concurrency were not exercised. The final effective demo seed setting is false. No Supabase or production connection was opened and Phase 2 was not started.

## Phase 2 authentication and authorization — static inspection

**Authorization and scope:** The exact human prompt was appended before writing source. This change implements Phase 2 only. The agent did not import the application, run tests, install dependencies, migrate, seed or start a server.

| Area | Agent static finding |
| --- | --- |
| Architecture and routes | Routers have no SQLAlchemy imports or direct queries. The authentication service uses the account repository. Approved token and identity contracts were retained. Explicitly authorized logout adds one JSON API route to the earlier 38-endpoint design, making 39 when combined with the prior catalogue. Login and protected HTML views are outside the JSON count. |
| Credentials and authentication | Typed USN/staff ID comparisons enforce account kind. bcrypt checks the UTF-8 byte length before verification and never truncates. Unknown, inactive and invalid accounts get the same public login failure. Validation errors return a sanitized response. |
| Cookies and current identity | HS256 is fixed. JWT validation checks issuer, audience, required claims and eight-hour expiry. The HTTP-only cookie uses SameSite=Lax and production Secure. A keyed account-incarnation claim binds the JWT to the stored creation timestamp. Role and scopes are read from the current row rather than accepted from claims. |
| CSRF, authorization and throttling | Login rejects foreign or missing origin proof. The current-user dependency checks same-origin and a session-bound HMAC CSRF value for unsafe methods, including logout. Role and resource-scope policies cover own records, assigned hostel, campus read-only and department read-only. Later routers must invoke the dependency and later services must scope repository queries. The limiter reserves one attempt under a lock. |
| Source and database preservation | A standalone AST syntax check parsed 28 Python files without importing them. Router source and migration inventory were checked. The SHA-256 of hostelsphere.db matched before and after generation. No model, migration, foundation test or requirements file was edited. The existing 48-pass result remains historical human evidence. |
| Prepared tests and dependencies | Two new files contain 18 test functions, including parameterized cases. HTTP tests target disposable migrated SQLite through HTTPX ASGI transport. PyJWT and HTTPX are proposed dependencies and were absent from the inspected virtual environment metadata. They were not installed and requirements.txt was not changed. |

### Selected defaults and limitations

- Trim identifiers and match their case exactly. Pydantic caps the identifier length and sanitizes validation errors. Blank strings and passwords beyond bcrypt's 72 UTF-8 byte boundary use the generic failure path. A startup dummy bcrypt hash at cost 12 reduces obvious account-existence timing differences. Timing was not measured.
- Inactive status uses deployment configuration `INACTIVE_ACCOUNT_IDS` because the approved user schema has no status column. It applies to login and every token use. Changes require a restart and consistent configuration across workers. No management endpoint was added.
- Require explicit public HTTPS origin in production. Local development may derive the origin from the request, and uses a process-local ephemeral key when a JWT secret is absent. Login and authenticated writes require matching Origin or Referer. Jinja2 forms use same-origin JavaScript to submit JSON or the CSRF header.
- Throttle at five recognized login attempts per client IP in 60 seconds, process-local, with a bounded 4,096-key store and a Retry-After response. The handler trusts the ASGI client address rather than raw forwarding headers. Proxy policy, deployment-level request limits and shared enforcement across workers remain for review.
- Logout expires the browser cookie. There is no per-token revocation store, so a copied token can remain valid until expiry unless the account is blocked or the signing key changes. Deployment and live HTTPS behavior were not verified.

**Pending developer verification:** Approve dependency additions, review the configuration and security policies, then separately authorize installation and execution. No new test, runtime or human inspection result was recorded.

## Phase 2 developer review — account status, JWT, throttling and CSRF

**Scope:** Developer requested static review and recommendations only. The agent read the Phase 2 source, tests, approved specifications and accepted ADRs. No application or test code changed. No dependency installation, migration or test execution took place.

### 1. Inactive account management

**Recorded implementation decision:** The approved user schema has no status field. Phase 2 avoided migrating the initialized database by loading an account-ID denylist at startup. The list is parsed in [config.py:63](../app/core/config.py#L63), passed to the service in [main.py:37](../app/main.py#L37) and checked on login and current-user resolution in [authentication.py:33](../app/services/authentication.py#L33) and [authentication.py:68](../app/services/authentication.py#L68). See the [approved user fields](../docs/DATA_MODEL_SPEC.md#L20) and [ADR-003 review trigger](../docs/adr/ADR-003-authentication-authorization.md#L29).

- **Configuration trade-off:** No schema or writer change and useful for a simple local environment. Account status lives outside the database, is tied to deployment-specific numeric IDs and takes a restart to change. Divergent worker configuration can produce inconsistent decisions.
- **Database trade-off:** Recommend a non-null `users.is_active` Boolean with a server default of true and a matching ORM declaration. It centralizes status and takes effect on subsequent requests after commit. It requires an approved migration, an authorized status-change procedure, and an explicit decision about what happens if an account is reactivated while an old cookie is still valid. No status-management API or new table is required.
- **Migration recommendation:** Add a new revision after [0001_foundation.py:6](../migrations/versions/0001_foundation.py#L6) using `op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))`. Keep the already-applied revision unchanged. Existing synthetic accounts would default to active, retaining IDs, hashes, roles, scopes and room IDs. If any accounts are currently blocked by configuration, transfer approved IDs to false before retiring the denylist so rollout does not reactivate them. Verify both SQLite and PostgreSQL paths and review the downgrade separately.
- **Repository and test impact:** Read the flag in both login and session lookup; the latter explicitly projects fields with `load_only(..., raiseload=True)` in [accounts.py:26](../app/repositories/accounts.py#L26). Prepare tests for upgrading pre-existing rows, defaulting new rows, rejecting inactive login, and rejecting a genuinely valid pre-deactivation token on the next request. Keep scope, role and foundation regressions and use isolated fixtures.
- **Confirmed test-evidence defect:** [test_auth_http.py:178](../tests/test_auth_http.py#L178) generates the alleged prior cookie with a literal `"inactive-account-test"` creation stamp at line 184. It would fail the account-incarnation check in [auth_dependencies.py:63](../app/routers/auth_dependencies.py#L63) even for an active account. Its separate denied-login assertion remains meaningful. Correct the test by first demonstrating a working cookie, then deactivating the same account and retrying the same cookie without key rotation.

### 2. JWT expiration

**Static behavior confirmed; exact-boundary test missing.** [auth_security.py:44](../app/core/auth_security.py#L44) sets expiration at issuance plus eight hours. [auth_security.py:54](../app/core/auth_security.py#L54) requires `exp` and calls PyJWT with signature verification and default zero leeway. PyJWT 2.15.1 rejects when expiration is less than or equal to the current time minus leeway, so a token is rejected at equality under the proposed dependency. See [PyJWT source](https://github.com/jpadilla/pyjwt/blob/2.15.1/jwt/api_jwt.py#L460-L474). The prepared lifetime test at [test_auth_security.py:16](../tests/test_auth_security.py#L16) checks duration. The HTTP expired-token case at [test_auth_http.py:193](../tests/test_auth_http.py#L193) uses an already expired timestamp and an arbitrary account-incarnation claim, so the HTTP assertion does not isolate expiry. Recommend freezing the validator clock just before, exactly at, and just after expiration using an otherwise valid current-account token. No expiry implementation defect was found.

### 3. Login rate limiting

**Static behavior confirmed within one process and one client IP.** [auth_security.py:91](../app/core/auth_security.py#L91) defaults to five attempts and 60 seconds. [auth_security.py:100](../app/core/auth_security.py#L100) locks cleanup, lookup and reservation together. Its counter starts at one, admits through five, rejects the sixth and removes windows whose expiry is at or before the monotonic current time. [auth.py:49](../app/routers/auth.py#L49) reserves before password verification and returns 429 plus Retry-After for a blocked request. Prepared cases cover five admitted HTTP attempts and a rejected sixth at [test_auth_http.py:230](../tests/test_auth_http.py#L230), ten concurrent reservations with five admitted at [test_auth_security.py:71](../tests/test_auth_security.py#L71), and exact store expiration using a reduced limit and a replacement key at [test_auth_security.py:80](../tests/test_auth_security.py#L80). Recommend one deterministic HTTP test reopening the same IP window at 60 seconds with the default limit. Each worker has its own limiter, as wired in [main.py:33](../app/main.py#L33). Shared limits and trusted proxy identity remain deployment review items. Malformed requests that never reach the login dependency do not exercise its reservation and should be covered by deployment-level request limits if required.

### 4. API endpoint count

**Confirmed documentation gap, no arithmetic error.** A static catalogue count found 38 route rows and zero logout rows. [API_SPEC.md:71](../docs/API_SPEC.md#L71) and line 72 enumerate only token and identity for authentication. [API_SPEC.md:158](../docs/API_SPEC.md#L158) confirms two authentication endpoints, and [API_SPEC.md:166](../docs/API_SPEC.md#L166) mentions logout as an open policy. The human later explicitly requested logout, implemented at [auth.py:88](../app/routers/auth.py#L88). The design baseline plus this change totals 39 JSON endpoints; HTML pages are excluded. Recommend documenting the revised contract and count after approval. See [accepted ADR-002](../docs/adr/ADR-002-api-architecture.md#L13).

### 5. CSRF

**Static protection confirmed for existing routes.** Login checks a matching Origin or Referer before issuing a cookie, and accepts JSON only in [auth.py:49](../app/routers/auth.py#L49). It has no authenticated session proof before sign-in. Logout requires `CurrentUser` in [auth.py:88](../app/routers/auth.py#L88). The dependency authenticates the cookie and on unsafe methods checks same-origin and one session-bound CSRF header in [auth_dependencies.py:45](../app/routers/auth_dependencies.py#L45), [auth_dependencies.py:68](../app/routers/auth_dependencies.py#L68) and [auth_security.py:83](../app/core/auth_security.py#L83). Prepared cases cover foreign-origin login and logout, wrong-session proof and a test-only guarded write at [test_auth_http.py:157](../tests/test_auth_http.py#L157) and [test_auth_http.py:243](../tests/test_auth_http.py#L243). **Potential future coverage gap:** the protection depends on dependency attachment. Require `get_current_user` or its role wrapper at the router boundary for new protected writes, keep safe methods non-mutating, and add route-level CSRF coverage. Production origin and proxy behavior remain unverified. Retain the documented distinction between clearing a cookie and revoking a copied JWT.

**Review state:** Findings are from source inspection and published dependency source. The developer has not authorized changes, execution, revised schema or migration. No runtime verification result is recorded here.

## Phase 2 corrections — static inspection and verification handoff

**Authorization:** Source, documentation, migration and test preparation are approved in the exact prompt in [PROMPT_RECORDS.md](PROMPT_RECORDS.md). Execution remains on hold.

| Finding | Before | After |
| --- | --- | --- |
| Account status specification gap | The original user schema omitted activation status, and Phase 2 used a startup INACTIVE_ACCOUNT_IDS denylist to preserve the initialized schema. | The model and new revision declare a non-null Boolean with ORM and database defaults of true. Login and cookie authentication share the database-based check. The current-user repository reads the flag. |
| Inactive test false-positive risk | The earlier test signed a cookie with an arbitrary account-incarnation stamp, which could cause rejection independently. | The revised test proves a login-issued cookie works, changes only the account flag, and then proves the same cryptographically valid cookie is denied. |
| Exact JWT expiry coverage | The prepared test covered an already-expired token with an arbitrary binding, without isolating equality. | The new test starts with a valid login-issued token and freezes the PyJWT clock just before, at, and just after its expiration. No JWT implementation change. |
| Limiter boundary coverage | Existing coverage did not show the same IP admitted at the default window boundary through HTTP. | Deterministic default-window tests assert five admitted, sixth denied just before 60 seconds, and the same IP admitted at 60 seconds. Existing concurrent coverage and the limiter implementation are unchanged. |
| API documentation discrepancy | The 38-route baseline omitted the later authorized logout. | Static catalogue comparison found 39 unique route pairs. POST /auth/logout is the only added pair; the other 38 are unchanged. |

### Before and after code

```diff
- if account is None or account.id in self._inactive or account.role not in ROLES:
+ if account is None or account.is_active is not True or account.role not in ROLES:
      return None
+ is_active = mapped_column(Boolean, nullable=False, default=True, server_default=true())
```

Revision `0002_user_is_active` follows `0001_foundation` and uses `op.add_column` with `sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true())`. No application-domain table is added.

### Static verification and remaining risks

- Process, User and Machine scopes had no nonblank legacy value. The project .env did not define the legacy key. No local denylist backfill was identified. Other environments were outside the check and must reconcile legacy blocked IDs before rollout.
- Standalone AST parsing covered 32 Python files without importing them. The SQLite database and initial migration hashes matched their pre-edit values. Original foundation tests and the limiter source were byte-for-byte unchanged. Prepared migration tests compare account fields and relationships across upgrade and verify both defaults, non-nullability and offline PostgreSQL DDL.
- The downgrade refuses offline execution and databases with inactive rows, since dropping status would discard that access decision. The authorized maintenance procedure is documented in [README.md](../README.md#account-status-maintenance).
- **Potential security issue for review:** An otherwise valid old cookie can resume working after the same account is reactivated. No reactivation policy was approved here. No new debugging incident or test failure was observed.
- PyJWT and HTTPX were absent from the inspected package metadata. Dependencies, migration, tests and server startup were not executed. Developer verification remains pending.

## Phase 2 developer review acceptance and dependency verification

The developer accepted the Phase 2 corrections for runtime verification. The possibility of an unexpired JWT becoming usable again after account reactivation is accepted for the academic prototype only. Before production, persist a per-account revocation version, advance it atomically on deactivation, embed it in issued JWTs, and compare it with the current value on authenticated requests. This improvement is recorded in the README and ADR-003. It was not implemented.

The human authorized dependency installation only in the existing virtual environment. Its Python version is 3.12.10. Added PyJWT >=2.15.1,<3 and HTTPX >=0.28.1,<1 to requirements.txt. The lower bounds support Python 3.12. [PyJWT metadata](https://pypi.org/project/PyJWT/2.15.1/) and [HTTPX metadata](https://pypi.org/project/httpx/0.28.1/).

```powershell
.\.venv\Scripts\python.exe -B -m pip --disable-pip-version-check install --retries 0 -r requirements.txt
```

Exit code: 1

```text
Requirement already satisfied: fastapi<1,>=0.115 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 1)) (0.167.0)
Requirement already satisfied: uvicorn<1,>=0.34 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 2)) (0.56.0)
Requirement already satisfied: SQLAlchemy<2.1,>=2.0.40 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 3)) (2.0.59)
Requirement already satisfied: alembic<2,>=1.15 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 4)) (1.20.1)
Requirement already satisfied: pydantic-settings<3,>=2.8 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 5)) (2.16.4)
Requirement already satisfied: psycopg<4,>=3.2 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from psycopg[binary]<4,>=3.2->-r requirements.txt (line 6)) (3.3.10)
Requirement already satisfied: bcrypt<6,>=4.3 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 7)) (5.1.0)
ERROR: Could not find a version that satisfies the requirement PyJWT<3,>=2.15.1 (from versions: none)
ERROR: No matching distribution found for PyJWT<3,>=2.15.1
```

```powershell
.\.venv\Scripts\python.exe -B -m pip --disable-pip-version-check install --retries 1 -r requirements.txt
```

Exit code: 1

```text
Requirement already satisfied: fastapi<1,>=0.115 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 1)) (0.167.0)
Requirement already satisfied: uvicorn<1,>=0.34 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 2)) (0.56.0)
Requirement already satisfied: SQLAlchemy<2.1,>=2.0.40 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 3)) (2.0.59)
Requirement already satisfied: alembic<2,>=1.15 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 4)) (1.20.1)
Requirement already satisfied: pydantic-settings<3,>=2.8 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 5)) (2.16.4)
Requirement already satisfied: psycopg<4,>=3.2 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from psycopg[binary]<4,>=3.2->-r requirements.txt (line 6)) (3.3.10)
Requirement already satisfied: bcrypt<6,>=4.3 in c:\users\omkar\onedrive\desktop\aisd project\.venv\lib\site-packages (from -r requirements.txt (line 7)) (5.1.0)
WARNING: Retrying (Retry(total=0, connect=None, read=None, redirect=None, status=None)) after connection broken by 'NewConnectionError('<pip._vendor.urllib3.connection.HTTPSConnection object at 0x0000022E3F4BE300>: Failed to establish a new connection: [WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions')': /simple/pyjwt/
ERROR: Could not find a version that satisfies the requirement PyJWT<3,>=2.15.1 (from versions: none)
ERROR: No matching distribution found for PyJWT<3,>=2.15.1
```

```powershell
.\.venv\Scripts\python.exe -B -m pip check
```

Exit code: 0

```text
No broken requirements found.
```

```powershell
.\.venv\Scripts\python.exe -I -B -c 'import jwt; print(jwt.__version__)'
```

Exit code: 1

```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
ModuleNotFoundError: No module named 'jwt'
```

```powershell
.\.venv\Scripts\python.exe -I -B -c 'import httpx; print(httpx.__version__)'
```

Exit code: 1

```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
ModuleNotFoundError: No module named 'httpx'
```

PyJWT and HTTPX have no installed versions in this environment. The second attempt explicitly showed WinError 10013 for the package-index connection. The version-resolution message follows that connectivity failure. pip check passed for the already-installed packages only. A manual install can use `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` from the workspace. The new migration was not applied. No tests ran and the application was not started.

## Phase 2 regression verification and local account-status migration

### Developer-reported test execution

The developer reported running .\.venv\Scripts\python.exe -m pytest -v with Python 3.12.10 and Pytest 9.2.0: 90 collected, 90 passed, 0 failed, no warnings reported, 17.67 seconds. This includes all 48 original foundation tests and 42 additional authentication and migration tests. The agent did not rerun the suite.

The omitted account-status field, the previous inactive-test account-binding issue and the missing exact JWT expiry boundary are corrected and regression-verified by the reported suite. The default-window and revised migration cases also passed. The API logout catalogue discrepancy was corrected and previously verified by static route counting. These findings were specification or test-evidence gaps, not prior runtime test failures. The original DR-001 fixture failure remains a separate historical incident.

### Agent verification of dependency versions

A preliminary single-line native PowerShell invocation imported both packages but failed while printing a label with `NameError: name 'PyJWT' is not defined`. A PowerShell here-string piped into `.\.venv\Scripts\python.exe -I -B -` ran the same two imports and printed installed versions using `importlib.metadata.version`. Corrected command exit code: 0.

```text
Python 3.12.10
PyJWT 2.15.1; jwt import OK
HTTPX 0.29.0; httpx import OK
```

### Agent backup and migration

The human authorized advancing the existing local SQLite database only. Before migration, the agent validated development mode, disabled seeding, and the resolved workspace SQLite target. A Python here-string executed with `.\.venv\Scripts\python.exe -B -` opened the source read-only, asserted revision 0001_foundation, exclusively created the backup file, ran SQLite `Connection.backup`, and compared pre-migration account rows in memory. No account values or password hashes were printed. Exit code: 0.

```text
No Git metadata; existing *.db ignore rule covers the backup name.
Local SQLite target: C:\Users\OMKAR\OneDrive\Desktop\AISD project\hostelsphere.db
Starting revision: 0001_foundation
Existing accounts: 4
Backup file: C:\Users\OMKAR\OneDrive\Desktop\AISD project\hostelsphere.pre-0002.backup.db
Backup size: 110592 bytes
Backup integrity_check: ok; backup revision and account rows match source.
```

The existing `.gitignore` rule `*.db` covers the backup filename. Git metadata was absent, so no tracked index status was claimed. The backup remains local.

For upgrade and verification the shell set process-local `APP_ENV=development`, `DATABASE_URL=sqlite:///./hostelsphere.db` and `ENABLE_DEMO_SEED=false`. The agent then ran:

```powershell
.\.venv\Scripts\python.exe -B -m alembic upgrade 0002_user_is_active
```

```text
Alembic upgrade exit code: 0
```

The agent ran `.\.venv\Scripts\python.exe -B -m alembic current` and piped a read-only verification script into `.\.venv\Scripts\python.exe -B -`. It used the application engine for the migrated file and an explicitly read-only connection for the backup. It compared all pre-existing user fields in memory, checked the six domain tables and column definition, and ran `PRAGMA foreign_keys` and `PRAGMA foreign_key_check`. Exit code: 0.

```text
0002_user_is_active (head)
Verified database file: C:\Users\OMKAR\OneDrive\Desktop\AISD project\hostelsphere.db
Migration revision: 0002_user_is_active
Domain tables: complaints, fee_ledger, hostel_activities, notices, rooms, users
Active synthetic accounts: 4/4; roles: hod, principal, student, warden
All pre-existing user fields match the backup, including IDs, password hashes, roles and relationships.
is_active: BOOLEAN NOT NULL with true default.
Application engine PRAGMA foreign_keys: 1; violations: 0
```

No passwords, hashes, signing secrets or tokens were disclosed. The agent did not execute the test suite, open a Supabase connection, start the application or begin the next module.

## Homepage navigation — source inspection

The developer reported successful login page rendering, successful login for all four approved roles, successful logout with the login page reached from `/home`, and the correct generic invalid-credentials message. The developer separately observed a root-path 404. Before editing, the agent confirmed that `app/main.py` included the page router and that the registered page routes omitted `GET /`.

After the approved correction, an AST-only check parsed `app/routers/auth.py` and `tests/test_auth_http.py` without importing project code. It confirmed the root is registered on the page router that is excluded from the API schema, the three existing authentication API routes are unchanged, and the approved catalogue still lists 39 unique method-and-path pairs. Source review confirmed use of `authenticate_request` and no-store HTTP 303 responses. `/login` and `/home` do not redirect to `/`. Neither credential handling nor the authorization dependency was edited.

Three homepage test functions cover four prepared cases with parameterization. No tests were run and no database or schema change was made. Browser observations are developer-reported. Agent verification is static only.

## Phase 2 regression and developer browser evidence

The developer reported running the complete regression suite under Python 3.12.10 and Pytest 9.2.0. All 94 tests passed, zero failed, no warnings were reported, and the run took 19.72 seconds. The result includes the previous 90 cases and all four homepage redirect cases. The exact invocation for this run was not supplied.

In the earlier developer browser session, the login page rendered and Student, Warden, Principal and HOD sign-ins succeeded. Logout succeeded and a subsequent visit to the protected `/home` returned the login page. Incorrect credentials displayed “Invalid login credentials.” The original root URL returned `{"detail":"Not Found"}`. Browser verification of the corrected root URL remains pending.

The agent recorded the two types of developer-supplied evidence separately. The post-correction catalogue was previously checked statically at 39 JSON endpoint pairs. No new agent test, browser or database check was performed in this closeout. See [Phase 2 Review Record](REVIEW_RECORDS.md).

## Phase 2 browser completion and Phase 3.1 room source inspection

**Developer evidence:** The developer manually observed that signed-out access to the corrected root URL redirects to the login page. The developer's 94-pass result is the existing automated baseline. Phase 2 is complete. No agent browser session or additional automated run was conducted.

**Agent static inspection:** Parsed the five changed Python source/test files with AST without importing them. Matched the six implemented room method/path pairs to the approved 39-route catalogue. Confirmed that the room router performs no SQL and that each write uses the existing warden dependency with authentication and CSRF. Room queries are scoped before disclosure, and the write transaction checks that the actor remains an active warden of the hostel. Checked source for one-room-per-student updates, computed occupancy, duplicate-room conflict mapping, and clean rollback and retry boundaries. No model, migration or schema was changed. The previous tests were not edited.

**Transaction design:** SQLite starts BEGIN IMMEDIATE before transaction reads. PostgreSQL uses READ COMMITTED with a student row lock followed by source and destination room row locks in increasing IDs. Capacity edits lock the affected room. Occupancy is read after locks, and a changed allocation consumes one bed only after confirmation. A transient aborted transaction retries from fresh state, with up to three attempts. Exhaustion or an invalidated connection returns 503. No runtime or live PostgreSQL verification is claimed.

**Implementation choices and open issues:**

- Suggestions filter full rooms and enforce an existing confirmed type first. Then rank preference match, most available beds, room number and ID. Room-number ordering uses binary/C collation to make the tie-break deterministic. Room numbers are trimmed and otherwise case-preserving. Natural sorting and case-folding were unspecified.
- Defaults are 20 results and at most 100. Signed cursors bind the actor, scope, listing/filter context and order key. Availability is live and suggestions do not reserve a bed. Changes between pages can change the order. These are choices for review.
- An exact allocation retry is idempotent. A different destination is the approved warden-confirmed transfer, with scope, type and capacity rechecked. Deallocation and transfer history have no approved contract here. An occupied room cannot change type during a standalone edit. The catalogue leaves occupied-room type changes open and the conservative guard preserves student confirmations.
- Principal and HOD retain their established read-only scopes. The catalogue assigns their room summaries to dashboards; the direct room-management endpoints stay warden-only and the own-room route stays student-only. No dashboards or additional routes were introduced. Out-of-hostel resources receive the same 404 as missing ones.

**Pending developer verification:** Execute only after separate approval, including the concurrency case on disposable SQLite and an authorized PostgreSQL environment when available. No tests were run, dependencies installed, migrations applied or demonstration rooms inserted.

## Phase 3.1 developer inspection — ordering, capacity, transfer and scope

**Scope:** Static source and design review only. Reviewer concerns were supplied by the developer. The agent did not execute tests, query or change the application database, or edit application source. The earlier 94-pass baseline predates this room module. No Phase 3.1 SQLite or live PostgreSQL runtime outcome was supplied.

| Finding | Evidence and expected behaviour | Classification and recommendation |
| --- | --- | --- |
| Room-number comparison | [API_SPEC.md:89](../docs/API_SPEC.md#L89) requires ascending room number as a tie-break and [DATA_MODEL_SPEC.md:236](../docs/DATA_MODEL_SPEC.md#L236) leaves the sorting convention open. [rooms.py:71](../app/repositories/rooms.py#L71) uses BINARY/C collation and [rooms.py:81](../app/repositories/rooms.py#L81) uses the same order for the cursor. Lexical order is 1, 10, 2, A10, A2. Natural order is 1, 2, 10, A2, A10. Both are deterministic interpretations of the written contract. | **Ambiguity.** Confirm against actual hostel labels. Prefer natural ordering if numbers represent a human sequence. Specify case and leading-zero rules and keep the same comparator and ID tie-break for ordering and pagination. Add mixed-label test cases. |
| Last bed and same-room retry | [rooms.py:168](../app/services/rooms.py#L168) distinguishes a changed destination from the current room. A changed allocation is rejected at occupied >= capacity (line 175). At capacity minus one it succeeds. A same-room retry skips the full-room rejection and returns occupied plus zero (line 186). Occupancy is a database count of users.room_id in [rooms.py:50](../app/repositories/rooms.py#L50). | **Accepted decision.** No source defect found. Assert the returned occupied and available counts and read back durable state after the final-bed allocation and repeat. |
| Parallel writes and rollback | [rooms.py:193](../app/services/rooms.py#L193) encloses each write in a transaction and starts SQLite BEGIN IMMEDIATE before reads. PostgreSQL locks the student and scoped rooms in ascending ID order in [rooms.py:23](../app/repositories/rooms.py#L23) and [rooms.py:42](../app/repositories/rooms.py#L42). The next occupancy statement follows locks, and [database.py:45](../app/core/database.py#L45) configures READ COMMITTED. Capacity edits use the same room lock ([rooms.py:136](../app/services/rooms.py#L136)). The transaction context rolls back on exceptions, retries recognized contention in fresh transactions, and returns 503 after exhaustion or invalidation. Under the approved protocol, the second writer either observes the committed occupant and rejects a full room, or receives a temporary failure if contention persists. | **Accepted design, runtime pending.** The prepared SQLite case is not an observed runtime result. Live PostgreSQL remains separately pending. Force overlap at the actual transaction/lock boundary in each engine and assert that a losing transaction leaves confirmation fields unchanged. The invariant depends on all other writers following the same protocol. [SQLite transactions](https://www.sqlite.org/lang_transaction.html) · [PostgreSQL isolation](https://www.postgresql.org/docs/current/transaction-iso.html) |
| Cross-type transfer after assessment | [rooms.py:166](../app/services/rooms.py#L166) requires destination type to match the effective confirmation. Lines 179–184 update the type and room together inside the transaction. There is no FeeLedger write. [DATA_MODEL_SPEC.md:145](../docs/DATA_MODEL_SPEC.md#L145) and [API_SPEC.md:128](../docs/API_SPEC.md#L128) require a posted assessment to retain its type and amount. The approved result is a current attached allocation with an historical non-attached assessment of INR 70,000, with no repricing or new annual assessment. | **Accepted decision.** Treat the fields as different facts. Add a transfer regression against a posted assessment, including a failed-transfer rollback. Any surcharge policy requires approval. |
| Warden scope | [rooms.py:22](../app/routers/rooms.py#L22) uses the warden dependency and [auth_dependencies.py:68](../app/routers/auth_dependencies.py#L68) validates CSRF on writes. [rooms.py:200](../app/services/rooms.py#L200) rechecks the actor inside the write transaction. [rooms.py:23](../app/repositories/rooms.py#L23) scopes the student by ID and hostel, and [rooms.py:42](../app/repositories/rooms.py#L42) scopes source and destination rooms by hostel before updates. | **Accepted decision.** ID manipulation is rejected by the visible predicates. Add a direct foreign-student PUT test with valid warden credentials. The actor recheck is a read, not a PostgreSQL actor-row lock. Immediate revocation of an already in-flight write during concurrent operator changes was unspecified; review only when defining that policy. |
| Existing tests and false-positive risks | [test_room_management.py:122](../tests/test_room_management.py#L122) tests A/B ties but no mixed numeric labels. Lines 166–189 infer several row effects via responses and later operations. The foreign student is exercised for suggestions at line 141 but not as a PUT target. [test_room_management.py:199](../tests/test_room_management.py#L199) gates threads before entering the service. It can pass when writes naturally serialize and does not prove overlap while the first transaction holds the lock. It checks final count, not the loser's full row state. No room endpoint test reads a seeded assessment. | **Test gaps.** No fabricated failure. Add persisted state snapshots for same-room retries, rejected foreign-student writes, failed transfers and fee preservation. Add deterministic lock contention and observe outcomes on separate connections. Preserve current tests. |

No confirmed application defect was found for the inspected scenarios. Room sorting remains a design choice, and all additional tests and live engine checks await approval.

## Phase 3.1 natural-sort clarification and test-coverage inspection

**Developer decision:** Natural room-number ordering is an approved specification clarification. The remaining work addresses test coverage, with no claim of an earlier runtime failure or new debugging incident. The exact request was recorded before code generation in [PROMPT_RECORDS.md](PROMPT_RECORDS.md).

- The repository shares one key between ranking and cursor comparisons. Suggestions retain preference and descending available beds before the room tie-break. Case folding and decimal-digit groups produce natural order, followed by original label and room ID. The API and data-model specifications now state this rule. The cursor signing domain was versioned so lexical cursors cannot be reused against the new order. The repository scans only SQL-scoped eligible candidates and keeps a bounded page in Python. Filtering and occupancy aggregation stay in SQL. No stored sort key or schema change was introduced.
- The allocation, occupancy and transaction code was preserved. Prepared tests verify stored capacity, full-room rejection, repeat idempotency, a direct foreign-student write denial, and unchanged assessment and allocation state after applicable transfers.
- The revised concurrency case is intended to force the second SQLite connection to reach BEGIN IMMEDIATE while the first holds its write lock. It waits for an observed SQLITE_BUSY before letting the first proceed, then verifies the second retry returns ROOM_FULL and changes no loser state. This is a prepared test design. It is not SQLite execution evidence or live PostgreSQL verification.
- AST-only inspection parsed three changed Python files without importing them, checked that cursor and result ordering use the same comparator, and counted 39 unique API method-and-path pairs. Nine room test functions are present, with some parameterized. The test suite was not collected or run. No migrations, demo inserts, or Supabase connections occurred.

**Remaining verification:** Execute the revised cases on authorized disposable SQLite and verify PostgreSQL separately. The sort reads matching candidates on each page; changes between requests can move live results. No runtime performance or large-hostel benchmark was performed.

## Phase 3.1 fixed-floor layout — design and static inspection

**Developer change:** Four floors per hostel, 18 positions per floor, independently selected sharing capacity and bathroom type. The exact authorization was recorded before editing. This is a requirement change, with no new reported defect or runtime finding.

**Storage and contract decision:** Derive floor and position from the fixed labels G1–G18, F1–F18, S1–S18 and T1–T18. There is no floor column or extra table. An absent row represents an unconfigured position. A warden's first save supplies both actual fields and creates the row. The narrowed validation accepts capacities 1–3 and canonical uppercase labels (after trimming). PATCH can echo the current label but cannot rename it. The existing six JSON room endpoints, IDs, payload field names and result shapes remain. GET /warden/rooms is an authenticated HTML view outside the 39 JSON-pair catalogue. Older room cursors are rejected so callers restart with the new floor ordering.

**Interface:** The warden landing links to a fixed 72-card page. Four keyboard-operable tabs select floors. API records determine per-card sharing, bathroom, occupancy and availability, as well as configured/unconfigured counts and capacity totals. No positions are automatically configured. The page uses the existing CSRF-protected create/edit paths and room suggestions and confirmation endpoints. Selection uses the student account ID supported by those contracts. No student lookup API was introduced. Where eligible, a displayed suggestion can be confirmed by the warden; the backend still rechecks scope, type and capacity.

**Compatibility decisions:** New allocations and suggestions exclude missing slots, noncanonical legacy labels and rows with an old out-of-range capacity. A student can still view an existing noncanonical assignment and a warden can transfer the student out using the normal locks. No legacy row is renamed or deleted. A canonical row with an old out-of-range capacity is shown for correction, subject to existing occupancy. Existing fee assessments retain their bathroom snapshot and amount. Concurrent writes keep the current lock/transaction protocol. Valid edits serialize; no optimistic version check was added. Review any legacy-row reconciliation separately if needed.

**Agent static evidence:** Parsed six Python files and two Jinja templates, checked JS control IDs against the template, and ran Node --check on rooms.js. The syntax checks passed. Confirmed 39 distinct JSON catalogue pairs, six unchanged room JSON routes, fixed G/F/S/T order and 72 declared positions, and the existing two migration revisions. Fourteen room test functions were prepared. No application or test import, browser session, test execution, migration, database modification or external connection was performed. The historical 94 passing cases were left untouched. Runtime, browser and live PostgreSQL verification remain pending.

## Warden USN lookup — browser evidence and static inspection

**Developer evidence:** G1 was double sharing with attached bathroom, G2 single sharing with non-attached bathroom, and G3 triple sharing with attached bathroom. The page showed 72 positions, 3 configured, 69 unconfigured, 6 configured beds, 0 occupied and 6 available. Entering DEMO-STUDENT-001 in the numeric form produced “Please enter a number.” The earlier developer-executed suite reported 112 passed, 0 failed, no warnings reported, in 30.94 seconds. This is pre-correction evidence.

**Agent findings:** The numeric HTML input and ID-only JS route caused the failure. The lookup uses the existing warden HTML route with X-Student-USN, a no-store fragment and exact matching after trimming. It restricts the result to active students in the assigned hostel. Unknown, inactive, staff and foreign-hostel accounts produce the same generic no-match result. The repository projects only the selection fields and scopes the room join. The existing numeric suggestion and confirmation endpoints still recheck eligibility, and confirmation still requires CSRF. Student names are unavailable in the approved schema. No JSON endpoint addition, fee change or database change was required.

**Static verification:** Parsed four Python sources and two Jinja templates, checked JS control IDs and passed Node syntax checking. The JSON catalogue still has 39 pairs. Three prepared test functions cover six cases. No tests ran and the existing room and student records were untouched. Actual name display and runtime verification remain pending.

## Accelerated batch — shared static verification

The developer reported 118 automated passes before this batch. No duration or warning count was supplied. Static checks parsed 15 Python files and four Jinja templates and passed Node syntax checking. All nine complaint/visitor routes match existing entries in the 39 JSON-pair catalogue. All six writes use the existing authenticated role/CSRF dependency. No app or tests were executed. The live database, configured rooms and allocations were not touched. No Supabase connection was opened.

### Module A — User names

Prepared nullable String(120) full_name for every role in 0003_user_full_name. The only backfills match the four reserved demo IDs, roles and exact expected scopes. Other existing rows retain NULL. Landing pages and the scoped USN fragment display stored names when present. No account, password, role, scope or allocation field is rewritten. The prior account-status migration test now pins the historical revision it evaluates rather than mistaking the new head for 0002. New source requires upgrade before normal runtime against the retained SQLite database. Migration was not applied.

### Module B — Complaints

Implemented manual filing, owner/hostel reads, filters and expected-status changes. Reopening requests and decisions are stored with append-only audit rows in the same transaction. Principal/HOD individual records remain unavailable through these routes, consistent with dashboard-only catalogue access. AI proofs are never accepted without a verifier. The existing AI solution review path returns scoped AI_UNAVAILABLE and persists nothing. Selected text bound is 4,000 characters for descriptions and reasons. A drafted test originally would have exceeded the per-IP login budget; it was corrected to reuse the two authenticated cookies before execution. No runtime defect was observed.

### Module C — Visitors

Scoped registration resolves the chosen USN using the existing warden lookup. The API checks an active local host by ID. Contact is normalized to +91 from an Indian mobile input, allowing spaces and hyphens, and masked in responses. Name/host search uses a percent-encoded header and no plaintext search in the page cursor. The register shows current host name and room only while scoped. Entry and ordinary checkout use server time. Missing-checkout corrections append an audit row and leave the source visit intact. The latest explicit duplicate rule supersedes previous idempotent-outcome wording; repeated checkout returns 409. SQLite immediate writes and PostgreSQL row locks were inspected in source only. Browser flow, test suite, migration and PostgreSQL behavior remain unverified for this batch.


## Local 0003 user-name migration and attendance static inspection

### Agent-executed migration and read-only verification

- Checked application settings with development mode, `DATABASE_URL=sqlite:///./hostelsphere.db` and demo seeding disabled. The resolved database was `C:\Users\OMKAR\OneDrive\Desktop\AISD project\hostelsphere.db` at `0002_user_is_active`. The workspace has no initialized Git metadata. The existing `*.db` rule in `.gitignore` covers the backup and database when version control is initialized.
- With `.\.venv\Scripts\python.exe -B -`, opened the source read-only and used `sqlite3.Connection.backup` to create `hostelsphere.pre-0003.backup.db` as a new file. `PRAGMA integrity_check` returned `ok`. Backup revision, account and room rows matched the source before the migration.
- Ran `.\.venv\Scripts\python.exe -B -m alembic upgrade 0003_user_full_name` from the workspace with the same local process settings. Exit code `0`. `.\.venv\Scripts\python.exe -B -m alembic current` reported `0003_user_full_name (head)` at that time. The later attendance revision was prepared separately and left unapplied.
- The first post-migration verifier used `dict(CursorResult)` and raised `TypeError: 'CursorResult' object is not subscriptable`. The migration had already succeeded. A read-only retry built the revision and data comparisons using row iteration. It confirmed all six application tables, all four account rows unchanged apart from the authorized names, and all three room rows unchanged. Account IDs, credential fields, roles, scopes and room allocations matched the backup. Verified all four expected synthetic names without emitting protected values.
- The application's SQLite connection reported `PRAGMA foreign_keys=1` and `PRAGMA foreign_key_check` returned zero rows. This runtime evidence is limited to the authorized name migration.

### Agent static verification of Attendance Management

- Parsed 50 Python files and seven Jinja templates. `node --check app/static/js/attendance.js` passed. A source-level comparison matched all seven attendance method/path pairs against the unique 39-pair JSON catalogue. The HTML page is outside the count. Each attendance POST uses the existing role dependency that validates both the origin and CSRF on writes. The attendance migration links `0003_user_full_name` to `0004_attendance_settings`.
- Reviewed that write queries stay in repositories or the shared transaction layer, with the recorded scope rechecked in the write transaction. Session closure and check-ins serialize on the session row in PostgreSQL and through `BEGIN IMMEDIATE` in SQLite. Existing uniqueness is retained across both methods. Correction writes serialize on the source record and append an audit event without overwriting the source. The current uniqueness key also prevents a second check-in after a correction voids the original.
- New default choices are duration bounds of 1 to 1,440 minutes and radius bounds of 1 to 10,000 metres. Session start accepts a new center pair or reuses the last configured center for the same hostel. Legacy sessions keep null center values, which prevent issuance of QR credentials for them. New sessions can overlap. The warden roster uses current active hostel membership. The warden can void or reinstate a recorded check-in with a reason. Adding a missed record outside an open supervised check-in requires policy review.
- QR tokens are scoped to the session, capped at 60 seconds and at scheduled close, and checked against server time and manual closure. The password is derived per session from the configured server key and shown only to an authenticated warden. Anyone with the student role must use their own identity for QR submission. The password check-in reserves at most five attempts per warden/session per minute per worker, including valid submissions. Cross-worker coordination has no runtime evidence. Session rows survive restarts. Credentials and cursors depend on a stable signing key and refresh after a restart if local configuration uses an ephemeral key.
- Server distance validation accepts the exact boundary and uses the coordinates submitted for that check only. Client GPS can be spoofed. The implementation stores the hostel center and verification method without storing student coordinates, and requests student location once per submission. The API uses no external AI or location service. Camera use depends on native QR decoding support and browser permission, generally in a secure context. Manual QR text entry still needs location. The supervised workflow covers unavailable camera or location.
- Pending human verification includes the new migration, attendance API execution, actual SVG rendering with the new QR dependency, browser permission paths and live PostgreSQL concurrency. The static review and the developer's previous 124-test result are different evidence sources.


## Attendance migration to 0004 — agent execution evidence

- Ran `.\.venv\Scripts\python.exe -I -B -m pip show qrcode`. It reported `qrcode 8.2` in the workspace virtual environment and Windows dependency `colorama`. The manifest now declares `qrcode>=8.2,<9`. `.\.venv\Scripts\python.exe -I -B -m pip check` returned `No broken requirements found.` No packages were installed during this task.
- Set process-only `APP_ENV=development`, `DATABASE_URL=sqlite:///./hostelsphere.db` and `ENABLE_DEMO_SEED=false`. The initial backup preflight via `.\.venv\Scripts\python.exe -B -` stopped at an assertion because it tried to stringify the secret-masked Settings field. No backup or migration had started. The corrected preflight used the parsed `settings.database`, verified the workspace SQLite file at `0003_user_full_name`, opened the source read-only, exclusively created `hostelsphere.pre-0004.backup.db` and ran `sqlite3.Connection.backup`. The complete SQL dump matched in memory and `PRAGMA integrity_check` returned `ok`. File contents were not printed. The `*.db` Git ignore pattern covers the backup.
- `.\.venv\Scripts\python.exe -B -m alembic upgrade 0004_attendance_settings` exited 0. `.\.venv\Scripts\python.exe -B -m alembic current` returned `0004_attendance_settings (head)`.
- A second `.\.venv\Scripts\python.exe -B -` script used the application connection and compared all six domain tables against the backup using their original columns. Results were users 4, rooms 3, complaints 0, hostel_activities 0, fee_ledger 0 and notices 0, with all rows identical. Account, room and allocation values were preserved. The new nullable columns exist, `foreign_keys=1`, `foreign_key_check` returned zero rows and `integrity_check=ok`.
- The developer reported 138 automated tests passed, including attendance regression. The developer did not supply a duration or warning count. Browser camera, geolocation and live PostgreSQL verification remain pending. The shared QR renderer was extracted after that report; attendance's import seam and missing-dependency response remain in place, and this refactor awaits regression execution with the batch.


- The isolated dependency command `.\.venv\Scripts\python.exe -I -B -` imported `qrcode` and `SvgPathImage`, created an SVG from a synthetic training string and parsed the result with ElementTree. It returned `qrcode 8.2: imports and SVG generation passed`. This checks the library independently of any application route.

## Fee Management — agent static inspection

- Reviewed fixed integer-paise rates and confirmed that assessment creation uses the persisted confirmed bathroom type under the student lock, independent of room assignment and sharing capacity. No code updates posted assessment amounts. Existing uniqueness is retained. PostgreSQL uses READ COMMITTED and an assessment row lock followed by a fresh child-payment sum. SQLite uses the shared immediate transaction. Confirmation validates token scope, checks the existing reference prior to expiry for retries, and rechecks the amount and balance before inserting. Live PostgreSQL concurrency is pending.
- The QR uses plain simulation text and carries no bank destination, UPI URI or signed payment token. The signed intent is held in page memory and never stored with the receipt. Intent expiry has one-second timestamp resolution. A restarted process with an ephemeral key or a rotated key rejects existing intents. The simulator has no refund or reversal workflow.
- Roster uses active assigned students. The annual summary aggregates all posted entries scoped to the recorded hostel and selected year. Student ownership survives transfers. A warden selects the academic-year start explicitly. The UI suggests the current calendar year, without defining an annual institutional cutover. Search stays in a request header and the signed cursor includes a keyed digest of the term. Browser review should cover amount entry, partial payments followed by another payment, QR display and receipt refresh.
- The combined static pass parsed 58 Python files and nine templates, checked JavaScript syntax, and matched all five fee method/path pairs to the 39-pair catalogue. Router source checks confirmed protected role dependencies on writes and service delegation. A static UI review caught the need to refresh and retain the payment control after partial confirmation and to keep the generic form CSS from revealing a hidden payment form. The source includes both corrections. No runtime failure is claimed.

## Notice Management — agent static inspection

- Confirmed that the warden's hostel is checked on each notice lookup and rechecked in the write transaction. Draft edits, publication and withdrawal serialize via SQLite's immediate transaction or a PostgreSQL row lock. The approval digest covers notice ID, hostel, title, content, language and AI origin. An updated draft requires approval of the updated digest. Content stays immutable once published. Withdrawal preserves the original approval, publication and content, and records the first withdrawal time.
- Read-only Principal and HOD views expose active publications only. HOD visibility depends on current active membership from the HOD's department in the target hostel. There is no snapshot or per-department targeting field. The assigned warden may approve their own draft. Simultaneous draft edits use last committed values for the fields edited. Publication checks the digest at the point of revision approval. AI receipt verification and published revision workflows are deferred.
- The UI builds notice text with DOM text nodes and retains language metadata. API content is bounded at 200 title characters and 12,000 body characters. All notice writes use the existing CSRF-bearing role dependency. The combined static pass matched all six notice method/path pairs, parsed the template and passed `node --check app/static/js/notices.js`. Staff visibility and browsers have prepared coverage and await execution.

## Gemini features — agent static inspection

### Shared provider

- Google's [Gemini 3.8 Flash model documentation](https://aistudio.google.com/docs/models/gemini-3.8-flash) and [model catalogue](https://aistudio.google.com/docs/models) show the stable ID and structured-output support. The [official SDK release](https://github.com/googleapis/python-genai/releases/tag/v3.9.0) and [versioned package metadata](https://github.com/googleapis/python-genai/blob/v3.9.0/pyproject.toml) confirm Google Gen AI SDK 3.9.0, Python 3.11 or newer and the current Pydantic lower bound of 2.12.5. The workspace's Python 3.12 interpreter reported Pydantic 2.14.4. The SDK was not installed or imported during this task.
- Reviewed the published [SDK types](https://github.com/googleapis/python-genai/blob/v3.9.0/google/genai/types.py) and [SDK reference](https://googleapis.github.io/python-genai/). The lazy async adapter uses the Gemini Developer API, sends a dedicated system instruction and a simple response JSON schema, and disables automatic function calling. The data projection is the sole path for complaint or notice content to reach the adapter. Outgoing payloads contain fixed operational concept labels, category or language and tone codes. No names, identifiers, source prose, raw case records, credentials from content, exact dates, payments or GPS fields enter the user-content payload. The SDK connection sends the configured server key only as provider authentication.
- Provider timeout is 6,500 ms and the application caps each attempt at eight seconds. At most two attempts occur, separated by 250 ms when retryable. Quota is not retried. Local throttling is four requests per account and 30 per worker per minute across both features. A multi-worker global limit, paid service quota and actual endpoint behavior await runtime verification.
- Inputs with a recognized override phrase are rejected locally. Other user prose cannot become system text because only fixed concepts enter the prompt. Local strict validation rejects unexpected fields, duplicate JSON keys, unsupported enum values, wrong scripts, and obvious unsafe text or numeric details. Browser output uses DOM text elements and form values. Factual fidelity, tone, language fluency and distinctions between Hindi and Marathi require human review. Generating from a small vocabulary can omit details or miss general topics. The manual paths remain available.
- The agent parsed 64 Python sources and nine Jinja templates. Both AI JavaScript files passed `node --check`. The route comparison matched both protected JSON route pairs within the 39-pair catalogue. Static inventory confirms six models and four existing migrations. No automated tests or live Gemini requests were executed and the local database was not changed.

### AI Complaint Assistant

- The student route creates only an origin receipt. Editable suggestions must be explicitly approved on the complaint POST before the row and approval timestamp are recorded. The warden solution route does a scoped read, and solution-review checks the signed actor, complaint snapshot and exact suggestion inside the case write transaction. It stores reviewer metadata without changing case status. Solution approvals can be replayed on the same current snapshot, and saving the same suggestion by the same reviewer is idempotent. A changed snapshot requires regeneration.
- During source review the checkbox handler was corrected so checking the approval box no longer clears itself. A response based on stale in-flight form input does not overwrite the current editor. The original complaint description can be retrieved locally or restored to the manual form. No browser outcome is claimed.
- Signed receipts expire after 20 minutes and contain no raw data. Complaint and notice origin receipts support edited text and can be reused by the same scope until expiry. They do not support single-use enforcement. Copying text outside the assisted submission interface has no reliable server-side provenance signal.

### AI Notice Generator

- The server validates the selected language code and basic script and rejects unknown languages. Date, time, fee or policy details cannot be transferred as exact free text to the provider. The optional tone is a fixed choice, and unsupported details remain local for the warden to add to the draft. The script heuristic cannot distinguish Hindi from Marathi or guarantee translation quality.
- The assistant performs no writes. A verified receipt sets the AI origin flag when the warden saves the edited draft. Separate digest-bound approval remains required for publication, including after an edit. The original manual draft can be restored in the editor. Browser verification and live provider work remain pending.

## Automated verification — agent execution evidence

- The developer reported 173 automated passes in 28.22 seconds. The agent independently ran `.\.venv\Scripts\python.exe -B -m pytest tests -q --tb=line --color=no`. The first run encountered Windows staging-folder permissions, with 53 passed and 120 setup errors in 2.59 seconds. Setting a fresh workspace-local `--basetemp` yielded 173 passes, 0 failures and 0 skips in 29.98 seconds, exit 0. This was a test environment issue.
- The browser runner uses isolated, migrated SQLite fixtures, loopback-only Uvicorn, synthetic accounts and masked screenshots. The local server passed its login readiness check. The synthetic HTTP verification used schema revision `0004_attendance_settings` and foreign-key enforcement. The retained database digest matched before and after, and test database directories were discarded. A temporary Git repository independently verified the workspace `.gitignore` rules for `.env` and `.env.example`. The workspace itself has no Git metadata.
- The Playwright install command `.\.venv\Scripts\python.exe -I -B -m pip install 'playwright>=1.50,<2' --retries 0 --timeout 8` reported no matching package. Public index and official wheel retries did not install it. The verified official wheel failed with a Windows outbound connection denial, WinError 10013. Nine workflows were skipped before launch. Native Chrome and Edge headless attempts both exited 2147483651 before returning the login document. No screenshot was produced.
- `.\.venv\Scripts\python.exe -B -m testing.live_gemini` loaded the private configuration without printing it. With Google Gen AI SDK 3.9.0 and model `gemini-3.8-flash`, a single model lookup returned ConnectError. The TCP-only follow-up returned WinError 10013. No provider response or generation was observed. Model availability and an account-side compatible list remain unverified. The run recorded one blocked probe and three skipped workflows in 1.58 seconds. Synthetic authenticated HTTP verified manual complaint and notice fallback with Gemini disabled.
- The agent verified room lookup on the isolated HTTP server. USN lookup returned 200 with the corresponding display name; supplying the actual synthetic student's name to the existing lookup returned 422. This is a scope gap against the latest name-search test request, with no browser result or application change. The original approved USN workflow remains supported.

## Dashboard and room lookup — agent inspection and execution

- The unchanged legacy exact-USN lookup still supports visitor and room callers. Room Management's combined term uses the same HTML route, returns scoped active results, displays names and allocation status, and uses Unicode case folding. The visible cap is 25, in deterministic USN order. Empty terms return validation feedback and unmatched terms render a generic empty view. Allocation and fee writes were not changed.
- The existing dashboard route responds using authenticated server-side scope. Aggregates and chart-free tables come from actual database reads. Student data is personal, warden data uses the assigned hostel, Principal metrics aggregate campus records, and HOD metrics include only active department students and eligible aggregate records. The HOD response excludes hostel-wide capacity, visitor information and individual profiles. Six domain tables and 39 JSON API routes remain.
- Chosen definitions: default fee year is the UTC calendar year, and the dashboard labels the selected academic-year start. Attendance prefers the latest open session per hostel, then the latest started session, and measures absence against the current active relevant roster. Historical enrollment snapshots are outside the current schema. Occupancy counts all allocations into supported configured positions, while student overview counts active students. Student notice rows exclude drafts and withdrawn items.
- Agent regression execution reported 176 passed in 31.17 seconds in disposable workspace-local pytest storage. The final Playwright 1.66.0 run reported 10 passed in 81.77 seconds with no failed or skipped cases. It used isolated per-case SQLite at revision 0004_attendance_settings and captured 10 masked screenshots. Attendance exercised real QR rotation and simulated geolocation. Physical camera and device GPS, live Gemini and live PostgreSQL were not run in this batch. The retained database digest was unchanged.

## Gemini provider and configuration diagnosis

- Compared the developer's two runs at the application layer and confirmed the same failed complaint route. The original provider HTTP/RPC cause remains unrecorded. The current live report remains intact.
- Normal application settings give process variables precedence over the root .env file. The old integration runner independently parsed .env with dotenv and then inserted those values into the isolated process, which could conceal an environment override. The new runner and diagnostic load the same settings path. A disposable SQLite run verified the application received gemini-2.5-flash and both manual workflows passed with the provider disabled. The configuration was left unchanged.
- The installed Google SDK adds the models/ prefix to bare model IDs. Its mocked HTTP transport verified both calls as POST requests to the same v1beta generateContent path. The structured request used the exact application response schema and JSON MIME type with no tools. Google documents structured outputs and the schema properties in use. See the [SDK reference](https://googleapis.github.io/python-genai/) and [structured-output documentation](https://aistudio.google.com/docs/structured-output).
- Runtime evidence establishes a local transport denial only. No provider HTTP, authentication, quota, model or schema result was received by the agent. Sensitive provider text, values and credential fields are excluded from the reports.

### Final regression evidence for the Gemini corrections

The full isolated pytest rerun passed 184 cases in 41.84 seconds, preserving the former 176 cases and adding eight diagnostic cases. Playwright reported 10 passes, 0 failures and 0 skips in 85.91 seconds. OpenAPI matches the approved 39 method/path pairs and the six domain models are present. The retained SQLite checksum matched before and after this task. See [Gemini verification diagnosis](../testing_evidence/GEMINI_DIAGNOSIS.md).


## Gemini API version alignment — agent inspection

- The developer's direct prompt and returned “Hello! How can I help you today?” establish that the SDK-default, hidden-key, plain-generation path worked on `gemini-3.5-flash-lite`. The earlier app diagnostic documented a plain HTTP 400 on forced `v1beta`. No raw key or provider request body was recorded.
- Verified installed SDK 3.9.0 defaults to Developer API `v1` with no process override, and confirmed the application now explicitly selects `v1`. Local case-sensitive key comparison was done in memory and output only booleans. The effective key matches .env, is present and has no surrounding whitespace. The effective model is `gemini-3.5-flash-lite`. Equality between the manually typed key and the stored key was not independently checked.
- Installed-SDK offline transport tests confirmed default and production stable requests target the same `generateContent` URL. The production structured call keeps the JSON schema, system instruction and tool disablement. The controlled stable/legacy plain requests retain identical host, body and timeout header. A synthetic upstream 400 on beta exercises the diagnostic's classification and stop behavior without establishing live provider behavior.
- The diagnostic generated only one attempted live request because sandbox transport failed. The independent TCP attempt returned WinError 10013. Manual fallback passed on isolated SQLite at revision `0004_attendance_settings` with the verified model selected. Use the [official SDK API selection documentation](https://github.com/googleapis/python-genai#api-selection) and [Gemini 3.5 Flash-Lite capabilities](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite) for the version and structured output references.


Final verification reported 186 pytest passes in 52.35 seconds and 10 Playwright passes in 88.34 seconds, with no failures or skips. The approved 39 OpenAPI method/path pairs and six domain tables were checked. The retained SQLite digest remained unchanged. The private .env file was not edited. See [API version comparison evidence](../testing_evidence/GEMINI_VERSION_COMPARISON.md).

## Groq cutover and deployment readiness

- Verified Groq's official model catalogue, strict structured-output documentation and Free-plan limits. Adopted `openai/gpt-oss-20b` as the default without provisioning a service account or enabling billing. The server uses its existing HTTPX requirement, a fixed HTTPS Groq origin and closed schemas. Requests include only operational concepts. Response content and provider errors stay out of diagnostic logs. The adapter rejects tool calls, refusals, truncation and malformed results. Existing local validation, role/scope checks, CSRF, human approval and manual workflows remain.
- The adapter enforces a 6.5-second HTTPX timeout and an eight-second application deadline per attempt, with at most two attempts for eligible transient failures. Existing per-account/per-worker throttling remains. The live runner caps provider calls at nine and stops the live workflows if model, plain generation or strict JSON checks fail. It uses synthetic records on separate temporary SQLite databases. The mock-provider workflow verified notice release in all four languages as well as complaint and solution approval.
- Agent verification: 192 regressions passed in 45.78 seconds. Ten headless Chromium workflows passed in 84.41 seconds. The Groq runner passed manual fallback and skipped nine live checks because GROQ_API_KEY was unset. A separate TCP-only connection check to api.groq.com received WinError 10013. No account-side availability or real generated text was observed.
- Dependency checking passed with no declared version mismatches. The scoped exact-value and token-shape scan found no matches and verified .env ignore behavior using temporary Git metadata. There is no repository metadata in the project directory, so index and history scanning remain separate. Bandit is absent, the package installation attempt failed in the restricted environment, and no Bandit security result is claimed.
- Offline PostgreSQL Alembic compilation passed through revision 0004_attendance_settings. The free Render Blueprint specifies an explicit startup command, disabled auto-deploy and the plain-text /healthz route. Static critical-field checks and health behavior tests passed. The YAML parser was absent in this environment, so no platform validation result is claimed. Confirmed 39 OpenAPI JSON pairs and six model tables. The retained SQLite digest matched before and after verification. Supabase, PostgreSQL transaction behavior, and hosted HTTPS remain unverified.


## Final QA defect correction inspection

Confirmed that opening account edits performs the existing authorized read and checks the selected account before showing values. Dialog close paths perform no write. Save refreshes the selected persisted response. The scoped navigation grid keeps the shared flex controls unchanged. Receipt shaping receives text via stdin and uses a fixed local script, bounded execution and bundled licensed fonts. The child is not given application environment secrets. Receipt authorization, transaction data and ledger separation were preserved and exercised. Production build now checks the font runtime without connecting to a database. Node is a runtime dependency, and unsupported glyphs cause a safe receipt error instead of substituted text. No new schema or access rules. Agent inspection and local evidence only.


## Deployed portal redesign inspection

Agent inspection matched GitHub main to `bdba648` and verified a clean independent checkout outside OneDrive. Shared form rules and duplicate shell styles caused inconsistent layouts. The new navigation applies at the template layer. Checked that retired HTTP paths still require authorization and CSRF and cannot reach writes, attendance uses the existing QR/GPS verification, and complaint student details are projected only within the recorded hostel. The existing visitor contract already had no language field. No production database access or migration was performed. Human acceptance is pending.


## Notice AI validation correction inspection

Agent inspection verified that the notice code still uses the scoped Warden dependency, existing CSRF checks, structured output and a signed draft receipt. Private input checks precede egress. Provider and validation logs contain categories and attempt numbers only. Unsafe or private output is rejected without resending the request. Authentication and quota failures are not retried. No Vue, Jinja or browser application control was changed. Calendar formats beyond the tested numeric forms and the full meaning of prose still require a warden review before publication.
