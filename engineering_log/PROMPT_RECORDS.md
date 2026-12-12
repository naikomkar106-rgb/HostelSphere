# Prompt Records

## Final UAT correction batch

The developer authorized a consolidated implementation for responsive role workflows, canonical hostels and departments, academic year, dated attendance, notice prompts, account search, and a persistent simulated QR checkout. The developer reported five active production accounts and revision 0005. The current conversation contains the detailed acceptance criteria. Production migration, configuration changes, commit and push are outside agent execution.

## Administrator and user management authorization

The developer reported the hosted app has no provisioned accounts after deploying revision `0004_attendance_settings`. The current conversation records authorization for the fifth role, administrator account management, scoped warden student registration, email login, session revocation, operator bootstrap, forward migration, isolated verification and deployment documentation. Email integrations remain excluded. The developer prohibited push, Render deployment, hosted migration and modification of retained databases. Reported pre-change baseline: 192 regression cases, 10 Chromium workflows and 10 live Groq checks. The detailed source is the current developer message headed “Administrator Role and User Account Management.”

## Requirements clarification and approval

- Approval date: **2026-12-10** (Asia/Kolkata, workspace local date). The approval is the human message reproduced below.
- Sequence: The human supplied the baseline requirements and requested a separate list of ambiguities. The assistant recorded eleven areas in Section 10. The human requested options and recommendations, then supplied final decisions for D01–D11.
- **Accept** means the approved policy agrees with the recommendation. **Modify** means the approval changes, adds, or leaves open some element of the recommendation.
- The human did not state reasons for the modifications. The comparison below records the observed differences behind each classification. It does not attribute motives to the human.

## Original recommendations and approval comparison

The approved wording for each ID appears verbatim in the approval prompt below and in Section 10 of the specification.

| ID | Original recommendation | Classification | Basis for classification |
| --- | --- | --- | --- |
| D01 | Use institutional email for staff and USN for students. Give a designated administrator control over provisioning, role and scope assignments, resets, and deactivation. Start with one role per account. | Modify | Unique staff IDs replace email. Demo seeding was added and an extra administrator role was excluded. Account lifecycle ownership remains open. |
| D02 | Centralize assignments. Give the Principal read-only campus totals and HODs read-only access to basic hostel records for their department. Wardens manage their assigned hostels. | Modify | Approval states student ownership, assigned-hostel management and campus-wide and department-level read-only access. It leaves assignment ownership and individual record scope open. |
| D03 | Filter by room preference and available capacity. Break ties by request time, then USN. Have wardens confirm allocations and transfers. Prohibit over-capacity assignments. | Modify | Preference, capacity, warden allocation confirmation and the capacity prohibition were approved. Tie-breakers and transfer workflow remain open. |
| D04 | Start with maintenance, cleanliness, safety, and other. Use low, medium, and high priority. Wardens assign and resolve complaints through Submitted → In Progress → Resolved. Students can request reopening and approve their own AI-assisted submissions. Wardens approve AI-suggested solutions before use. | Modify | A specific seven-category list was approved. Warden solution review is specified. Status transitions, assignment and reopening remain open. |
| D05 | Have wardens open sessions with configurable session length, QR expiry, and hostel geofence. Use QR plus GPS by default. When location is unavailable or a student is late, allow a warden-supervised password check. Log manual corrections. | Modify | Password attendance was approved as an alternative, and duplicate prevention was confirmed. The approval does not specify the proposed fallback conditions, session ownership, timing or geofence configuration. |
| D06 | Have wardens register and approve visits. Record visitor name, host student, purpose, and entry and exit times. Log missing-checkout corrections with a reason. | Modify | Visitor contact was added. Visit approval and missing-checkout handling remain open. |
| D07 | Use one assessment per student per academic year. Prorate room-type changes by days at each rate and record the difference as an adjustment. Record payments after explicit simulated confirmation and log staff-authorized reversals separately. | Modify | The approved assessment is fixed, without automatic proration. Payment confirmation, manual adjustments and reversals remain open. |
| D08 | Show personal status to students, hostel operations to wardens, campus totals to the Principal, and department summaries to HODs. Give staff date presets and scope-appropriate filters. Load current data on page open and provide manual refresh. | Modify | Role-specific database statistics, page-load refresh and manual refresh were approved. Specific metrics, dates and filters remain open. |
| D09 | Let wardens select audiences within their hostel, review and publish notices, and withdraw or republish revisions. Use one of the four supported languages per notice initially. | Modify | Assigned-hostel warden operations, four languages and human approval were confirmed. Audience selection, published revisions and language versions per notice remain open. |
| D10 | Send only redacted complaint text or notice instructions. Keep identifiers, visitor records, and precise GPS data out of Gemini requests. Restrict stored records by role and have the institution approve retention periods for each data type. | Modify | Approval specifies minimum necessary redacted inputs and explicitly prohibits confidential student details, credentials and precise GPS information. Local retention and detailed redaction rules remain open. |
| D11 | Use the approved color theme and add only branding assets the institution explicitly approves. | Accept | The approved charcoal-and-red theme and authorization requirement for official logos agree with the recommendation. |

## Future design review

| Decision | Open design questions |
| --- | --- |
| D01 | Account provisioning beyond demo seeding, password resets, deactivation, and who assigns roles and access scopes within the four approved roles. |
| D02 | Who maintains hostel and department assignments, and which individual fields and records the Principal and HOD may view. |
| D03 | Allocation ranking and tie-breakers, and how transfers are requested and confirmed. |
| D04 | Complaint status transitions, assignment and reopening rules, and how warden review of AI-suggested solutions is recorded. |
| D05 | Session ownership, session and QR expiry, geofence settings, eligibility for the password alternative or late attendance, and who can correct attendance. |
| D06 | Visit approval rules, correction of missing checkouts, and access and retention for visitor contact information. |
| D07 | Academic-year boundaries and duplicate assessment key, simulated payment confirmation, and policy for manual fee adjustments and reversals. |
| D08 | Metrics, date ranges, and filters for each dashboard. |
| D09 | Recipient targeting within an assigned hostel, approval recording, how published edits are handled, and whether a notice can have multiple language versions. |
| D10 | Redaction rules and verification, the permitted fields and retention for local logs and records, and access to student, visitor and GPS data. |
| D11 | Which official logos are authorized and who grants authorization. |

## Exact available human prompts

The three workspace-chat prompts for this requirements clarification are available below. Any earlier or off-chat prompt text behind the baseline requirements is unavailable in the supplied history and is left untranscribed.

### Baseline specification request

````text
Read AGENTS.md and follow its instructions.

Create only PROJECT_SPEC.md using the following approved project requirements.

# HostelSphere — Smart Hostel Management System

## 1. Problem Statement
Traditional hostel management relies on manual registers, fragmented records and inefficient communication. HostelSphere centralizes hostel operations through a secure, role-based web application with AI-assisted features.

## 2. User Roles
- Student: Access personal room details, fees, attendance, complaints and notices.
- Warden: Manage assigned hostel rooms, students, attendance, visitors, complaints and notices.
- Principal: Monitor campus-wide hostel operations and statistics.
- HOD: Monitor hostel students belonging to their department.

## 3. Normal Features
1. Secure USN-based login and role-based authorization.
2. Student dashboard.
3. Warden dashboard.
4. Principal dashboard.
5. HOD dashboard.
6. Room management, occupancy tracking and automatic allocation suggestions.
7. Complaint submission, tracking and resolution.
8. Dynamic QR, GPS and password-based attendance.
9. Visitor entry and exit management.
10. Hostel fee management, simulated UPI QR payments, partial payments and payment history.
11. Live database-driven dashboard statistics.

## 4. AI Features
### AI Complaint Assistant
- Generate complaint titles from student descriptions.
- Classify complaints into predefined categories.
- Suggest priority levels.
- Improve complaint descriptions without inventing facts.
- Suggest possible solutions to wardens.
- Allow manual editing and approval before submission.

### AI Notice Generator
- Generate professional notices from short warden instructions.
- Support English, Hindi, Marathi and Kannada.
- Allow manual editing before publishing.
- Display published notices on relevant student dashboards.

Both features must use a common Gemini API service. Manual workflows must remain functional when the API is unavailable.

## 5. Business Rules
- Attached room annual fee: INR 80,000.
- Non-attached room annual fee: INR 70,000.
- Prevent duplicate fee assessments and overpayments.
- Payments are simulated, not real bank transactions.
- Prevent room allocation beyond capacity by default.
- Prevent duplicate attendance for the same session.
- Enforce hostel-level and department-level data access.
- AI-generated content requires human approval.

## 6. Technical Requirements
- Python, FastAPI, SQLAlchemy and Jinja2.
- HTML, CSS and JavaScript frontend.
- Professional KLE institutional theme with charcoal and red accents.
- SQLite for local development.
- Supabase PostgreSQL for online deployment.
- Configurable DATABASE_URL.
- JWT authentication and bcrypt password hashing.
- Alembic migrations.
- Pytest and Bandit.
- Router, Service, Repository and Model architecture.

## 7. Deployment Requirements
- GitHub source code repository.
- Render application hosting.
- Supabase cloud database.
- Environment variables for credentials.
- Deployment configuration and setup instructions.
- Never commit API keys, database credentials or personal data.

## 8. AISD Academic Requirements
- Data model specification.
- API specification.
- Three Architecture Decision Records.
- Minimum five Prompt Records.
- Minimum five Inspection Records.
- Minimum three Test Design Records.
- Minimum two genuine Debugging Records.
- Architecture and security Review Records.
- Agentic Session Configuration Records.
- Minimum twenty automated tests, including boundary value tests.
- Zero high-severity Bandit findings before final submission.
- AI-use disclosure.
- README and Engineering Defence preparation.

## 9. Exclusions
- Real payment gateway transactions.
- Training custom AI models.
- Additional AI features beyond the two approved features.
- Unrestricted AI access to the database.
- Automatic publishing of AI-generated content.

Identify any remaining ambiguous requirements separately as pending human decisions. Do not silently resolve them.

Create only PROJECT_SPEC.md. Do not generate application code, install dependencies or initialize the database. Display a summary of the specification and stop for human review.
````

### Request for options and recommendations

````text
Read Section 10 of PROJECT_SPEC.md and display all 11 pending human decisions.

For each decision, provide:
1. Decision ID.
2. Ambiguous requirement.
3. Available options.
4. Recommended option.
5. Reason for the recommendation.

Keep the explanation short and simple.

Do not make any final decisions on my behalf. Do not modify any files, generate application code or execute implementation tasks. Stop and wait for human approval.
````

### Approval and documentation request

````text
Read AGENTS.md and PROJECT_SPEC.md.

The human has approved the following final decisions. Update PROJECT_SPEC.md accordingly and replace Section 10 (Pending Human Decisions) with Approved Human Decisions.

D01 — Identity and Accounts
- Student login using USN.
- Staff login using unique staff IDs.
- One role per account.
- Create demo accounts through database seeding.
- No additional administrator role.

D02 — Role Permissions
- Students access their own records.
- Wardens manage their assigned hostels.
- Principal has read-only campus-wide access.
- HOD has read-only department-level access.

D03 — Room Management
- Suggest rooms based on room preference and available capacity.
- Warden confirms room allocation.
- Over-capacity allocation is prohibited.

D04 — Complaints
- Categories: Electrical, Plumbing, Cleanliness, Internet, Furniture, Safety and Other.
- Priorities: Low, Medium and High.
- Warden manages complaint resolution.
- Students approve AI-assisted complaints before submission.
- Wardens review AI-suggested solutions.

D05 — Attendance
- Dynamic QR code with GPS verification.
- Warden-supervised password-based attendance as an alternative.
- Prevent duplicate attendance.
- Log manual corrections.

D06 — Visitors
- Warden manages visitor registration.
- Record visitor name, contact, purpose, host student, entry and exit times.

D07 — Fees
- Attached room: INR 80,000 per academic year.
- Non-attached room: INR 70,000 per academic year.
- Fixed annual assessment without automatic prorated recalculation.
- Simulated UPI payments, partial payments and payment history.
- Prevent duplicate assessments and overpayments.

D08 — Dashboards
- Role-specific database-driven statistics.
- Refresh data on page load.
- Provide a manual refresh option.

