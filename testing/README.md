# Local verification runners

From the workspace root, use the existing Python virtual environment.

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r testing\requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -B -m testing.browser_workflows
~~~

The browser runner supports --case and --channel. Each case starts its own loopback server with a migrated disposable SQLite database and synthetic accounts. Attendance uses the actual server QR token with simulated browser location. Physical camera scanning and location accuracy require device tests.

## Groq verification

Configure GROQ_API_KEY privately in the process environment or ignored .env using a Free-plan project key. Retain GROQ_MODEL=openai/gpt-oss-20b unless a different strict-output model is approved. Then run:

~~~powershell
.\.venv\Scripts\python.exe -B -m testing.live_groq
~~~

The runner checks model availability, plain text and strict JSON in order. It then exercises complaint drafting, solution review and all four notice languages, with no more than nine provider requests. A failed preflight prevents live workflows. The runner independently verifies manual fallback in isolated SQLite. Reports omit key values, provider bodies and generated text. Historical Gemini command names now print retirement notices.

## Security verification

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r testing\audit-requirements.txt
.\.venv\Scripts\python.exe -B -m testing.security_review
~~~

The audit checks installed dependency integrity, scans scoped text for secret exposure without reporting values, verifies Git ignore rules and runs Bandit on application and migration code when installed. Audit output and masked screenshots are under [testing_evidence](../testing_evidence/REPORT.md).
