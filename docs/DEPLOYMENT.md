# Deployment readiness

## Final UAT release on Render

Production was previously reported at `0005_account_management` with five active accounts. Remote `main` already includes health compatibility commit `06151fd`. Confirm Render serves that release before migrating. Keep automatic deployment enabled. Verify the actual production revision privately at rollout time. The operator reported successful backup and restoration, a local PostgreSQL 0006 migration and a 12-field scope-map rehearsal. The free Blueprint uses an operator-run migration. [Render deploys](https://render.com/docs/deploys)

### 1. Verify a backup

Use a private production shell with the approved TLS URL and application settings. Configure private libpq services named `hostelsphere-production` and `hostelsphere-restore-check`. The latter must point to an empty disposable non-production database. Coordinate a quiet period for institutional writes. Rotate any credentials previously disclosed outside approved storage. A local scan cannot establish hosted credential history.

~~~powershell
$backup = Join-Path ([IO.Path]::GetTempPath()) ('hostelsphere-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.dump')
pg_dump --no-password --format=custom --file=$backup --dbname='service=hostelsphere-production'
pg_restore --list $backup
pg_restore --exit-on-error --no-password --no-owner --no-privileges --dbname='service=hostelsphere-restore-check' $backup
.\.venv\Scripts\python.exe -m alembic current
~~~

Check each exit code. Compare the restored schema, revision, five active accounts, account count and ledger counts privately. Do not print password hashes or place the backup in Git.

### 2. Publish the health-only compatibility release

First check `git fetch origin main` and `git merge-base --is-ancestor 06151fd origin/main`. If the compatibility commit is present, verify the matching Render deploy and continue to step 3. The following compatibility-only publication procedure applies only to a legacy branch that lacks the commit.

~~~powershell
$workspace = (Get-Location).Path
$compat = Join-Path (Split-Path $workspace) 'HostelSphere-health-expansion'
git fetch origin main
git worktree add -b rollout/health-expansion $compat origin/main
git -C $compat apply --check (Join-Path $workspace 'docs/deployment-expand-health.patch')
git -C $compat apply (Join-Path $workspace 'docs/deployment-expand-health.patch')
$blueprint = Join-Path $compat 'render.yaml'
(Get-Content -Raw -LiteralPath $blueprint).Replace('autoDeployTrigger: "off"', 'autoDeployTrigger: commit') | Set-Content -LiteralPath $blueprint
git -C $compat add -- app/main.py render.yaml
git -C $compat diff --cached
git -C $compat commit -m 'Accept additive HostelSphere schema during rollout'
git -C $compat push origin HEAD:main
~~~

Wait for the compatibility deploy to be live and healthy. Include both the old codes and the canonical codes in Render's environment for the transition. Wait for any environment-triggered redeploy to become healthy. [Render Blueprint](https://render.com/docs/blueprint-spec)

### 3. Apply additive migration and reviewed mapping

Return to the UAT checkout. In the authorized private production shell, run the migration before pushing the new app. Revision 0006 creates two tables, adds a nullable notice field and adds a search index. It assigns no account scopes.

~~~powershell
.\.venv\Scripts\python.exe -m alembic upgrade 0006_hostel_operations
.\.venv\Scripts\python.exe -m alembic current
$map = Join-Path ([IO.Path]::GetTempPath()) 'hostelsphere-scope-map.json'
.\.venv\Scripts\python.exe -m app.map_hostel_scopes --from-environment --inventory | Set-Content -LiteralPath $map -Encoding UTF8
~~~

Fill each `to` value using independently verified institutional assignments. Canonical hostels are `SHARADA-GIRLS,ANUJ-BOYS`. Canonical departments are `CSE,CS-AI,CHEMICAL,MECHANICAL,CIVIL,EC,EE,BIOMEDICAL`. Map accounts, rooms and linked history consistently. Two conflicting room numbers or linked records require institutional review. Never infer an assignment from a name or demo code. Rehearse the same map against the migrated restore before allowing production execution.

~~~powershell
.\.venv\Scripts\python.exe -m app.map_hostel_scopes --from-environment --map $map
.\.venv\Scripts\python.exe -m app.map_hostel_scopes --from-environment --inventory
~~~

Confirm the target before entering the required phrase. Mapping enforces exact inventory coverage, unchanged protected account fields and matching linked hostel scopes in one transaction. Require empty inventory following the operation. Keep the map private and recheck it after the old workers drain. If newer legacy rows exist, verify and apply the additional assignments before reopening writes.

### 4. Push the reviewed UAT release

Set the final canonical allowlists in Render, retain HTTPS `AUTH_PUBLIC_ORIGIN`, and keep demo seeding disabled. Keep auto-deploy enabled. Review staged files carefully and resolve any rebase conflict in favor of the final app's 0006 readiness check. Never force-push.

~~~powershell
git switch -c rollout/final-uat
git status --short
git add -- .env.example render.yaml app migrations tests testing testing_evidence/REPORT.md docs engineering_log PROJECT_SPEC.md README.md
$staged = git -c core.quotePath=false diff --cached --name-only --diff-filter=ACMR
$unsafe = $staged | Where-Object {
  $_ -ne '.env.example' -and $_ -match '(?i)(^|/)(\.env[^/]*|\.venv|venv|__pycache__|\.pytest_cache|\.auth|\.secrets)(/|$)|\.(env|key|pem|pfx|sql|bak|backup|dump|zip|log|db|sqlite3?)([.-]|$)|(^|/)(screenshots|qa_corrections|final_qa)(/|$)|^testing_evidence/(?!REPORT\.md$|GROQ_CUTOVER\.md$)|(^|/)(storage[-_]state|auth-state)[^/]*\.json$'
}
if ($unsafe) { $unsafe; throw 'Remove private artifacts from the staging area before continuing.' }
.\.venv\Scripts\python.exe -B -m testing.security_review
if ($LASTEXITCODE -ne 0) { throw 'Review failed. Stop before publishing.' }
git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw 'Review the staged diff before publishing.' }
git diff --cached --stat
git commit -m 'Complete HostelSphere UAT release and sandbox checkout'
git fetch origin main
git rebase origin/main
git push origin HEAD:main
~~~