D09 — Notices
- Wardens generate, edit, publish and withdraw notices for their assigned hostel.
- Support English, Hindi, Marathi and Kannada.
- Human approval before publication.

D10 — AI Privacy
- Send only necessary, redacted complaint text and notice instructions to Gemini.
- Never transmit confidential student details, credentials or precise GPS information.

D11 — Institutional Design
- Professional charcoal-and-red institutional theme.
- Use official logos only when authorized.

Also create engineering_log/PROMPT_RECORDS.md.

Record the actual requirements clarification process, including:
- Original recommendations.
- Human-approved decisions.
- Accept or Modify classification for each decision.
- Reason for each modification.
- Actual approval date.
- Exact available prompt text.
- Clearly identify any historical prompt text that is unavailable instead of reconstructing or fabricating it.

Do not treat unresolved implementation details as approved decisions. List them separately for future design review.

Do not generate application code, install dependencies or initialize the database.

Display the updated specification summary, created or modified files, and Engineering Log summary. Stop for human review.
````

## Database design approval and clarification

**Human approval evidence:** The message below explicitly approves DB01–DB12, the six-table scope, and the optional student-only room relationship. The approval time is not recorded.

**Original nine-table proposal:** UserAccount (`user_accounts`), Room, Complaint, HostelActivity, FeeLedger and Notice were feature models. The supporting physical tables were `hostels`, `departments` and `warden_hostels`, with foreign keys for scope and a join table allowing multiple hostel assignments. The original room field was `current_room_id`, a nullable student-only FK whose NULL default followed the shared conventions. Attendance sessions and corrections and fee payment history used self-referencing rows.

**Approved six-table design:** `users`, `rooms`, `complaints`, `hostel_activities`, `fee_ledger` and `notices`. Validated codes replace the three scope tables. Students have one hostel and one department, wardens have one hostel, and `users.room_id` stays optional with an FK to `rooms.id`. The exact approved wording follows.

### Design choices to verify

- Use canonical allowlists across services, seeds and maintenance because the scope codes have no FK targets.
- Rank preference matches first, more available beds next, and ascending room number last. The room number format and comparator remain open.
- Snapshot QR lifetime and geofence radius per session so changes to configuration do not alter existing session rules.
- Use PostgreSQL locking reads followed by fresh checks, and SQLite immediate write transactions, to serialize capacity and payment decisions. Keep confirmation references unique for safe payment retries.
- Use Reopened → In Progress as the repeat-resolution path and record attendance corrections as separate events. Related workflow details remain open in the design specification.

### Exact human approval and inspection prompt

````text
Read AGENTS.md, PROJECT_SPEC.md, docs/DATA_MODEL_SPEC.md and the existing Engineering Logs.

The human has approved the simplified six-table database design and all twelve decisions listed below.

## Approved Database Tables

1. users — UserAccount
2. rooms — Room
3. complaints — Complaint
4. hostel_activities — HostelActivity
5. fee_ledger — FeeLedger
6. notices — Notice

Remove the proposed separate hostel, department and warden assignment tables from the design specification. Use validated hostel and department fields instead.

## Approved Human Decisions

DB01 — Accounts
- Seed demo accounts with securely hashed passwords.
- Students use USN and staff use unique staff IDs.
- One role per account.

DB02 — Data Scope
- One hostel and department per student.
- One hostel per warden.
- Enforce role-specific data access.

DB03 — Room Allocation
- Rank available rooms by preference, available beds and room number.
- Require warden confirmation.
- Prohibit over-capacity allocation.

DB04 — Complaints
- Status lifecycle: Submitted, Acknowledged, In Progress, Resolved and Reopened.
- Preserve the approved seven complaint categories.
- Require human approval of AI-generated content.

DB05 — Attendance
- QR and GPS verification or warden-supervised password verification.
- Configurable QR expiry and geofence radius.
- Persistent attendance sessions and duplicate prevention.
- Record manual corrections.

DB06 — Visitors
- Warden-managed visitor entry and exit.
- Validate visitor contact numbers.
- Record entry and exit timestamps.

DB07 — Fees
- One assessment per student per academic year.
- Attached room: INR 80,000.
- Non-attached room: INR 70,000.
- Support partial simulated payments.
- Prevent overpayments and duplicate assessments.

DB08 — Dashboards
- Live database-driven role-specific statistics.
- No complex historical analytics.

DB09 — Notices
- Warden approval before publishing.
- One language per notice.
- Support English, Hindi, Marathi and Kannada.
- Persist published notices and withdrawal status.

DB10 — Privacy
- Send only necessary, redacted text to Gemini.
- Enforce role-based access to stored records.

DB11 — Branding
- Institutional charcoal-and-red theme.
- No unauthorized official logos.

DB12 — Model Count
- Exactly six application-domain tables.
- Document Notice as a justified deviation from the AISD recommended three-to-five-model scope.
- Record the limitations of using validated fields instead of normalized hostel and department tables.

## Required Actions

1. Update docs/DATA_MODEL_SPEC.md with the approved decisions.
2. Update the entity fields, relationships, constraints and Mermaid ER diagram.
3. Ensure compatibility with SQLite and PostgreSQL.
4. Specify transaction strategies for preventing concurrent room over-allocation and fee overpayment on both database engines.
5. Document constraints for the different event types stored in hostel_activities.
6. Update engineering_log/PROMPT_RECORDS.md with the exact current prompt, original nine-table proposal, approved six-table design, silent decisions and human approval.
7. Create engineering_log/INSPECTION_RECORDS.md with a design inspection entry. Clearly distinguish agent inspection from pending human verification.

Do not invent human inspection results, timestamps or test results.

Do not generate application code, SQL scripts, migrations or database files. Do not install dependencies.

Display the final six-table summary, modified files, design trade-offs and any remaining technical ambiguities.

Stop for human review.Additional human inspection finding:

A student may be registered without being allocated a room. Wardens, HODs and the Principal do not require room allocations either.

- Retain users.room_id as a foreign key referencing rooms.id.
- Make room_id nullable with NULL as its default.
- Only students may receive room allocations.
- Non-NULL room IDs must reference an existing room.
- Update the ER diagram to reflect the optional relationship.
- Record this genuine human-identified edge case in the Inspection Record.
- Verify whether the original specification already supported nullable room IDs. Do not falsely report a defect if it was already handled.
- Include this scenario in future boundary and database constraint tests.
````

## API specification design prompt

**Scope:** Design-only request. [API_SPEC.md](../docs/API_SPEC.md) proposes 37 method-and-path pairs and records unresolved decisions for human review.

**Available evidence:** [AGENTS.md](../AGENTS.md) defines the supervision and architecture rules. [PROJECT_SPEC.md](../PROJECT_SPEC.md) records D01–D11. [DATA_MODEL_SPEC.md](../docs/DATA_MODEL_SPEC.md) and the preceding prompt record establish DB01–DB12 and the six approved tables. [INSPECTION_RECORDS.md](INSPECTION_RECORDS.md) records the optional room assignment finding and the pending human verification. [ASCR.md](ASCR.md) documents the session configuration. The numeric AISD API route recommendation is not recorded in these sources. No API-design approval or runtime verification is recorded.

### Exact API design request

````text
Read AGENTS.md, PROJECT_SPEC.md, docs/DATA_MODEL_SPEC.md and all existing Engineering Logs.

Prepare the API specification for HostelSphere based on the approved project requirements and six-table database design.

This is a design-only task.

## Required API modules
1. Authentication
2. Role-specific dashboards
3. Room management and allocation
4. Complaint management
5. QR, GPS and password-based attendance
6. Visitor management
7. Fee management and simulated UPI payments
8. Notice management
9. AI Complaint Assistant
10. AI Notice Generator

## For every API endpoint, specify
- Endpoint name and purpose.
- HTTP method and URL.
- Authorized roles.
- Hostel or department access restrictions.
- Request fields and data types.
- Input validation.
- Business rules.
- Response format.
- HTTP status codes.
- Error conditions.
- Edge cases.
- Security considerations.

## Architecture requirements
- Routers handle HTTP requests and responses.
- Services handle business logic.
- Repositories handle database access.
- Models define database structure.
- No direct database queries inside routers.
- Use consistent REST conventions.
- Support Jinja2 frontend integration.
- Enforce authentication and authorization on the server.

## Important edge cases
- Registered student without an allocated room.
- Room capacity exceeded.
- Concurrent room allocation.
- Duplicate attendance.
- Expired QR token.
- Student outside the geofence.
- Invalid attendance password.
- Duplicate annual fee assessment.
- Concurrent payments and overpayment.
- Duplicate visitor checkout.
- Unauthorized notice publication.
- Gemini API unavailable.
- Invalid or unexpected AI-generated responses.
- Unauthorized access to another student's records.

## AI API requirements
- Both AI features must use a common Gemini service.
- Validate AI-generated output.
- Send only necessary, redacted input.
- Never expose the Gemini API key to the frontend.
- Require human approval before submission or publication.
- Support manual operation if Gemini is unavailable.

## Required deliverables
- Create docs/API_SPEC.md.
- Include a consolidated API endpoint catalogue.
- Include a role-permission matrix.
- Include authentication and error-response conventions.
- Explain any deviation from the AISD recommended API route count.
- Identify unresolved technical decisions and provide simple recommendations.
- Update PROMPT_RECORDS.md with the exact current prompt and available evidence.

Do not silently resolve pending technical decisions.

Do not generate application code, install dependencies, create database files or execute tests.

Display the API summary, total endpoint count, pending decisions and modified files.

Stop for human review.
````

## API decisions and additional security approval

The human approved A01–A12 and the additional security requirements in the message reproduced below. Those sections preserve the exact approved wording. The human supplied the AISD Project Studio Guide Section 1.2 recommendation of 8–12 routes. The revised catalogue contains 38 pairs, including the student reopening request required by A05. The three ADRs remain proposed and final human design approval is pending. No approval timestamp or runtime results are recorded.

### Exact approval and design review request

````text
Read AGENTS.md, PROJECT_SPEC.md, docs/DATA_MODEL_SPEC.md, docs/API_SPEC.md and all existing Engineering Logs.

The human has approved all twelve API decisions and the additional security requirements. No new features are requested.

## 1. Approved API Decisions

A01 — Authentication
- JWT stored in HttpOnly cookies.
- Eight-hour token expiry.
- Student USN and staff ID login.
- No self-service password recovery initially.
- Secure cookies in HTTPS production environments.

A02 — Data Access
- Strict role-based, hostel-level and department-level authorization.
- Students access their own records.
- Wardens manage their assigned hostel.
- Principal and HOD have read-only access within their authorized scope.

A03 — Dashboards
- Current database-driven statistics.
- Refresh on page load and manual refresh.

A04 — Rooms
- Preference-based room suggestions.
- Warden-confirmed allocations and transfers.
- Prevent over-capacity allocations.
- Support students with nullable room IDs.

A05 — Complaints
- Follow the approved complaint status lifecycle.
- Students request reopening and wardens process it.
- Require human approval of AI-generated content.

A06 — Attendance
- Default session duration: 15 minutes.
- QR refresh interval: 60 seconds.
- Configurable geofence radius, default 100 metres.
- QR and GPS verification.
- Warden-supervised password fallback.
- Prevent duplicate attendance.
- Record manual corrections.

A07 — Visitors
- Validate Indian mobile numbers.
- Warden manages entry, exit and missing-checkout corrections.

A08 — Fees
- Annual assessment after room-type selection.
- Fixed approved room fees.
- Partial simulated payments.
- Explicit payment confirmation.
- Prevent duplicate payments and overpayments.

A09 — Notices
- Warden generates, edits, approves, publishes and withdraws notices for assigned hostel students.
- Support English, Hindi, Marathi and Kannada.

A10 — AI Security
- Common Gemini API service.
- Redacted inputs and validated structured outputs.
- Human approval and manual fallback.
- Never expose credentials or confidential student information.

A11 — Branding
- Professional charcoal-and-red institutional theme.
- No unauthorized official logos.

A12 — API Structure
- Retain necessary endpoints and eliminate redundant endpoints.
- Consistent request validation and error handling.
- Limit excessive requests.
- The AISD Project Studio Guide, Section 1.2, recommends 8–12 API routes for a well-scoped project.
- Document and justify the actual endpoint count as a scope deviation. Do not remove approved functionality merely to reduce the route count.

## 2. Additional Approved Security Requirements

