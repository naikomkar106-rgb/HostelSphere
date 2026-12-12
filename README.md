# HostelSphere

The final UAT release adds scheduled attendance, active academic years, responsive role pages, targeted notices and HostelSphere Pay. Demo UPI and QR checkout both use the existing ledger, and all receipts are demonstrations. Follow the [staged Render runbook](docs/DEPLOYMENT.md#final-uat-release-on-render) before pushing or mapping hosted records. Attendance decodes camera frames locally using the vendored jsQR distribution. The upstream Git blob is `99ea9df26907009e5553233ffe03c529c1521739`. The license is included. [jsQR upstream](https://github.com/cozmo/jsQR)

HostelSphere is a FastAPI and Jinja2 hostel management system with nine domain tables, including account audit history and durable sandbox orders. It supports local SQLite and PostgreSQL through Alembic. The Admin release is prepared for review ahead of hosted migration.

## Local setup after approval

Use Python 3.11 or 3.12 from the project directory in PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

With no environment file the development database defaults to a relative SQLite file. Schema creation is an explicit migration. The application does not seed, migrate or connect to a database at startup. Alembic owns the schema and its own revision bookkeeping table.

Set `ENABLE_DEMO_SEED=true` only for a migrated local SQLite copy. Run `python -m app.seed_demo` using the virtual environment and enter an operator-chosen password at the hidden prompt. The same password is used for the four synthetic accounts in that run, with independent bcrypt salts. Repeated runs preserve existing hashes and account assignments. The student is intentionally unallocated. Use a disposable database for local verification. The initial revision's downgrade refuses a populated schema.

Install Node.js and make `node` available on `PATH` for simulated PDF receipts and their tests. Receipt shaping is local. The [receipt assets](app/core/receipt_assets/README.md) include the licensed fonts and HarfBuzz bundle. The Render build checks all three bundled fonts before the service starts.

After approval, run `python -m pytest` using the virtual environment. The prepared suite uses temporary SQLite files and produces PostgreSQL migration SQL in memory. It opens no PostgreSQL connection.

## Configuration and planned hosting

For Supabase use a PostgreSQL connection URL via `DATABASE_URL` and the psycopg driver. Production requires an explicit PostgreSQL URL with TLS, canonical `HOSTEL_CODES` and `DEPARTMENT_CODES` lists, and an operator-managed `JWT_SECRET` of at least 32 bytes. Keep demo seeding disabled. Configure real secrets through the hosting environment.

### Optional AI assistance

`GROQ_MODEL` defaults to `openai/gpt-oss-20b`. Set `GROQ_API_KEY` privately for a Groq Free-plan project to enable assistance. The existing HTTPX dependency is sufficient. Manual complaint and notice workflows are available with no key. The optional notice assistant sends a locally screened public instruction with the output language and writing style. Do not enter personal or private information. Review the generated draft before explicitly approving publication. Complaint workflows are manual. New attendance is student QR/GPS only. See [Groq structured output](https://console.groq.com/docs/structured-outputs) and [the provider decision](docs/adr/ADR-004-ai-provider-selection.md).

See [deployment readiness](docs/DEPLOYMENT.md) for the free Render Blueprint, environment, database migration sequence and `/healthz` check. Live migration, connectivity and deployment require separate authorization.

The developer verified 192 regression cases, 10 Chromium workflows and 10 live Groq checks with `openai/gpt-oss-20b`. The direct Bandit scan found zero issues in 3,658 application lines. See the [verification summary](testing_evidence/REPORT.md). Raw test reports, screenshots, retained databases and local credentials remain outside Git.

## Database and service boundaries

The ORM uses aware UTC at its boundary and persists naive UTC consistently. Seed and future application writes use the configured session factory to validate scope codes. Bulk SQL or maintenance paths must respect the same allowlists, actor rules and history constraints. FK and row checks cannot prove actor role, ownership, cross-row state, capacity or aggregate balances.

Later services must serialize student, room, complaint, visit and assessment mutations using PostgreSQL row locks or SQLite immediate write transactions, as detailed in the [database specification](docs/DATA_MODEL_SPEC.md). Lock the relevant parent before reading availability or outstanding balances. Append complaint and visitor audit records atomically alongside applicable changes. Routers must delegate; repositories own persistence.

The [foundation test designs](engineering_log/TEST_DESIGN_RECORDS.md) and [static inspection](engineering_log/INSPECTION_RECORDS.md) describe prepared cases and verification limits.

## Authentication

The source includes a login page at `/login` and role-specific landing views. The approved manifest adds `PyJWT>=2.15.1,<3` for signing and validation and `httpx>=0.28.1,<1` for tests using ASGI transport. Application startup and migration execution require separate authorization.

Configure `AUTH_PUBLIC_ORIGIN` to the public HTTPS origin in production. With no JWT secret in local development, a new signing key is generated at app startup and local sessions expire on restart. The Phase 2 account-status migration is `0002_user_is_active`. Both login and authenticated requests read `users.is_active` from the database. Apply the migration only after execution is authorized.

JSON writes require same-origin proof through Origin or Referer. Authenticated writes also require a session-bound `X-CSRF-Token`. The local UI submits JSON using JavaScript. `POST /api/v1/auth/logout` clears the browser cookie. Logout alone does not revoke a copied token. Password, activation, identifier, role and scope changes revoke all sessions for the affected account. The login limit is five attempts per source IP per minute per process. Confirm trusted proxy settings and a shared limit before scaling to multiple workers.

## Account status maintenance

Administrators manage account status through **Dashboard → User Management**. Some legacy accounts have no email and can continue signing in with their identifiers. Users select Student, Staff or Administrator before signing in with their ID or registered email.

Wardens open **Add Student** from their dashboard. They enter the student's name, SRN or USN, email and department. Hostel is fixed to the warden's assignment. The student can enter a password privately. Subsequent changes go to the administrator after external verification. Everyone can change their own password with their current password. Account deactivation, credential resets and role/scope changes invalidate previous sessions, including after reactivation.

For an authorized local bootstrap, configure a private file with a disposable SQLite target, disable demo seeding, and run these commands. From PowerShell you can use the project virtual environment's Python in place of `python`. Choose your own private password at the prompt.

~~~powershell
python -m alembic upgrade 0005_account_management
python -m app.provision_admin --env-file .env
~~~

The migration uses the normal settings precedence (process environment overrides `.env`). Confirm it points to the same database explicitly selected with `--env-file`. Sample fictional names for optional local accounts are Anaya Example (Student), Rohan Example (Warden), Mira Example (Principal), and Dev Example (HOD). Use only fictional test identities and addresses under `example.test`. For the hosted release, follow the [account rollout runbook](docs/DEPLOYMENT.md#account-management-rollout) and [role permissions](docs/ROLE_AUTHORIZATION.md).
