# Project: HostelSphere

## Project Context
- Smart Hostel Management System.
- Academic project for AI-Assisted Software Development (AISD).
- Institution: KLE Technological University, Belagavi.
- Development must follow a structured, human-supervised engineering process.

## Development Rules
1. Do not start implementation without human approval.
2. Develop one module at a time.
3. Explain proposed changes before implementing them.
4. Identify and document all silent decisions.
5. Follow the six-element prompting framework: Signature, Business Rules, Field Specification, Error Conditions, Edge Cases and Exclusions.
6. Maintain separation between routers, services, repositories and models.
7. Inspect generated code before executing it.
8. Never fabricate test results, debugging records, approvals or timestamps.
9. Maintain actual development prompts and engineering evidence.
10. Do not delete or overwrite existing files without approval.

## Technology Stack
- Backend: Python, FastAPI.
- Frontend: HTML, CSS, JavaScript, Jinja2.
- UI: KLE institutional design.
- ORM: SQLAlchemy.
- Local database: SQLite.
- Cloud database: Supabase PostgreSQL.
- Authentication: JWT and bcrypt.
- AI integration: Groq Cloud through HTTPX.
- Testing: Pytest.
- Security scanning: Bandit.
- Database migrations: Alembic.
- Deployment: Render and Supabase.
- Version control: Git and GitHub.

## Engineering Documentation
Maintain Prompt Records, Inspection Records, Test Design Records, Debugging Logs, Review Records, Architecture Decision Records, Agentic Session Configuration Records and AI-use Disclosure.

## Security Rules
- Never hardcode API keys or credentials.
- Use environment variables.
- Enforce role-based authorization.
- Validate all user inputs.
- Protect student personal information.
- Require human approval before publishing AI-generated content.

## Deployment Rules
- Support SQLite for local development.
- Support PostgreSQL through DATABASE_URL for cloud deployment.
- Prepare the application for Render deployment.
- Do not deploy or connect external accounts without approval.