- CSRF protection for authenticated write operations.
- Rate limiting for login and Gemini API requests.
- Environment variables for secrets.
- No direct database queries inside routers.
- Server-side authorization and validation.
- Clearly labelled simulated payments.
- Generic authentication failure messages.
- No sensitive personal information in application logs.

## 3. Create Three Architecture Decision Records

Create the following files:

docs/adr/ADR-001-data-model.md

Document:
- Six-table relational database design.
- Primary keys, foreign keys and constraints.
- Nullable users.room_id.
- Validated hostel and department codes.
- Persistent hostel activities.
- SQLite and PostgreSQL compatibility.
- Justification for six models instead of the recommended three to five.
- Alternatives considered and trade-offs.

docs/adr/ADR-002-api-architecture.md

Document:
- Router, Service, Repository and Model architecture.
- REST API conventions.
- Jinja2 frontend integration.
- Common Gemini service.
- Endpoint count justification.
- Error handling and validation conventions.
- Separation of concerns.
- Alternatives considered and trade-offs.

docs/adr/ADR-003-authentication-authorization.md

Document:
- JWT and bcrypt.
- HttpOnly cookies and token expiry.
- Four approved user roles.
- Hostel-level and department-level access.
- CSRF protection and rate limiting.
- Credential management.
- AI privacy and human approval.
- Alternatives considered and trade-offs.

Every ADR must contain:
1. Title and ID.
2. Status: Proposed — awaiting human review.
3. Context.
4. Decision.
5. Alternatives considered.
6. Consequences.
7. Review trigger.

## 4. AISD Design Review

Create docs/DESIGN_REVIEW.md covering:
- Data model completeness.
- Entity relationships and constraints.
- API coverage of all approved features.
- Consistency between the project specification, data model and API specification.
- Three ADRs prepared.
- Prompt Record coverage.
- Inspection Record coverage.
- Security requirements.
- SQLite and Supabase compatibility.
- Render deployment readiness.
- Remaining technical ambiguities.

Distinguish actual agent verification from pending human verification.

## 5. Engineering Log

Update engineering_log/PROMPT_RECORDS.md with the exact current prompt and approved API decisions.

Update engineering_log/INSPECTION_RECORDS.md with genuine design inspection findings.

Preserve existing records.

Do not fabricate human approvals, inspection results, timestamps, debugging incidents or test results.

## 6. Final Instructions

Update docs/API_SPEC.md according to the approved decisions.

Do not generate application code.
Do not install dependencies.
Do not initialize the database.
Do not execute tests.
Do not deploy anything.

Display:
- Final API endpoint count.
- Summary of the three ADRs.
- Design review findings.
- Any remaining blockers.
- All created or modified files.

Stop for final human design approval before implementation.
````

## Final design approval and G01–G03 reconciliation

The human explicitly approved G01–G03, ADR-001 through ADR-003, six application-domain tables and 38 endpoint pairs in the supplied message below. Its exact timestamp is not recorded. The approval covers design. Phase 1 is held.

The six-table design keeps Notice independent for its publication lifecycle and reuses HostelActivity for append-only complaint and visitor audit rows. Validated scope codes keep the physical model count at six and require shared allowlist governance. The 38-pair API retains scoped operational and security boundaries above the AISD 8–12 recommendation. Reopening decisions reuse the complaint status route, checkout corrections reuse visit checkout, and warden room-type confirmation reuses student room assignment without requiring placement.

The agent resolved the prior design findings by defining complaint request and decision metadata, linked visit corrections, and trusted fee room type independent of allocation. The latest inspection identifies remaining operational details and future verification. Document reconciliation provides no runtime, testing or deployment evidence.

### Exact final design request

````text
Read AGENTS.md, PROJECT_SPEC.md, all files under docs/ and all existing Engineering Logs.

The human has approved G01, G02, G03, all three ADRs, the six-table database design and the 38 API endpoints.

## 1. Resolve the approved design gaps

### G01 — Complaint Reopening

Add the following fields to the existing complaints table specification:

- reopen_requested
- reopen_reason
- reopen_requested_at
- reopen_decision
- reopen_decided_by
- reopen_decided_at

Business rules:
- Only the owner of a resolved complaint can request reopening.
- A warden can approve or reject the request within their assigned hostel.
- The complaint status changes to Reopened only after approval.
- Prevent duplicate pending reopening requests.
- Preserve relevant previous actions in the existing hostel_activities table when required for audit history.

### G02 — Visitor Checkout Correction

Add correction fields to the existing hostel_activities specification:

- corrected_by
- correction_reason
- corrected_at

Business rules:
- Only the authorized warden can correct missing checkout records.
- Correction reason is mandatory.
- Preserve original recorded information and correction history.
- Validate that checkout time is not earlier than entry time.

### G03 — Fee Assessment Without Room Allocation

- Store the student's preferred room type independently of room_id.
- Require warden confirmation of room type before annual fee assessment.
- Attached room fee: INR 80,000.
- Non-attached room fee: INR 70,000.
- Allow fee assessment even when room_id is NULL.
- Subsequent room allocation must respect the confirmed room type.
- Never silently recalculate an existing annual assessment.

## 2. Finalize Design Documentation

Update:
- PROJECT_SPEC.md
- docs/DATA_MODEL_SPEC.md
- docs/API_SPEC.md
- docs/DESIGN_REVIEW.md

Update the ER diagram, field specifications, constraints and API contracts to incorporate G01–G03.

Retain six application-domain tables and the approved 38-endpoint baseline. Report any necessary deviation for human review.

## 3. Approve Architecture Decision Records

Update the status of the following ADRs to Accepted based on the actual human approval:

- ADR-001-data-model.md
- ADR-002-api-architecture.md
- ADR-003-authentication-authorization.md

Preserve their context, alternatives, consequences and review triggers.

## 4. Prepare Implementation Roadmap

Create docs/IMPLEMENTATION_PLAN.md with the following phases:

Phase 1 — Project foundation
- Project directory structure.
- Python virtual environment and dependencies.
- FastAPI application configuration.
- SQLite and PostgreSQL database configuration.
- SQLAlchemy models.
- Alembic migrations.
- Environment variable templates.
- Demo data seeding.

Phase 2 — Authentication and authorization
- USN and staff ID login.
- bcrypt password hashing.
- JWT authentication.
- Role-based and scoped authorization.
- CSRF protection and rate limiting.

Phase 3 — Core hostel modules
- Room management.
- Complaint management.
- Attendance management.
- Visitor management.
- Fee management.
- Notice management.

Phase 4 — Gemini AI integration
- Common Gemini service.
- AI Complaint Assistant.
- AI Notice Generator.
- Output validation, redaction and manual fallback.

Phase 5 — Frontend
- KLE institutional theme.
- Student dashboard.
- Warden dashboard.
- Principal dashboard.
- HOD dashboard.
- Responsive user interface.
- Live database-driven statistics.

Phase 6 — Verification
- Specification-based test design.
- At least 20 automated tests including boundary value tests.
- Genuine debugging records.
- Architecture drift review.
- Security review.
- Bandit security scan.

Phase 7 — Deployment
- Git and GitHub.
- Supabase PostgreSQL.
- Render hosting.
- Environment variable configuration.
- Production migrations.
- Live application verification.

Phase 8 — AISD submission
- Complete Engineering Logs.
- README and API documentation.
- AI-use disclosure.
- Engineering Defence preparation.
- Final project ZIP.

For every phase, specify deliverables, dependencies, verification criteria and required Engineering Log records.

## 5. Update Engineering Logs

Record:
- Exact current prompt.
- Human approval of G01–G03.
- Human approval of the three ADRs.
- Resolution of the design inspection findings.
- Justification for six models and 38 endpoints.
- Any remaining technical limitations.

Preserve existing evidence.

Do not fabricate timestamps, human verification, test results or debugging incidents.

## 6. Final Instructions

This is the final design documentation task.

Do not generate application code, install dependencies, initialize databases or deploy anything yet.

Display:
- Final design readiness status.
- Resolved design gaps.
- Remaining blockers, if any.
- Implementation roadmap summary.
- Created and modified files.

Stop before Phase 1 implementation.
````

## Phase 1 implementation authorization

The human authorized foundation source generation and static inspection. Execution, installation, database changes and tests await human inspection. Approval timestamp is not recorded.

````text
The human explicitly authorizes Phase 1 implementation of HostelSphere within the current workspace.

Read AGENTS.md, PROJECT_SPEC.md, all approved design documents, accepted ADRs, IMPLEMENTATION_PLAN.md and existing Engineering Logs.

Follow the approved specifications without introducing additional features.

## 1. Signature and Implementation Scope

Implement the project foundation, application configuration and six SQLAlchemy database models.

Use the approved Router–Service–Repository–Model architecture.

Create the necessary project structure, including:

- app/core/
- app/models/
- app/repositories/
- app/services/
- app/routers/
- app/templates/
- app/static/css/
- app/static/js/
- tests/
- migrations/

## 2. Business Rules

Implement the approved database specifications and constraints for:

1. UserAccount
2. Room
3. Complaint
4. HostelActivity
5. FeeLedger
6. Notice

Preserve all approved decisions, including G01–G03.

Ensure that:

- Students can exist without room allocation.
- users.room_id is a nullable foreign key.
- Only students can receive room allocations.
- Passwords are never stored as plaintext.
- Hostel and department codes are validated.
- Financial amounts use exact decimal or integer-based storage, not floating-point arithmetic.
- Required uniqueness and check constraints are defined.
- Attendance sessions and notices support persistent storage.

Do not claim that database constraints alone enforce cross-row business rules. Document service-layer transaction requirements for future implementation.

## 3. Field and Configuration Specifications

Create:

- app/main.py — Minimal FastAPI application entry point.
- Application configuration module.
- SQLAlchemy database connection and session management.
- Six SQLAlchemy model definitions.
- requirements.txt with mutually compatible dependencies.
- .env.example containing safe placeholders.
- .gitignore.
- Alembic configuration and initial migration.
- Demo data seeding module.
- Initial README.md with setup instructions.

Support SQLite as the default local database and Supabase PostgreSQL through DATABASE_URL.

Enable SQLite foreign-key enforcement.

Prepare configuration for future Render deployment and Gemini integration.

Never hardcode production credentials.

## 4. Error Conditions

Account for:

- Missing environment configuration.
- Invalid database connection URL.
- Unsupported database engine.
- Invalid foreign-key references.
- Duplicate identifiers.
- Invalid role or room type.
- Invalid financial amounts.
- Missing production secrets.

## 5. Edge Cases

Account for:

- Unallocated students.
- Staff accounts with NULL room_id.
- Empty databases.
- Repeated demo-data seeding.
- SQLite and PostgreSQL type compatibility.
- Timezone-consistent timestamps.
- Concurrent transaction requirements.
- Production mode with demo seeding disabled.

## 6. Exclusions

Do not implement authentication endpoints, full business services, dashboards, Gemini API calls or other functional modules during this phase.

Do not add extra application-domain tables.

Do not deploy, connect external accounts or transmit personal information.

## 7. AISD Engineering Records

Before generating code, record the exact current prompt in PROMPT_RECORDS.md.

After generating code, but before executing it:

- Perform a static inspection against the approved specifications.
- Update INSPECTION_RECORDS.md.
- Identify silent decisions and explain them.
- Identify deviations and potential security issues.
- Clearly distinguish agent inspection from pending human verification.

Prepare engineering_log/TEST_DESIGN_RECORDS.md with specification-derived test cases for the database foundation, including boundary-value and invalid-input cases.

Generate the initial test code but do not execute it.

Use synthetic demonstration data only.

## 8. Stop for Verification

You may create and edit the authorized project files.

Do not install dependencies, execute application code, run migrations, seed databases or execute tests until the human has reviewed the generated implementation.

At completion, display:

1. Created and modified files.
2. Project directory tree.
3. Summary of all six implemented models.
4. Important database constraints.
5. Dependency choices and reasons.
6. Silent decisions identified.
7. Static inspection findings.
8. Prepared test cases.
9. Any remaining blockers.

Stop for human inspection before execution.
````

## Approved G02 schema fix and Alembic warning correction

The human approved the bounded source changes below. Verification execution remains on hold.

````text
The human approves the proposed fix for the visit_checkout_correction schema constraint defect and the Alembic configuration warning.

