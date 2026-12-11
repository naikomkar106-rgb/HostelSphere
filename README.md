# HostelSphere

Phase 1 provides the FastAPI entry point, configuration, six SQLAlchemy tables, Alembic baseline and an opt-in synthetic account seed. Phase 2 adds authentication and a follow-up account-status migration. Run setup or upgrade commands only after execution is authorized.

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

After approval, run `python -m pytest` using the virtual environment. The prepared suite uses temporary SQLite files and produces PostgreSQL migration SQL in memory. It opens no PostgreSQL connection.

## Configuration and planned hosting

For Supabase use a PostgreSQL connection URL via `DATABASE_URL` and the psycopg driver. Production requires an explicit PostgreSQL URL with TLS, canonical `HOSTEL_CODES` and `DEPARTMENT_CODES` lists, and an operator-managed `JWT_SECRET` of at least 32 bytes. Keep demo seeding disabled. Configure real secrets through the hosting environment.

### Optional AI assistance

`GROQ_MODEL` defaults to `openai/gpt-oss-20b`. Set `GROQ_API_KEY` privately for a Groq Free-plan project to enable assistance. The existing HTTPX dependency is sufficient. Manual complaint and notice workflows are available with no key. Groq receives only fixed operational concepts derived locally, along with the selected language and tone for notices. Add precise facts locally and review the wording before approval. See [Groq structured output](https://console.groq.com/docs/structured-outputs) and [the provider decision](docs/adr/ADR-004-ai-provider-selection.md).

See [deployment readiness](docs/DEPLOYMENT.md) for the free Render Blueprint, environment, database migration sequence and `/healthz` check. Live migration, connectivity and deployment require separate authorization.

The developer verified 192 regression cases, 10 Chromium workflows and 10 live Groq checks with `openai/gpt-oss-20b`. The direct Bandit scan found zero issues in 3,658 application lines. See the [verification summary](testing_evidence/REPORT.md). Raw test reports, screenshots, retained databases and local credentials remain outside Git.

## Database and service boundaries

The ORM uses aware UTC at its boundary and persists naive UTC consistently. Seed and future application writes use the configured session factory to validate scope codes. Bulk SQL or maintenance paths must respect the same allowlists, actor rules and history constraints. FK and row checks cannot prove actor role, ownership, cross-row state, capacity or aggregate balances.

Later services must serialize student, room, complaint, visit and assessment mutations using PostgreSQL row locks or SQLite immediate write transactions, as detailed in the [database specification](docs/DATA_MODEL_SPEC.md). Lock the relevant parent before reading availability or outstanding balances. Append complaint and visitor audit records atomically alongside applicable changes. Routers must delegate; repositories own persistence.

The [foundation test designs](engineering_log/TEST_DESIGN_RECORDS.md) and [static inspection](engineering_log/INSPECTION_RECORDS.md) describe prepared cases and verification limits.

## Phase 2 authentication preview

The source includes a login page at `/login` and role-specific landing views. The approved manifest adds `PyJWT>=2.15.1,<3` for signing and validation and `httpx>=0.28.1,<1` for tests using ASGI transport. Application startup and migration execution require separate authorization.

Configure `AUTH_PUBLIC_ORIGIN` to the public HTTPS origin in production. With no JWT secret in local development, a new signing key is generated at app startup and local sessions expire on restart. The Phase 2 account-status migration is `0002_user_is_active`. Both login and authenticated requests read `users.is_active` from the database. Apply the migration only after execution is authorized.

JSON writes require same-origin proof through Origin or Referer. Authenticated writes also require a session-bound `X-CSRF-Token`. The local UI submits JSON using JavaScript. `POST /api/v1/auth/logout` clears the browser cookie. There is no server-side revocation of a copied token. The login limit is five attempts per source IP per minute per process. Confirm trusted proxy settings and a shared limit before scaling to multiple workers.

## Account status maintenance

Each activation or deactivation requires explicit human authorization and an authorized database operator. There is no administrator role or account-management endpoint.

1. Before upgrade in each deployment, inventory the retired `INACTIVE_ACCOUNT_IDS` setting. If accounts are blocked, map the approved IDs to existing users and set those rows to false after the migration but before switching authentication sources. The local configuration check found no such IDs.
2. Confirm the database and revision. Resolve the target by unique USN or staff ID and verify its ID, role and current state. In a transaction, use a parameterized update restricted to that ID and expected current state to set `is_active` to false for deactivation or true for activation. Confirm exactly one updated row before committing.
3. Verify the committed flag and record approval, operator, scope and result. Keep credentials and hashes out of maintenance logs. Preserve inactive status before planning any downgrade.

**Academic prototype only:** A token is denied while its account is inactive. After reactivation, a previously issued, unexpired token can work again if the signing key and account binding still match. The developer accepted this limitation for the prototype. Before production use, persist a per-account revocation version and advance it atomically on deactivation. Include it in issued JWTs and check it on each authenticated request so reactivation cannot restore an old session.