The correction batch adds no Alembic revision. The final UAT release still requires 0006 and verified canonical scope mapping. The receipt renderer uses Node and bundled assets. The Blueprint runs a database-free PDF smoke test with Latin, Devanagari and Kannada data to verify the Render runtime has the required assets. [Render native runtimes](https://render.com/docs/native-runtimes)

Watch Render through the new healthy release. Verify revision, role access, scope, physical-device attendance and supervised sandbox checkout on authorized hosted test identities. Avoid recording test payments against real students.

~~~powershell
Invoke-WebRequest -UseBasicParsing 'https://hostelsphere-wixt.onrender.com/healthz' | Select-Object StatusCode
.\.venv\Scripts\python.exe -m app.map_hostel_scopes --from-environment --inventory
~~~

Resume ordinary writes after the old release drains and scope verification passes. A code rollback should use 0006-compatible code. Restoring a backup can discard payments and audit events written after the backup and requires operator reconciliation.

## Historical deployment instructions

The final UAT rollout above supersedes these initial deployment and Admin-provisioning steps for the existing hosted service.

The developer reported an existing Render deployment and Supabase schema revision 0004. The Admin release, production migration and hosted provisioning still require separate authorization. The free Render [Blueprint](../render.yaml) builds the Python app, previously documented auto-deployment as off, and points the platform health check at /healthz. That plain-text operator endpoint checks database connectivity without exposing connection details or adding a versioned JSON route. [Render Blueprint](https://render.com/docs/blueprint-spec) · [Render health checks](https://render.com/docs/health-checks)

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

1. This historical sequence describes the 0005 account-management release. For the current release, follow the final UAT sequence above and keep auto-deploy enabled. The operator reported that the deployed Render service currently auto-deploys on commits. Verify the live service setting separately from the Blueprint. Rotate any previously exposed database credentials, signing secret, AI keys or other access credentials before issuing hosted accounts. Refresh dependent service settings and check that the old secrets no longer authorize access.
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


## Portal redesign rollout from bdba648

The developer reported the deployed app at `bdba648` and production at revision `0006_hostel_operations`. This candidate adds no migration. Verify the active Render release and the database revision through the established private operator procedure. Keep Render auto-deploy enabled and confirm the Blueprint continues to gate readiness on revision 0006 and run the multilingual PDF build smoke test. Rotate any previously exposed credentials before approving the rollout. Keep the automatic demo seed disabled.

From the verified checkout outside OneDrive, review the candidate before staging. Run these read-only Git checks with network access from the operator terminal.

~~~powershell
git fetch origin refs/heads/main:refs/remotes/origin/main
git rev-parse HEAD origin/main
git diff --check
git status --short
git diff --stat
git check-ignore --no-index .env hostelsphere.db backup.dump .venv/Scripts/python.exe testing_evidence/redesign-after/visual/sign-in-390-visual.png
~~~

Confirm the baseline is still approved. If main has advanced, review the differences in a fresh clean checkout before proceeding. Stage only reviewed source, tests, specifications, engineering records and curated evidence summaries. Verify `git diff --cached --name-only` and `git diff --cached --check`. Keep full reports, screenshots, secrets, database files, backups and scratch artifacts outside Git.

Only after operator approval, commit and push using the same reviewed release procedure above. No Alembic upgrade is needed when production confirms 0006. After the automatic Render deployment, verify `/healthz`, the deployed commit, rendered pages and role access, and perform narrowly scoped hosted checks of the notice assistant, attendance and simulated checkout with separately authorized synthetic identities.