Read AGENTS.md, the approved specifications and existing Engineering Logs.

Perform only the following changes:

1. Update app/models/hostel_activity.py:
   - Change the activity kind column from String(24) to String(25).
   - Change the corresponding length check from 24 to 25.

2. Verify whether any persistent application database has already been initialized.
   - If no persistent database exists and the initial migration has not been deployed, update migrations/versions/0001_foundation.py accordingly.
   - Otherwise, preserve migration history and prepare an appropriate follow-up migration.

3. Update docs/DATA_MODEL_SPEC.md to reflect the corrected field length.

4. Update alembic.ini by adding:
   path_separator = os

5. Preserve all existing allowed-kind checks, correction requirements, foreign keys and uniqueness constraints.

6. Do not change the expected behaviour of the existing failed test.

7. Inspect the changed code before execution and document the inspection.

8. Update DEBUGGING_RECORDS.md with:
   - Confirmed root cause.
   - Bug classification.
   - Human-approved fix.
   - Before-and-after code.
   - Reason for the correction.
   - Verification plan.

9. Record the exact current prompt in PROMPT_RECORDS.md.

Do not introduce unrelated changes or new features.

Do not execute tests or initialize the application database yet.

Display the changed code, modified files and inspection findings. Stop for human review before verification.
````

## Phase 2 authentication implementation authorization

Human approval is for source and test generation only. Execution remains on hold for developer review.

````text
Read AGENTS.md, PROJECT_SPEC.md, DATA_MODEL_SPEC.md, API_SPEC.md, the accepted ADRs and existing Engineering Logs.

The human authorizes Phase 2 implementation: Authentication and Authorization.

Preserve the existing database, six application-domain tables and all 48 passing foundation tests.

## 1. Signature

Implement:
- Login and logout endpoints.
- Password verification using bcrypt.
- JWT generation and validation.
- Current-user authentication dependency.
- Role-based authorization.
- Hostel and department scope verification.
- CSRF protection.
- Login rate limiting.
- Basic login page and protected landing pages.

Follow the Router–Service–Repository–Model architecture.

## 2. Business Rules

- Students log in using USN.
- Staff log in using staff ID.
- Reject inactive accounts.
- JWT validity is eight hours.
- Store JWT in HttpOnly cookies.
- Enable Secure cookies in production.
- Students access their own records.
- Wardens manage their assigned hostel.
- Principal has campus-wide read-only access.
- HOD has department-level read-only access.
- Logout clears authentication cookies.
- Protect state-changing requests using CSRF validation.

## 3. Field Specification

Login inputs:
- Login identifier: required string.
- Password: required string.

Use the existing database fields and approved API contracts.

Create the necessary security, repository, service, router, template and test modules.

Use the approved charcoal-and-red institutional theme for the login page.

## 4. Error Conditions

Handle:
- Incorrect credentials.
- Empty credentials.
- Inactive accounts.
- Missing, expired or tampered JWT.
- Unauthorized roles.
- Unauthorized hostel or department access.
- Invalid CSRF token.
- Excessive login attempts.

Use generic authentication failure messages.

## 5. Edge Cases

Consider:
- Students without allocated rooms.
- Password length boundaries, including bcrypt byte limits.
- Role changes after JWT generation.
- Simultaneous login attempts.
- Expired sessions.
- Local HTTP and production HTTPS environments.

Document all selected defaults and silent decisions.

## 6. Exclusions

- No additional user roles.
- No registration or password recovery.
- No full dashboards or other hostel modules.
- No Gemini integration yet.
- No additional database tables.
- No production deployment.

## Engineering Records

Record this exact prompt before generating code.

Prepare specification-based tests and boundary-value cases.

After generation, perform static inspection and document actual findings in the Engineering Log. Clearly distinguish agent inspection from pending human verification.

Do not fabricate defects, approvals or test results.

## Final Instructions

Generate the authentication source code and tests.

Identify any additional dependencies required.

Do not install dependencies, execute tests or start the application yet.

Display:
1. Created and modified files.
2. Authentication workflow.
3. Important code snippets.
4. Security controls.
5. Silent decisions.
6. Static inspection findings.
7. Prepared test cases.
8. Remaining limitations.

Stop for developer review before execution.
````

## Phase 2 developer-approved corrections

Source, design, migration and test preparation approved. Migration and execution remain on hold.

````text
Read AGENTS.md, the approved specifications, accepted ADRs, Phase 2 source code and Engineering Logs.

Implement the following developer-requested corrections.

## 1. Resolve Account Status Specification Gap

The original database specification omitted an account activation field, although the authentication specification requires inactive accounts to be rejected.

- Add users.is_active as a non-null Boolean with a default of True at both ORM and database levels.
- Create a new Alembic migration after 0001_foundation.
- Do not modify the existing initial migration.
- Preserve all existing accounts, IDs, password hashes, roles and relationships.
- Replace INACTIVE_ACCOUNT_IDS with database-based account status.
- Check account status at login and during authenticated requests.
- Inspect whether any existing denylist entries require migration before removing the mechanism.
- Do not add an administrator role or account-management endpoint.
- Document the authorized procedure for account activation and deactivation.
- Document whether previously issued tokens become usable after reactivation. Identify this as a security decision requiring review.

## 2. Correct Inactive Account Tests

The existing test uses an arbitrary account-binding claim, which could cause rejection for an unrelated reason.

Update the test to:

- Authenticate an active account successfully.
- Verify that its issued token works.
- Deactivate the same account.
- Retry the same token.
- Verify rejection specifically because the account is inactive.

Prepare migration tests verifying preservation of existing accounts and the default status of new accounts.

## 3. Correct JWT Expiration Tests

Use an otherwise valid token and deterministic clock control.

Test:
- Immediately before expiration: accepted.
- Exactly at expiration: rejected.
- Immediately after expiration: rejected.

Ensure unrelated account-binding checks do not cause false-positive test results.

## 4. Improve Rate-Limit Boundary Testing

Verify:
- First five attempts are permitted by the limiter.
- Sixth attempt within 60 seconds is rejected.
- Attempts resume exactly at the defined window boundary.
- Concurrent requests cannot bypass the single-process limit.

Preserve the existing rate-limiter implementation unless an actual defect is identified.

## 5. Update API Documentation

- Update the API catalogue to include the logout endpoint.
- Update the approved design baseline from 38 to 39 JSON endpoints.
- Document the reason for this change.
- Preserve the existing functional scope.

## 6. Engineering Records

Record the exact current prompt.

Document:
- The original missing account-status field as a specification gap.
- The environment-based denylist as an implementation decision.
- The inactive-account test's false-positive risk.
- The missing exact-expiry boundary test.
- The API documentation discrepancy.
- Before-and-after code and proposed verification methods.

Distinguish actual findings from hypothetical risks. Do not fabricate debugging incidents or test failures.

Update the affected specification documents, ADRs, Prompt Records, Inspection Records and Test Design Records.

## 7. Restrictions

Do not add extra application-domain tables.

Prepare the new migration but do not apply it.

Prepare the revised tests but do not execute them.

Do not install dependencies, modify the existing database, start the application or begin the next module.

Display modified files, important code changes, migration details, inspection findings and prepared tests.

Stop for developer review.
````

## Phase 2 runtime review and dependency authorization

The developer accepted the corrections for runtime verification and accepted JWT reuse after reactivation for the academic prototype only. Production mitigation is documented in ADR-003 and README.md. The human authorized updating requirements.txt and installing and verifying PyJWT and HTTPX inside the existing .venv. The new migration, tests, and application startup remain explicitly outside this execution request. Installation output and import results are recorded in INSPECTION_RECORDS.md.

## Phase 2 verification report and local migration approval

The developer reported a complete 90-pass suite, including 48 foundation and 42 additional tests. The human authorized backup and migration of the existing local SQLite database from 0001_foundation to 0002_user_is_active. The approval excludes Supabase, application startup and next-module implementation. The source of the test results and the agent's separate package and database verification are recorded in INSPECTION_RECORDS.md and TEST_DESIGN_RECORDS.md.

## Homepage navigation correction authorization

Before editing, the agent confirmed that the registered page router exposed `/login`, `/home` and `/home/{role}`, but no `GET /`. The developer's browser results and approved correction are recorded verbatim below. The planned change is an HTML navigation route using existing optional authentication. Regression execution remains on hold.

````text
During developer-performed browser testing, the following results were observed:

1. Login page rendered successfully.
2. Student login succeeded.
3. Warden login succeeded.
4. Principal login succeeded.
5. HOD login succeeded.
6. Logout succeeded, and accessing /home after logout returned the login page.
7. Incorrect credentials displayed "Invalid login credentials."
8. Accessing the root URL / returned {"detail":"Not Found"}.

The developer identified a navigation specification gap.

Inspect the existing routes and confirm the root cause before making corrections.

The human authorizes the following correction:

- Add a GET / route.
- Redirect unauthenticated users to /login.
- Redirect authenticated users to /home.
- Handle expired or invalid authentication cookies safely.
- Reuse existing authentication mechanisms.
- Prevent redirect loops.
- Preserve the existing 39 JSON API endpoint catalogue.

Prepare automated regression tests for authenticated, unauthenticated and expired-session homepage access.

Record the actual browser observations, root cause, correction and expected verification in the relevant Prompt, Inspection, Debugging and Test Design Records.

Do not fabricate test results.

Do not change the database schema, credentials or existing authorization rules.

Perform static inspection after the correction.

Do not execute tests yet.

Display the root cause, modified files, correction and prepared test cases. Stop for developer review.
````

## Phase 2 browser closeout and Phase 3.1 authorization

````text
The developer manually verified that accessing the root URL now redirects to the login page when signed out.

Record this actual browser verification and mark Phase 2 as completed in the Engineering Logs and implementation roadmap.

The human authorizes Phase 3.1: Room Management and Automatic Room Allocation.

Read AGENTS.md, PROJECT_SPEC.md, API_SPEC.md, DATA_MODEL_SPEC.md, accepted ADRs and existing Engineering Logs.

Preserve all 94 passing tests.

## 1. Signature

Implement the approved room management API endpoints using the Router–Service–Repository–Model architecture.

Implement:
- Room creation and management.
- Room listing.
- Room occupancy tracking.
- Available bed calculation.
- Automatic room allocation suggestions.
- Warden-confirmed room allocation.
- Student room information.

Follow the existing API catalogue.

## 2. Business Rules

- Only wardens can manage rooms within their assigned hostel.
- Students can view their own room allocation.
- Principal has campus-wide read-only access.
- HOD has department-scoped read-only access.
- Rooms support attached and non-attached types.
- Room capacity must be a positive integer.
- Room occupancy must never exceed capacity.
- A student can have only one allocated room.
- Unallocated students have room_id set to NULL.
- Allocation suggestions prioritize compatible rooms with the most available beds, subject to the approved specification.
- Use room number as the deterministic tie-breaker.
- Automatic suggestions require warden confirmation before allocation.
- Allocation must respect the student's hostel and confirmed room type.
- Protect all state-changing endpoints using existing authentication and CSRF controls.

## 3. Field Specification

Reuse the existing users and rooms tables.

Follow approved field names, data types, validation rules and API response formats.

Calculate occupancy and available beds from actual database records.

Do not introduce redundant occupancy fields.

## 4. Error Conditions

Handle:
- Duplicate room numbers within the same hostel.
- Invalid room capacity.
- Invalid room type.
- Room not found.
- Student not found.
- Room at full capacity.
- Already allocated student.
- Hostel or room-type mismatch.
- Unauthorized access.
- Capacity reduction below existing occupancy.
- Concurrent allocation conflicts.

## 5. Edge Cases

Consider:
- Rooms with zero occupants.
- Rooms with exactly one available bed.
- Rooms at full capacity.
- Students without allocated rooms.
- No compatible rooms available.
- Multiple rooms with equal availability.
- Two simultaneous allocation requests for the last available bed.
- SQLite and PostgreSQL transaction differences.

Use the approved transaction strategy to prevent over-allocation.

Identify any unresolved specification ambiguity instead of silently expanding the approved scope.

## 6. Exclusions

Do not implement complaints, attendance, visitors, payments, notices or Gemini features.

Do not implement full frontend dashboards.

Do not introduce new database tables or modify the existing schema without approval.

Do not connect to Supabase.

## Engineering Documentation

