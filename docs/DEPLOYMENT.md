# Deployment readiness

The developer reported an existing Render deployment and Supabase schema revision 0004. The Admin release, production migration and hosted provisioning still require separate authorization. The free Render [Blueprint](../render.yaml) builds the Python app, leaves auto-deployment off, and points the platform health check at /healthz. That plain-text operator endpoint checks database connectivity without exposing connection details or adding a versioned JSON route. [Render Blueprint](https://render.com/docs/blueprint-spec) · [Render health checks](https://render.com/docs/health-checks)

## Production environment

| Variable | Production value |
| --- | --- |
| APP_ENV | production |
| DATABASE_URL | TLS-enabled Supabase PostgreSQL connection URL. Prefer certificate and hostname verification with sslmode=verify-full and the appropriate CA. Configure a compatible direct or session pooler URL for migrations. |
| JWT_SECRET | Private signing secret of at least 32 bytes |
| HOSTEL_CODES, DEPARTMENT_CODES | Explicit approved uppercase allowlists |
| AUTH_PUBLIC_ORIGIN | Canonical public HTTPS origin, without a trailing path |
| ENABLE_DEMO_SEED | false |
| PORT | Render-injected port |
| GROQ_MODEL | openai/gpt-oss-20b, or another explicitly approved strict-output model |
| GROQ_API_KEY | Optional private key from a Groq Free-plan project. Leave unset for manual operation. |

Render handles public HTTPS. Production authentication sets the Secure and HttpOnly cookie attributes, and the application checks authenticated write origins against AUTH_PUBLIC_ORIGIN. Keep proxy header trust limited to the hosting topology. Production requires PostgreSQL with TLS, a private JWT signing secret and demo seeding disabled. Supply secrets through Render and the private migration environment. Verify the target database contains no demo accounts before accepting user traffic. The live verification fixture uses only disposable SQLite and synthetic accounts.

## Migration and startup sequence

1. After approval, configure a private migration environment with the target DATABASE_URL, production scope variables and credentials. Confirm the target and take the approved backup.
2. On the reviewed checkout, run the following commands using the authorized production connection. Resolve migration errors before starting the service.

~~~text
python -m alembic current
python -m alembic upgrade head
python -m alembic current
~~~

3. Apply the Blueprint and verify that the service binds to the Render port. The free Blueprint does not run migrations on build or startup. Render's pre-deploy command is available on paid web services. [Render deploys](https://render.com/docs/deploys)
4. Verify /healthz and the expected migration revision, Secure cookie behavior under HTTPS, and authorized features with suitable non-demo test accounts. Verify Groq separately with a Free-plan project key if AI is enabled.

The production readiness check verifies both database connectivity and the expected schema revision. Account-level session revocation supersedes the old reactivation behavior. Review per-process rate limits before adding workers. Live PostgreSQL migration and concurrency remain pending.

## Account management rollout

1. Keep auto-deploy paused while staging this release. The operator reported that the deployed Render service currently auto-deploys on commits. Verify the live service setting separately from the Blueprint. Rotate any previously exposed database credentials, signing secret, AI keys or other access credentials before issuing hosted accounts. Refresh dependent service settings and check that the old secrets no longer authorize access.
2. Back up the target and verify recovery. In the reviewed release checkout, use a private production shell with the explicit TLS-enabled `DATABASE_URL`, expected `APP_ENV=production`, allowed hostel and department codes, and `ENABLE_DEMO_SEED=false`. Confirm the target and that Alembic reports `0004_attendance_settings` before migration. Run the upgrade before allowing the new app to start.

~~~powershell
python -m alembic current
python -m alembic upgrade 0005_account_management
python -m alembic current
~~~

3. Verify existing record counts, role/scope data, allocations and foreign-key relationships against the backup without dumping credentials. Defer any Admin/account operations until the old release is drained. Revision 0005 preserves all columns used by the old code and provides defaults for legacy inserts. The old code lacks the version checks and the Admin role. For the free Render plan, migrate from the private shell before triggering the reviewed deploy. Paid Render web services can use the migration as a pre-deploy command. [Render deploy steps](https://render.com/docs/deploys)
4. Verify that the new service reports healthy at `/healthz`, confirms the expected HTTPS origin, and issues Secure, HttpOnly cookies. In the same private production environment, the authorized operator provisions the first Admin interactively:

~~~powershell
python -m app.provision_admin --from-environment
~~~

Type the requested confirmation only after checking the target type. Supply a verified staff ID, name and email. Enter the password and its confirmation in a private terminal. The command requires an explicit target, the current schema, and disabled demo seeding. It refuses repeated bootstrap creation. Verify Admin sign-in and use User Management for staff onboarding and for audited corrections. Wardens then handle student registration.
5. If a code rollback is necessary before account operations, retain the additive database revision after review. After accounts or audits exist, plan recovery with the verified backup and preserve any account changes and audit history. The migration intentionally offers no destructive automatic downgrade. Production writes and Postgres concurrency need separate execution approval and evidence.

## Developer acceptance and publication

The developer verified 10 live Groq checks in 9.7 seconds with `openai/gpt-oss-20b`. The checks included all four notice languages and manual fallback. Dependency integrity passed, and the 154-file secret scan reported zero findings. The direct Bandit run covered 3,658 application lines and reported zero findings, skipped files and `#nosec` exclusions.

Keep `.env`, private keys, SQLite files and backups, virtual environments, caches, and raw testing artifacts outside Git. The initial commit includes the reviewed documentation summaries and placeholder environment template. Before hosting, obtain separate approval, configure the target PostgreSQL connection and private JWT secret, set the canonical HTTPS origin and scope allowlists, and run the migration and live verification sequence above. A Groq key is optional for production when manual workflows suffice.
