# Groq Cloud cutover verification

Groq Cloud is the active provider. HostelSphere uses HTTPX and openai/gpt-oss-20b with strict JSON Schema. The human ended Gemini debugging after a successful direct response and repeated application HTTP 400. The earlier diagnostic evidence remains intact. See [ADR-004](../docs/adr/ADR-004-ai-provider-selection.md).

| Check | Result |
| --- | --- |
| pytest | 192 passed in 45.78 seconds, zero failures or skips |
| Chromium | 10 workflows passed in 84.41 seconds, zero failures or skips |
| Model and live generation | Nine live checks skipped because GROQ_API_KEY is unset. A keyless TCP check reported Windows error 10013. |
| Manual fallback | Passed on isolated SQLite at 0004_attendance_settings |
| Dependencies | pip check passed. Every declared project dependency is within its installed range. |
| Secret exposure | The scoped scan reported no configured-secret or token-shape matches. Ignore testing confirmed that .env is excluded and .env.example is eligible. Git index/history verification awaits a Git checkout. |
| Bandit | Blocked because package installation was unavailable. No severity count is recorded. |
| PostgreSQL | Offline Alembic SQL compiled through 0004_attendance_settings. Live PostgreSQL transactions remain pending. |
| Deployment | Free Render Blueprint, production settings, health check and migration runbook prepared. Platform validation and hosted verification remain pending. |

The retained SQLite file was unchanged. The OpenAPI inspection found 39 JSON method/path pairs and six domain models. PostgreSQL compilation added no application tables; the seven CREATE TABLE statements include Alembic's revision table. The plain-text health route is outside the JSON catalogue.

- [Groq runner result](live-groq.json)
- [Regression output](groq-regression.txt)
- [Chromium report and screenshots](browser-results.json)
- [Security audit](security-audit.json)
- [Offline PostgreSQL migration SQL](postgresql-offline.sql)
- [Deployment runbook](../docs/DEPLOYMENT.md)