Record the exact prompt before generating code.

Prepare specification-based tests, including boundary-value analysis, authorization tests and concurrent allocation tests.

After code generation, perform static inspection.

Record actual findings, ambiguities and silent decisions.

Update Prompt Records, Inspection Records and Test Design Records.

Do not fabricate defects or verification results.

## Verification Gate

Generate source code and prepare tests only.

Do not execute tests, install dependencies, apply migrations or insert demonstration room records yet.

Display:
1. Created and modified files.
2. Implemented API endpoints.
3. Automatic allocation algorithm.
4. Transaction and concurrency strategy.
5. Authorization controls.
6. Prepared test cases.
7. Static inspection findings.
8. Silent decisions and unresolved ambiguities.

Stop for developer review.
````

## Phase 3.1 natural sorting and regression coverage authorization

The developer clarified room-number ordering and authorized test-coverage corrections. Exact prompt follows. No runtime verification was authorized.

````text
The developer has reviewed the Phase 3.1 inspection findings.

The following corrections and test improvements are authorized.

## 1. Room Number Sorting

Replace lexical room-number sorting with deterministic natural sorting.

Expected order:
1, 2, 10, A2, A10.

Use case-insensitive text comparison and numeric comparison for digit groups.

For equivalent natural keys, use the original room number and room ID as deterministic tie-breakers.

Apply consistent ordering to room listings and allocation suggestions.

Ensure pagination remains consistent with the sorting policy.

Preserve the existing allocation priority rules.

Document the sorting convention in the approved specifications.

## 2. Capacity and Idempotency

Preserve the existing allocation logic.

Add tests verifying:
- Allocation succeeds when exactly one bed remains.
- Allocation fails when the room is full.
- Repeating the same allocation does not increase occupancy.
- Stored occupancy never exceeds capacity.

## 3. Concurrent Allocation

Improve the existing concurrency test using controlled synchronization and separate database connections.

Verify:
- Both requests contend for the final available bed.
- Exactly one allocation succeeds.
- The losing request does not modify allocation or room-type confirmation fields.
- Final occupancy equals room capacity.

Do not claim live PostgreSQL verification based on SQLite results.

## 4. Room Transfer and Fees

Preserve the approved fixed annual fee assessment policy.

Add tests verifying that an existing Rs. 70,000 non-attached room assessment remains unchanged after a successful attached-room transfer and after a rejected transfer.

Do not introduce automatic surcharges or fee recalculation.

## 5. Authorization

Add a direct test where a valid warden attempts to allocate a student from another hostel.

Verify rejection and confirm that the database remains unchanged.

## 6. Engineering Documentation

Record the developer decisions and exact current prompt.

Update the relevant specifications, Prompt Records, Inspection Records and Test Design Records.

Classify natural sorting as a specification clarification and the remaining improvements as test-coverage corrections.

Do not fabricate runtime failures or debugging incidents.

Perform static inspection after implementing the corrections.

## Restrictions

- Do not execute tests yet.
- Do not modify the database schema.
- Do not insert demo room records.
- Do not connect to Supabase.
- Do not implement another module.

Display modified files, sorting implementation, improved tests, inspection findings and remaining limitations.

Stop for developer review.
````

## Floor-based hostel room management requirement

Developer-requested Phase 3.1 change. Exact prompt follows, recorded before implementation.

````text
The developer has introduced a new room-management requirement before Phase 3.1 runtime verification.

Read AGENTS.md, PROJECT_SPEC.md, docs/API_SPEC.md, docs/DATA_MODEL_SPEC.md, accepted ADRs, existing room management implementation and Engineering Logs.

Preserve the existing 94 passing tests and previously implemented room management functionality.

## 1. Signature

Extend HostelSphere to support floor-based hostel room management.

Implement a functional warden room-management interface with four fixed floors, 18 rooms per floor, individual room configuration, occupancy tracking and automatic allocation support.

## 2. Hostel Structure and Room Naming

Each hostel must have exactly four floors:

- Ground floor: G1 to G18.
- First floor: F1 to F18.
- Second floor: S1 to S18.
- Third floor: T1 to T18.

Total floors: 4.
Rooms per floor: 18.
Total rooms per hostel: 72.

The letter prefix identifies the floor, and the following number identifies the room within that floor.

Display floors in the following order:
Ground, First, Second, Third.

Display rooms numerically within each floor.

For example:
G1, G2, G3, ... G9, G10, ... G18.

Do not use lexical ordering such as G1, G10, G11, G2.

For room listings across multiple floors, use the defined floor order followed by numeric room order.

Preserve preference and available-bed priorities in automatic allocation suggestions, using floor and room order as deterministic tie-breakers.

## 3. Business Rules

Give wardens individual configuration access to all 72 room positions within their assigned hostel.

For each room, the warden must be able to manually select:

Sharing capacity:
- Single sharing: 1 student.
- Double sharing: 2 students.
- Triple sharing: 3 students.

Bathroom type:
- Attached bathroom.
- Non-attached bathroom.

Sharing capacity and bathroom type are independent.

For example:
- G1: Single sharing, attached bathroom.
- G2: Double sharing, non-attached bathroom.
- F3: Triple sharing, attached bathroom.

These examples are illustrative, not mandatory initial configurations.

Additional rules:

- Do not assign arbitrary permanent sharing capacities or bathroom types.
- Unconfigured rooms must be clearly identified.
- Unconfigured rooms must not be available for student allocation.
- Wardens may modify configured rooms.
- Capacity must never be reduced below current occupancy.
- Preserve the restriction against changing bathroom type while a room is occupied.
- Room identifiers must remain fixed.
- Wardens must not configure rooms belonging to another hostel.
- Occupancy and available beds must be calculated from actual database records.
- Automatic allocation suggestions must require warden confirmation.
- Preserve SQLite and PostgreSQL transaction safety.

## 4. Fee Rules

Annual hostel fee per student:

- Attached bathroom: Rs. 80,000.
- Non-attached bathroom: Rs. 70,000.

Sharing capacity does not affect the annual fee.

Preserve existing fee assessment records after room configuration changes or student transfers.

Do not introduce automatic surcharges or fee recalculation.

## 5. Field Specification and Database Design

Inspect the existing rooms table.

Determine whether floor information can be derived safely from the fixed room identifier or requires an explicit floor_number field.

Reuse the existing capacity field for sharing capacity.

Reuse the existing room-type field for bathroom attachment status.

Evaluate how unconfigured rooms should be represented without violating existing database constraints.

Consider displaying fixed room positions in the interface before their database records are created, if this avoids unnecessary schema changes.

If an additive schema migration is necessary, propose it with justification.

Do not apply migrations or modify the existing schema without developer approval.

Do not introduce an additional application-domain table without approval.

Reuse the approved room-management API endpoints wherever possible.

Identify any necessary API contract changes before implementing them.

## 6. Error Conditions

Handle:

- Invalid floor prefix.
- Invalid room identifier.
- Room number outside 1 to 18.
- Capacity outside 1 to 3.
- Invalid bathroom type.
- Duplicate room identifiers within a hostel.
- Unauthorized warden access.
- Cross-hostel room modification.
- Allocation into an unconfigured room.
- Allocation into a full room.
- Capacity reduction below current occupancy.
- Bathroom-type modification of an occupied room.
- Concurrent configuration or allocation conflicts.

## 7. Edge Cases

Consider:

- A hostel with no configured room records.
- Partially configured floors.
- All 72 rooms configured.
- Mixed sharing capacities on the same floor.
- Mixed bathroom types on the same floor.
- Repeated room configuration requests.
- Rooms with exactly one available bed.
- Fully occupied rooms.
- Existing student allocations.
- Existing annual fee assessments.
- Simultaneous allocation attempts.
- Correct numeric ordering of G9 and G10.
- Correct floor ordering of G18, F1, S1 and T1.

## 8. Warden User Interface

Create a functional room-management page using the existing charcoal-and-red HostelSphere theme.

Include:

- Navigation access from the warden landing page.
- Four floor tabs: Ground, First, Second and Third.
- Exactly 18 room cards for each floor.
- Total room count.
- Configured and unconfigured room counts.
- Total configured capacity.
- Current occupancy.
- Available beds.
- Room identifiers.
- Sharing capacity.
- Bathroom type.
- Individual room configuration and edit buttons.
- Save functionality.
- Appropriate success and error messages.

Clearly distinguish:

- Unconfigured rooms.
- Available rooms.
- Partially occupied rooms.
- Fully occupied rooms.

Connect all functional controls to the actual backend.

Do not use hardcoded occupancy or availability statistics.

Preserve authentication, role-based authorization and CSRF protection.

## 9. Testing Requirements

Prepare tests for:

- Exactly four supported floors.
- Exactly 18 valid room identifiers per floor.
- Exactly 72 room positions per hostel.
- Valid prefixes G, F, S and T.
- Invalid prefixes.
- Room-number boundaries: 0, 1, 18 and 19.
- Capacity boundaries: 0, 1, 2, 3 and 4.
- Attached and non-attached bathroom configuration.
- Correct floor and numeric room ordering.
- Unconfigured room allocation rejection.
- Duplicate configuration handling.
- Cross-hostel authorization.
- Occupancy protection.
- Concurrent configuration and allocation.
- Preservation of existing fee assessments.

Preserve previous room-management regression coverage.

## 10. Exclusions

Do not implement complaints, attendance, visitors, payments, notices or Gemini AI features.

Do not implement additional hostel floors.

Do not connect to Supabase.

Do not deploy the application.

Do not insert actual demo room records yet.

## 11. Engineering Documentation

Record this exact prompt as a developer-requested requirement change.

Document the fixed four-floor structure, 72 room positions, naming convention, configuration workflow and updated allocation tie-breaker.

Update affected specifications and Engineering Logs.

Identify ambiguities, silent decisions, schema implications and API changes.

Do not fabricate defects, test failures or verification results.

## 12. Verification Gate

Implement authorized changes that are compatible with the existing approved schema and API contracts.

If additional schema or API changes are necessary, report them and stop for approval before implementing the affected changes.

Perform static inspection.

Do not execute tests, apply migrations or modify the actual local database yet.

Display:

1. Created and modified files.
2. Floor and room structure.
3. Proposed database design.
4. Warden configuration workflow.
5. Interface implementation.
6. API implications.
7. Prepared tests.
8. Static inspection findings.
9. Remaining developer decisions.

Stop for developer review.
````

## Warden allocation USN selection correction

Developer browser evidence and exact authorization. The agent confirmed the numeric HTML field and ID-only request path before editing. The existing HTML page route can carry a scoped lookup. No student name is stored in the approved schema.

````text
During developer-performed browser testing, room configuration passed successfully.

Actual verified results:
- G1: Double sharing, attached bathroom.
- G2: Single sharing, non-attached bathroom.
- G3: Triple sharing, attached bathroom.
- Total room positions: 72.
- Configured rooms: 3.
- Unconfigured rooms: 69.
- Configured capacity: 6.
- Occupancy: 0.
- Available beds: 6.

However, the allocation suggestions form accepts only numeric student account IDs. Entering DEMO-STUDENT-001 produces the browser validation message "Please enter a number."

The developer has identified a usability and specification gap.

Inspect the actual HTML, JavaScript and backend implementation to confirm the root cause.

The human authorizes the following correction:

1. Replace the numeric student account ID input with a user-friendly student USN search and selection control.
2. Support alphanumeric USNs, including hyphens.
3. Display matching student name, USN and current room allocation status.
4. Resolve the selected USN to the internal numeric database ID securely on the backend.
5. Restrict student searches to the authenticated warden's assigned hostel.
6. Reject unknown USNs, inactive students, staff accounts and cross-hostel students.
7. Preserve existing room suggestion and allocation algorithms.
8. Preserve bathroom preference selection.
9. Preserve warden confirmation before allocation.
10. Reuse existing API contracts wherever possible. Report any required new endpoint before implementing it.
11. Preserve authentication, authorization and CSRF controls.

Remember the confirmed annual fee rules:
- Attached bathroom: Rs. 80,000 per student.
- Non-attached bathroom: Rs. 70,000 per student.
- Sharing capacity does not affect the fee.

Prepare regression tests for valid USNs, invalid USNs, inactive students, cross-hostel students and successful student selection.

Record the actual browser failure, root cause, correction and proposed verification in the Engineering Logs.

Record the previous human-executed test results: 112 passed, 0 failed, no warnings reported, in 30.94 seconds.

Do not fabricate evidence.

Do not modify the three configured rooms or existing student records.

Perform static inspection but do not execute tests yet.

Display the root cause, modified files, proposed API implications and prepared tests.

Stop for developer review.
````

## User names, complaints and visitors implementation authorization

The developer reported 118 automated passes; duration and warning count were not supplied. Exact batch prompt follows.

````text
Read AGENTS.md, approved project specifications, API catalogue, database specifications, accepted ADRs, implementation roadmap and Engineering Logs.

The developer has reported that all 118 automated tests passed. Record this result without inventing an execution duration or warning count.

The developer authorizes an accelerated implementation batch covering student names, complaint management and visitor management.

Preserve all 118 existing regression cases and existing application functionality.

## Module A: User Names

The existing users table does not contain a full name field.

Implement:
- A full_name field for all four user roles.
- A separate additive Alembic migration.
- Preservation of existing account IDs, passwords, roles, scopes and allocations.
- Synthetic names for existing demo accounts only.
- Safe handling of missing names for existing non-demo accounts.
- Display names in student USN search results and relevant interfaces.

Do not invent names for real users.

Prepare the migration but do not apply it to the actual database.

## Module B: Complaint Management

Implement the approved complaint APIs and a functional student and warden interface.

Student functionality:
- Submit complaints.
- Enter title and description.
- Select complaint category.
- Select priority.
- View own complaints and status.
- Request reopening of resolved complaints.

Categories:
- Electrical
- Plumbing
- Cleanliness
- Internet
- Furniture
- Safety
- Other

Priorities:
- Low
- Medium
- High

Warden functionality:
- View complaints within the assigned hostel.
- Filter complaints by category, priority and status.
- Acknowledge complaints.
- Mark complaints in progress.
- Resolve complaints.
- Review reopening requests.

Follow the approved complaint status-transition and reopening audit rules.

Preserve the approved Principal and HOD read-only scopes.

Do not integrate Gemini yet, but maintain compatibility with the planned AI Complaint Assistant.

## Module C: Visitor Management

Implement the approved visitor APIs and a functional warden interface.

Support:
- Visitor name.
- Contact number.
- Purpose of visit.
- Student identification using USN.
- Student name and room details where available.
- Entry date and time.
- Exit date and time.
- Active visitor listing.
- Visitor history.
- Search and filtering.
- Visitor checkout.
- Audited correction of visitor records.

Preserve original visitor events when corrections are made.

Reject duplicate checkout, invalid contact information and unauthorized cross-hostel access.

Follow the approved visitor validation and audit rules.

## Common Requirements

- Use Router–Service–Repository–Model architecture.
- Reuse existing six application-domain tables.
- Preserve the existing 39 JSON endpoint catalogue unless an additional change is approved.
- Use existing authentication, role authorization and CSRF protection.
- Preserve SQLite and PostgreSQL compatibility.
- Use transactional writes where required.
- Use the existing charcoal-and-red theme.
- Add navigation links to the relevant landing pages.
- Connect all functional controls to actual backend operations.
- Do not use hardcoded statistics.

## Preserve Existing Room and Fee Rules

- Four floors and 72 fixed room positions.
- Ground G1–G18, First F1–F18, Second S1–S18, Third T1–T18.
- Single, double and triple sharing.
- Attached bathroom annual fee: Rs. 80,000 per student.
- Non-attached bathroom annual fee: Rs. 70,000 per student.
- Sharing capacity does not affect fees.
- Existing posted fee assessments remain unchanged.

## Testing and Inspection

Prepare specification-based tests covering:
- User-name migration and data preservation.
- Valid and invalid complaint submissions.
- Complaint status transitions.
- Complaint reopening and audit history.
- Student ownership restrictions.
- Cross-hostel and department authorization.
- Visitor registration and checkout.
- Duplicate checkout prevention.
- Visitor correction audit history.
- Invalid fields and boundary values.
- CSRF enforcement.

Perform combined static inspection after implementation.

Identify actual defects, specification gaps, silent decisions, security limitations and test-coverage gaps.

## Engineering Records

Record the exact implementation prompt.

Maintain separate module-specific records for user names, complaints and visitors.

Update Prompt, Inspection, Test Design and Review Records as appropriate.

Close the student USN debugging incident only to the extent supported by the reported regression results. Browser verification remains pending.

Do not fabricate human approvals, defects, test failures or execution results.

## Verification Gate

Generate all three modules and their tests in this implementation batch.

Do not:
- Apply the migration to the actual database.
- Execute automated tests.
- Modify existing demo room configurations or allocations.
- Connect to Supabase.
- Implement attendance, payments or Gemini features.

If a genuine specification or schema blocker arises, report it instead of making an unauthorized decision.

Provide one compact consolidated report containing:
1. Implemented features.
2. Modified files.
3. API endpoints.
4. Database migration.
5. Static inspection findings.
6. Prepared tests.
7. Silent decisions.
8. Remaining blockers.

Stop for developer review.
````

## User-name migration and Attendance Management authorization

The developer reports 124 automated passes. Duration and warnings were not supplied. Exact request follows.

````text
Read AGENTS.md, approved specifications, API catalogue, accepted ADRs, implementation roadmap and Engineering Logs.

The developer reports 124 passing automated tests. Record this result without inventing execution duration or warning count.

## Part A — Complete Previous Batch

The human authorizes the local user-name migration.

- Verify the existing SQLite database revision.
- Create and integrity-check a database backup excluded from Git.
- Apply 0003_user_full_name.
- Verify preservation of existing accounts, credentials, room configurations and allocations.
- Verify synthetic demo account names and foreign-key integrity.
- Record actual migration results.
- Stop if migration fails.

Mark the complaint and visitor modules as automated regression-verified. Keep pending browser verification explicitly documented.

## Part B — Implement Attendance Management

Implement the approved attendance APIs and functional student and warden attendance pages.

### Warden functionality

- Start and close attendance sessions.
- Default session duration: 15 minutes.
- Generate dynamic QR codes that refresh every 60 seconds.
- Configure hostel geofence coordinates and radius.
- Default geofence radius: 100 metres.
- Generate a supervised password-based attendance fallback.
- View present and absent student lists.
- Display live attendance statistics.
- View attendance history.
- Correct attendance records with mandatory reasons and audit history.

### Student functionality

- View active attendance sessions.
- Scan QR codes using the device camera.
- Request device location with user permission.
- Submit attendance using QR and GPS verification.
- Use the supervised password fallback when required.
- View personal attendance history and status.
- Display clear success and failure messages.

### Business Rules

- Students can mark attendance only for themselves.
- Students must belong to the hostel associated with the active session.
- QR tokens expire after 60 seconds.
- Validate attendance session expiry on the server.
- Validate geographic distance on the server using the Haversine formula.
- Reject attendance outside the configured radius.
- Prevent duplicate attendance across QR and password methods.
- Require explicit warden supervision for password fallback.
- Prevent reuse of expired session credentials.
- Preserve original records when attendance corrections are made.
- Restrict wardens to their assigned hostel.
- Principal has campus-wide read-only access.
- HOD has department-scoped read-only access.
- Never treat client-provided GPS coordinates as proof against location spoofing. Document this limitation.
- Do not continuously track student locations.

### Error Conditions and Edge Cases

Handle:
- No active attendance session.
- Expired QR code.
- Expired attendance session.
- Invalid password.
- Missing location permission.
- Invalid geographic coordinates.
- Student outside the geofence.
- Duplicate attendance.
- Cross-hostel attendance.
- Unauthorized session creation.
- Simultaneous attendance submissions.
- Exact QR expiration boundary.
- Exact session expiration boundary.
- Distances immediately below, equal to and above the geofence radius.
- Browser camera and geolocation permission failures.

### Interface

Use the existing charcoal-and-red theme.

Warden page:
- Start and close session controls.
- Dynamic QR display.
- Countdown timer.
- Password fallback controls.
- Attendance summary cards.
- Student attendance table.
- Attendance history and correction controls.

Student page:
- QR scanner.
- Location verification.
- Password fallback.
- Attendance confirmation.
- Personal attendance history.

Connect all controls to actual backend functionality.

### Technical Requirements

- Reuse the existing hostel_activities table and approved attendance event design.
- Preserve all six application-domain tables.
- Preserve the approved 39 JSON endpoint catalogue.
- Use the existing Router–Service–Repository–Model architecture.
- Enforce authentication, authorization and CSRF protection.
- Use transactional duplicate prevention.
- Persist attendance sessions so that a server restart does not erase them.
- Identify additional QR generation or scanning dependencies.
- Do not send student location information to external AI services.
- Report any required schema or API changes before implementing them.

### Testing

Prepare automated tests for attendance session creation, QR validation, expiration boundaries, GPS boundaries, password fallback, duplicate prevention, scope restrictions, concurrency, corrections and audit preservation.

Preserve the existing 124-test baseline.

### Engineering Documentation

Record the exact prompt, migration evidence, test designs, static inspection findings, silent decisions and actual limitations.

Do not fabricate defects or verification results.

### Verification Gate

The local user-name migration is authorized.

Generate and statically inspect Attendance Management source code and tests.

Do not execute the new automated test suite, install additional dependencies, connect to Supabase or begin Fee Management.

Display a compact consolidated report covering migration results, attendance features, modified files, dependencies, prepared tests, inspection findings and remaining blockers.

Stop for developer review.
````

## Attendance migration, Fee Management and Notice Management authorization

Developer reported 138 automated passes. Duration and warning count were not provided.

````text
Read AGENTS.md, approved specifications, API catalogue, database specifications, ADRs, implementation roadmap and Engineering Logs.

The developer reports 138 passing automated tests. Record this result without inventing execution duration or warning count.

The human authorizes the following implementation batch.

## Part A — Attendance Migration

- Verify the installed qrcode dependency and record its version.
- Include a compatible qrcode requirement in requirements.txt.
- Create and integrity-check a local database backup.
- Apply the prepared 0004 attendance migration to local SQLite.
- Verify preservation of accounts, rooms, allocations and existing records.
- Verify foreign-key integrity.
- Record actual migration results.
- Stop if migration fails.

Mark attendance as automated regression-verified, with browser camera, GPS and live PostgreSQL verification pending.

## Part B — Fee Management

Implement all approved fee-management APIs and functional student and warden interfaces.

### Mandatory Fee Rules

- Attached bathroom: Rs. 80,000 annually per student.
- Non-attached bathroom: Rs. 70,000 annually per student.
- Single, double and triple sharing do not affect the fee.
- Calculate fees automatically using the warden-confirmed bathroom type.
- Students cannot modify assessed fees.
- Allow assessment before room allocation when bathroom type has been confirmed.
- Allow only one annual assessment per student per academic year.
- Preserve previously posted assessments after room transfers.
- Do not automatically calculate surcharges or prorated fees.

### Student Functionality

- View total annual fee.
- View amount paid.
- View outstanding balance.
- View payment history.
- Make simulated full or partial payments.
- Enter a custom partial payment amount.
- Generate a simulated UPI QR code for the selected payment amount.
- Display simulated payment confirmation and receipt details.

### Warden Functionality

- Search students by USN and name.
- View confirmed bathroom type.
- Generate annual fee assessments.
- View individual student payment history.
- Filter fully paid, partially paid and unpaid students.
- View total assessed fees, recorded payments and outstanding balances.

### Payment Security

- Clearly label all payments and QR codes as simulated.
- Do not initiate real bank or UPI transactions.
- Store monetary amounts as integer paise.
- Reject zero, negative and excessive payments.
- Reject payments greater than the outstanding balance.
- Prevent duplicate payment references.
- Prevent concurrent overpayments through the approved transaction strategy.
- Preserve payment history.

## Part C — Notice Management

Implement the approved notice-management APIs and functional interfaces.

### Warden Functionality

- Create notices manually.
- Enter notice title and content.
- Select notice language.
- Save drafts.
- Edit drafts.
- Publish approved notices.
- Withdraw published notices.
- View notice history.

Supported languages:
- English
- Hindi
- Marathi
- Kannada

### Student Functionality

- View published notices belonging to their hostel.
- View notice title, content, language and publication date.
- Do not expose drafts or withdrawn notices.

### Business Rules

- Wardens manage notices only for their assigned hostel.
- Human approval is required before publication.
- Principal and HOD access must follow the approved read-only scope.
- Preserve publication and withdrawal history as supported by the approved data model.
- Keep the implementation compatible with the upcoming Gemini AI Notice Generator.
- Do not integrate Gemini yet.

## Part D — Common Requirements

- Preserve all 138 existing regression cases.
- Reuse the existing six application-domain tables.
- Preserve the approved 39 JSON endpoint catalogue.
- Follow Router–Service–Repository–Model architecture.
- Use existing authentication, authorization and CSRF protection.
- Preserve SQLite and PostgreSQL compatibility.
- Use the existing charcoal-and-red theme.
- Add functional navigation links to the relevant landing pages.
- Calculate all statistics using actual database records.
- Report required schema or API changes before implementing them.

## Part E — Testing

Prepare automated tests for:
- Attached and non-attached fee calculations.
- Independence of fees from sharing capacity.
- Unallocated student fee assessments.
- Duplicate annual assessments.
- Full and partial payments.
- Zero, negative and excessive payment amounts.
- Duplicate payment references.
- Concurrent overpayment prevention.
- Fee preservation after room transfer.
- Cross-hostel authorization.
- Notice creation and editing.
- Draft visibility restrictions.
- Notice publication and withdrawal.
- Supported and unsupported languages.
- CSRF protection.

## Part F — Engineering Records

Record the exact prompt.

Maintain separate module-specific Prompt, Inspection, Test Design and Review Records.

Perform static inspection after implementation.

Identify actual defects, specification gaps, silent decisions, security limitations and test gaps.

Do not fabricate debugging incidents, human approvals or test results.

## Verification Gate

The local attendance migration is authorized.

Implement Fee Management and Notice Management and prepare their automated tests.

Do not execute the new test suite, connect to Supabase, integrate Gemini or deploy the application.

Display one consolidated report containing:

1. Attendance migration results.
2. Implemented fee features.
3. Implemented notice features.
4. Created and modified files.
5. API endpoints.
6. Static inspection findings.
7. Prepared tests.
8. Additional dependencies.
9. Remaining limitations and blockers.

Stop for developer review.
````


### Attendance migration follow-up

Authorization and the complete request are recorded above. Scope was restricted to the existing local SQLite database. The request also authorized declaring the already installed QR renderer. The developer's 138-test report supplies pass count only.

### Fee Management implementation prompt record

The exact fee mandate is Part B of the preserved prompt. Applied fixed annual bathroom rates, confirmed pre-allocation assessments, immutable snapshots, and explicit simulated confirmations. The existing assessment list gains optional warden roster, status, search and aggregate fields. The existing intent adds an SVG data URL. The application uses an explicitly selected start year and a five-minute signed simulator intent. There is no production bank flow or fee-adjustment policy.

### Notice Management implementation prompt record

The exact notice mandate is Part C of the preserved prompt. Existing list and detail routes now expose active publications within Principal and HOD read scopes. Department eligibility is derived from current active students in each hostel because notices are hostel-scoped. Warden approval binds the draft's content digest and publishes atomically. The implementation accepts manual authoring and leaves AI receipt verification and published revision handling to their future scopes.

## Gemini AI implementation authorization

The developer reported 150 automated passes. Duration and warning count were not supplied. Exact request follows.

````text
Read AGENTS.md, approved project specifications, API catalogue, data model specifications, accepted ADRs, implementation roadmap and Engineering Logs.

The developer reports 150 passing automated tests. Record the actual result without inventing execution duration or warning count.

Mark Fee Management and Notice Management as automated regression-verified, with browser verification pending.

The human authorizes implementation of the two approved Gemini AI features.

## Part A — Shared Gemini Integration

Create a reusable Gemini AI service for both approved AI features.

Requirements:
- Use the currently supported official Google Gemini SDK.
- Verify SDK and model compatibility using official Google documentation.
- Use GEMINI_API_KEY through environment configuration.
- Make the Gemini model configurable through GEMINI_MODEL.
- Never hardcode API keys.
- Never expose API keys to frontend JavaScript.
- Implement request timeouts and bounded retries.
- Validate AI-generated responses.
- Handle quota exhaustion, unavailable models, invalid responses and network failures.
- Preserve manual functionality when Gemini is unavailable.
- Mock external AI requests in automated tests.
- Do not send actual student personal information to Gemini.
- Prevent user-provided content from overriding system instructions.
- Do not allow AI responses to directly execute database operations.

## Part B — AI Complaint Assistant

### Student functionality

Add an AI Assist button to the complaint submission form.

Allow the student to enter a complaint in ordinary language.

Gemini should:
- Suggest a concise complaint title.
- Improve the complaint description.
- Classify the complaint category.
- Suggest an appropriate priority.

Allowed categories:
- Electrical
- Plumbing
- Cleanliness
- Internet
- Furniture
- Safety
- Other

Allowed priorities:
- Low
- Medium
- High

Display generated suggestions in editable fields.

The student must review and explicitly submit the complaint.

Do not invent complaint details or automatically submit AI-generated content.

### Warden functionality

Add an AI Suggest Solution button to complaint details.

Gemini should provide:
- A brief problem summary.
- Suggested resolution steps.
- Suggested preventive measures where appropriate.

The warden must review all suggestions.

AI must not automatically resolve complaints, change complaint status or contact external parties.

## Part C — AI Notice Generator

Add an AI Generate Notice option to the warden notice-management interface.

Warden inputs:
- Notice topic.
- Important information.
- Preferred language.
- Optional tone.

Supported languages:
- English
- Hindi
- Marathi
- Kannada

Gemini should generate:
- A suitable notice title.
- Clear and professional notice content.
- Appropriate wording in the selected language.

Display generated content as an editable draft.

The warden must explicitly review, approve and publish the notice.

Never allow AI to publish notices automatically.

Do not invent dates, timings, fees, rules or institutional policies that were not supplied.

## Part D — Security and Privacy

- Redact personal information before sending text to Gemini.
- Do not send student names, USNs, phone numbers, credentials, GPS coordinates, payment details or confidential institutional records.
- Enforce existing authentication, role-based authorization, hostel scope and CSRF protection.
- Validate input length and generated output.
- Treat AI output as untrusted content.
- Prevent HTML and JavaScript injection.
- Apply appropriate AI request throttling.
- Avoid logging sensitive request content.
- Clearly identify AI-generated suggestions in the interface.
- Preserve human approval requirements.

## Part E — User Interface

Preserve the existing charcoal-and-red HostelSphere theme.

Add:
- AI Assist buttons.
- Loading indicators.
- Editable generated suggestions.
- Regenerate controls.
- Manual fallback options.
- Clear AI error messages.
- Human review and approval controls.

Integrate these controls into existing complaint and notice pages.

Do not create an unrelated chatbot or additional AI features.

## Part F — Automated Testing

Prepare tests covering:
- Successful mocked Gemini responses.
- Complaint category validation.
- Complaint priority validation.
- Invalid AI-generated JSON.
- Missing API key.
- API timeout.
- Quota exhaustion.
- Unsupported notice language.
- Prompt injection attempts.
- Personal-information redaction.
- Unauthorized AI requests.
- Cross-hostel access.
- CSRF protection.
- Manual fallback.
- Prevention of automatic complaint submission.
- Prevention of automatic complaint resolution.
- Prevention of automatic notice publication.

Preserve all 150 existing regression cases.

Do not require a real Gemini API key for automated tests.

## Part G — Architecture and Engineering Records

- Preserve six application-domain tables.
- Preserve the approved 39 JSON endpoint catalogue.
- Reuse existing AI endpoint placeholders.
- Follow the Router–Service–Repository–Model architecture.
- Update requirements.txt and .env.example as required.
- Never include actual API credentials in source code or documentation.
- Record the exact prompt.
- Update Prompt, Inspection, Test Design and Review Records.
- Document actual limitations, silent decisions and inspection findings.
- Perform static inspection.
- Do not fabricate test results, defects or approvals.

## Verification Gate

Generate both AI features and their automated tests.

Do not:
- Install additional dependencies.
- Execute automated tests.
- Request or expose an actual API key.
- Make live Gemini API requests.
- Modify existing local database records.
- Connect to Supabase.
- Deploy the application.

Display one consolidated report containing:

1. Shared Gemini architecture.
2. AI Complaint Assistant functionality.
3. AI Notice Generator functionality.
4. Required dependencies.
5. Environment configuration.
6. API endpoints.
7. Security and privacy controls.
8. Created and modified files.
9. Prepared automated tests.
10. Static inspection findings.
11. Remaining limitations.

Stop for developer review.
````

### Shared Gemini service and AI Complaint Assistant

Parts A, B and D of the exact prompt authorize the shared provider and the complaint interfaces. The implementation uses fixed issue concepts, bounded provider attempts, structured response validation and explicit approval through the existing complaint resource write. Solution review binds the warden, case snapshot and reviewed text. No provider-generated output receives database tools or permissions.

### AI Notice Generator

Parts C, D and E of the exact prompt authorize the existing notice generator endpoint and warden editor controls. The generator accepts topic, important information, language and optional tone. The exact raw text remains local. Date, time and fee details can be added by the warden to the editable draft. Separate approval and publication still use the persisted revision. All other approvals and exclusions are in the preserved prompt above.

## Isolated browser and live Gemini verification authorization

Developer-reported baseline: 173 automated passes in 28.22 seconds. Exact request follows. No key value was supplied in the prompt or recorded.

````text
Read AGENTS.md, approved project specifications, implementation roadmap and Engineering Logs.

The developer reports 173 passing automated tests in 28.22 seconds.

The Gemini API key has been configured privately in the local .env file.

The human authorizes automated end-to-end browser testing and live Gemini integration testing to replace repetitive manual verification.

## 1. Testing Infrastructure

- Use Python Playwright for automated browser testing.
- Use Chromium in headless mode.
- Install required testing dependencies and browser binaries if permitted.
- Use a separate temporary testing database.
- Apply all required migrations to the temporary database.
- Seed synthetic accounts and test records.
- Start and stop an isolated application server automatically.
- Do not modify the retained hostelsphere.db.
- Do not expose or print the Gemini API key.
- Verify that .env is excluded from Git.

## 2. Automated Browser Workflows

Test the following complete workflows using actual browser interactions:

Authentication:
- Login with all four roles.
- Invalid credentials.
- Logout.
- Protected page access.
- Role-based navigation.

Room Management:
- Configure room positions.
- Search students by USN and name.
- Verify room recommendations.
- Allocate and transfer students.
- Verify occupancy statistics.

Complaint Management:
- Submit a complaint.
- Acknowledge it as warden.
- Mark it in progress.
- Resolve it.
- Request reopening as student.
- Verify reopening approval and audit history.

Visitor Management:
- Register a visitor.
- Verify active visitor records.
- Complete checkout.
- Verify visitor history.
- Reject duplicate checkout.

Attendance:
- Create an attendance session.
- Verify QR generation and rotation.
- Simulate browser geolocation.
- Verify inside and outside geofence behavior.
- Verify supervised password fallback.
- Reject duplicate attendance.
- Verify attendance history and correction audit.
- Clearly distinguish simulated GPS and QR testing from physical-device testing.

Fee Management:
- Assess Rs. 80,000 for attached bathrooms.
- Assess Rs. 70,000 for non-attached bathrooms.
- Verify independence from sharing capacity.
- Generate simulated payment QR.
- Complete partial and remaining payments.
- Verify balances and payment history.
- Reject overpayments.
- Never initiate real financial transactions.

Notice Management:
- Create and edit a notice.
- Approve and publish it.
- Verify student visibility.
- Withdraw it.
- Verify visibility restrictions.

## 3. Live Gemini Testing

Load the API key securely from the existing .env configuration without displaying it.

- Verify the configured Gemini model is available.
- Use a small bounded number of actual Gemini requests.
- Test student complaint assistance.
- Test warden solution suggestions.
- Test AI notice generation.
- Validate generated output and human approval controls.
- Use synthetic, non-sensitive information only.
- Verify manual fallback when appropriate.

If the configured model is unavailable, report available compatible models without silently changing the configuration.

Do not repeatedly retry quota or authentication failures.

## 4. Security Verification

Test role restrictions, cross-hostel access, CSRF enforcement, student record ownership and unauthorized operations.

Ensure no credentials, API keys, GPS coordinates or sensitive information appear in test reports or screenshots.

## 5. Automated Evidence

Create reusable browser testing scripts and a test report.

Capture screenshots of important successful workflows and failed browser tests where appropriate.

Store evidence in a dedicated testing evidence directory.

Record:
- Actual test counts.
- Passed, failed and skipped cases.
- Execution duration.
- Actual defects.
- Live Gemini verification results.
- Remaining physical-device limitations.

Label automated browser verification accurately. Do not describe it as human manual verification.

Update Engineering Logs using actual execution evidence.

## 6. Execution Authorization

The human authorizes:
- Installing browser testing dependencies.
- Creating isolated test databases.
- Running automated browser tests.
- Starting and stopping isolated local servers.
- Making bounded live Gemini test requests.
- Running the complete existing regression suite.

If a test fails, diagnose the cause and report whether it is an application defect, test defect or environment limitation.

Do not silently weaken assertions, bypass security controls or fabricate passing results.

Do not modify application business logic, connect to Supabase or deploy without further approval.

Provide one consolidated report containing:
1. Browser test results.
2. Live Gemini results.
3. Regression test results.
4. Detected defects.
5. Screenshots and evidence locations.
6. Modified testing files.
7. Remaining blockers.

Stop for developer review.
````

## Browser timeout debugging, room lookup and dashboard authorization

Exact developer request follows.

````text
Read AGENTS.md, approved specifications, implementation roadmap and Engineering Logs.

The developer has successfully installed Playwright and Chromium through normal PowerShell.

The developer executed:
.\.venv\Scripts\python.exe -B -m testing.browser_workflows

Actual results:
- Passed: 0
- Failed: 9
- Skipped: 0
- Duration: 78.84 seconds
- All nine workflows returned TimeoutError.
- Most failed after approximately 8.3 seconds.
- Playwright version: 1.66.0.
- Temporary database revision: 0004_attendance_settings.
- Failure screenshots were captured.

The existing regression baseline remains 173 passing tests.

The human authorizes the following combined debugging and development batch.

## Part A — Diagnose Browser Testing Failures

Inspect:
- testing/browser_workflows.py
- testing_evidence/browser-results.json
- All nine failure screenshots
- Application login templates and JavaScript
- Test account configuration
- Isolated server startup and readiness checks
- Playwright selectors and timeout settings

Identify the exact operation causing each TimeoutError.

Investigate whether all workflows share a common authentication or navigation failure.

Correct confirmed test infrastructure defects and application defects supported by evidence.

Do not simply increase timeouts, weaken assertions or bypass authentication to obtain passing results.

Improve the browser runner to record:
- Failed operation.
- Sanitized exception details.
- Current page path.
- Relevant browser errors.
- Screenshot location.
- Actual failure classification.

Update the consolidated REPORT.md after each verification run so it does not contain stale results.

## Part B — Fix Student Name Search

The previous isolated HTTP verification confirmed that Room Management accepts USN but rejects student-name searches with HTTP 422.

Implement:
- Search by USN.
- Search by full or partial student name.
- Case-insensitive matching.
- Multiple matching student results.
- Display student name, USN and current room.
- Restrict results to active students belonging to the assigned hostel.
- Handle empty and unmatched searches.
- Preserve existing USN lookup behavior.

Reuse the existing endpoint structure.

Add regression tests covering these requirements.

## Part C — Complete All Four Dashboards

Implement professional, responsive dashboards using the existing charcoal-and-red theme.

### Student Dashboard

- Student name and USN.
- Current room and allocation details.
- Personal attendance summary.
- Complaint status summary.
- Annual hostel fee.
- Amount paid and outstanding balance.
- Latest published notices.
- Navigation to all available student features.

### Warden Dashboard

- Total hostel students.
- Configured and unconfigured rooms.
- Total capacity, occupied beds and available beds.
- Complaint statistics.
- Present and absent student counts for a clearly identified attendance session.
- Active visitors.
- Annual fee assessments, collections and outstanding amounts for a clearly identified academic year.
- Recent notices.
- Navigation to all management features.

### Principal Dashboard

- Campus-wide hostel statistics.
- Hostel-wise occupancy.
- Attendance summaries.
- Complaint summaries.
- Fee collection summaries.
- Visitor statistics.
- Read-only access.

### HOD Dashboard

- Department-specific hostel student statistics.
- Room allocation summaries.
- Attendance summaries.
- Complaint summaries.
- Relevant fee statistics within approved access scope.
- Read-only access.

All dashboard data must come from actual database queries.

Do not use randomly generated or hardcoded statistics.

Handle empty databases, missing allocations and unavailable attendance sessions correctly.

Preserve approved role permissions and data isolation.

## Part D — UI Improvements

- Consistent sidebar navigation.
- Responsive mobile layout.
- Consistent dashboard cards.
- Readable tables.
- Clear status indicators.
- Loading and empty states.
- Success and error messages.
- Consistent logout controls.
- Accessible form labels.
- Preserve all previously implemented functionality.

## Part E — Verification

Preserve the existing 173 regression tests.

Add tests for student-name search, dashboard calculations and authorization scopes.

Update browser workflows to cover the completed dashboards.

Run automated verification where the environment permits.

If Windows sandbox restrictions prevent execution, provide the exact commands for the developer's normal PowerShell terminal.

Do not classify blocked or skipped tests as passing.

## Part F — Engineering Records

Record:
- Actual nine browser failures.
- Confirmed root causes.
- Debugging evidence.
- Implemented corrections.
- Student-name search capability improvement.
- Dashboard implementation.
- Test designs.
- Actual execution results.
- Remaining limitations.

Preserve previous evidence and distinguish genuine defects from test infrastructure failures.

## Constraints

- Preserve six application-domain tables.
- Preserve 39 JSON API endpoints unless a required change is explicitly approved.
- Preserve existing room and fee rules.
- Do not modify the retained production-like SQLite database during testing.
- Do not expose the Gemini API key.
- Do not connect to Supabase or deploy yet.
- Do not fabricate verification results.

Provide one consolidated report covering debugging findings, corrections, dashboard implementation, modified files, automated tests and remaining blockers.

Stop for developer review.
````

## Groq Cloud cutover and deployment readiness authorization

Exact developer request follows. The verified baseline was 186 regression cases and 10 Chromium workflows. The developer ended Gemini debugging and authorized no external deployment or Supabase connection.

````text
Read AGENTS.md, approved project specifications, existing AI integration, implementation roadmap and Engineering Logs.

The human approves replacing Gemini with Groq Cloud as the active AI provider.

The latest verified baseline is:
- 186 regression tests passed.
- 10 automated Chromium workflows passed.
- Six domain tables.
- 39 JSON API endpoints.

Gemini direct generation succeeded, but the configured application requests continued to fail. The latest diagnostic returned HTTP 400 INVALID_ARGUMENT. The precise incompatible setting remains unresolved.

Stop further Gemini debugging.

## Part A — Groq Integration

Implement Groq Cloud as the active AI provider.

Official documentation:
https://console.groq.com/docs/quickstart
https://console.groq.com/docs/models
https://console.groq.com/docs/structured-outputs

Requirements:
- Use the official Groq SDK or the existing HTTPX dependency, selecting the simplest reliable approach.
- Use GROQ_API_KEY and GROQ_MODEL environment configuration.
- Consider openai/gpt-oss-20b or another currently available model supporting structured output.
- Verify the actual supported model through official documentation and live availability when possible.
- Prefer a model available within the developer's free quota.
- Do not hardcode credentials.
- Do not automatically enable paid usage.
- Preserve strict response validation.
- Preserve bounded retries, request timeouts and throttling.
- Preserve manual fallback.
- Disable Gemini as the active provider.
- Do not delete historical Gemini engineering evidence.

## Part B — Preserve Both AI Features

Student Complaint Assistant:
- Generate title and description.
- Classify category.
- Recommend priority.
- Require student review and submission.

Warden Complaint Assistant:
- Generate problem summary.
- Suggest resolution steps.
- Suggest preventive measures.
- Never automatically resolve complaints.

AI Notice Generator:
- Generate title and notice content.
- Support English, Hindi, Marathi and Kannada.
- Require separate human approval before publication.

Reuse existing frontend controls, routes, services and validation wherever possible.

Replace Gemini-specific user-facing labels with provider-neutral AI labels or Groq labels.

## Part C — Security and Privacy

Preserve all existing:
- Personal-information filtering.
- Authentication.
- Authorization.
- Hostel and department scopes.
- CSRF protection.
- Human approval requirements.
- Output validation.
- Prompt-injection protections.

Do not give the model tools or database access.

Never transmit actual student records, credentials, GPS coordinates, payment details or confidential information.

## Part D — Automated Verification

Prepare a reusable Groq live verification runner.

Before exercising complete AI workflows, verify:
1. The configured model is accessible.
2. Minimal text generation succeeds.
3. Structured JSON generation succeeds.

Then test:
- Student complaint assistance.
- Warden solution suggestions.
- AI notice generation.
- Multilingual output.
- Manual fallback.

Use bounded requests and synthetic information only.

Preserve the existing regression coverage and all 10 browser workflows.

Update provider-specific mocked tests without weakening existing security assertions.

Run all automated tests where permitted.

If live network restrictions occur, provide one exact PowerShell command for the developer to run outside the sandbox.

## Part E — Deployment Readiness and Security Audit

To accelerate project completion, also prepare the following:

- Bandit security audit.
- Dependency integrity checks.
- Secret exposure inspection without printing secret values.
- Production environment configuration.
- PostgreSQL compatibility inspection.
- Render deployment configuration.
- Production startup and migration instructions.
- Health-check configuration.
- HTTPS and secure cookie configuration.
- Production demo-account safety.
- Updated README and API documentation.
- Appropriate Git ignore rules.

Do not connect to actual Supabase or deploy yet.

## Part F — Engineering Documentation

Create ADR-004 — AI Provider Selection.

Document:
- Previous Gemini architecture.
- Actual Gemini failures and diagnostic results.
- Human-approved decision to adopt Groq.
- Alternatives considered.
- Benefits and limitations.
- Preservation of existing security and human approval controls.

Update all relevant Engineering Logs.

Do not fabricate verification evidence.

## Constraints

- Preserve six domain tables.
- Preserve 39 JSON endpoints.
- Preserve room and fee rules.
- Preserve all four dashboards.
- Preserve existing database records.
- Never expose API keys.
- Do not commit credentials to Git.

Provide a consolidated report containing:
1. Groq implementation.
2. Recommended model and configuration.
3. Required dependencies.
4. Regression and browser verification.
5. Live verification status.
6. Security audit findings.
7. Deployment readiness.
8. Modified files.
9. Remaining blockers.
10. Exact next commands.

Stop for developer review.
````


## Final QA Defect Corrections

Developer-authorized scope is the three confirmed QA defects. The prompt directed, “Cancel must discard every unsaved modification,” “Reopening must display the latest persisted account details,” “Implement proper Unicode PDF rendering,” and “Fix the responsive layout using shared CSS where appropriate.” It required the targeted tests, a single complete pytest run, affected browser workflows including cross-device payment, Bandit, dependency and secret checks, and safe rollout preparation. The developer explicitly barred commits, pushes, deployments and automatic production data changes. Operator reported backup/restore, local PostgreSQL revision 0006 and a 12-field mapping rehearsal succeeded. No new production execution was authorized.


## Deployed portal redesign and workflow simplification

The developer reported deployed commit `bdba648`, production revision 0006 and an earlier 249-test baseline. They authorized a consolidated redesign in a clean checkout outside OneDrive, including strictly read-only attendance history, retirement of supervised attendance marks, manual complaints with no reopening, and one-field notice AI with review. They requested preserved historical data, payment behavior and Render automatic deployment. They did not authorize production writes, commits, pushes or deployment.


## Targeted notice generation correction

The developer reported the deployed redesign at `0ac0738` and supplied this exact public instruction: “internet will not available for tommorow on 13 dec and from 6am to 6 pm. it will availble after than sorry for inconvience”. The approved task was to reproduce the rejection, preserve dates, times, amounts and meaning, add sanitized diagnostics, verify the notice workflow in isolation, and attempt bounded live Groq verification using private configuration. Existing publication approval, privacy safeguards, other workflows and production data were to be preserved. No commit, push or deployment was authorized.
