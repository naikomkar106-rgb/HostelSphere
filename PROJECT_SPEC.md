# HostelSphere — Smart Hostel Management System

## 1. Problem Statement

Traditional hostel management relies on manual registers, fragmented records and inefficient communication. HostelSphere centralizes hostel operations through a secure, role-based web application with AI-assisted features.

## 2. User Roles

- Student: Access their own records, including personal room details, fees, attendance, complaints and notices.
- Warden: Manage assigned hostel rooms, students, attendance, visitors, complaints and notices. Register students for their assigned hostel.
- Principal: Read-only access to campus-wide hostel operations and statistics.
- HOD: Read-only access to hostel records within their department.
- Administrator: Institution-wide account management and dashboards, with explicit hostel selection for operational management.

## 3. Normal Features

1. Secure login using the selected account type and an eligible student identifier, staff identifier or registered email, with role-based authorization.
2. Student dashboard.
3. Warden dashboard.
4. Principal dashboard.
5. HOD dashboard.
6. Room management, occupancy tracking and allocation suggestions based on room preference and available capacity. Wardens confirm allocations.
7. Complaint submission, tracking and resolution.
8. Dynamic QR attendance with GPS verification, with warden-supervised password-based attendance as an alternative.
9. Warden-managed visitor registration, including visitor name, contact, purpose, host student, entry time and exit time.
10. Hostel fee management, simulated UPI QR payments, partial payments and payment history.
11. Role-specific, database-driven dashboard statistics refreshed on page load, with a manual refresh option.

## 4. AI Features

### AI notice writing assistant

- Accept one public, natural-language instruction and return an editable title and body.
- Use Groq with local privacy screening, structured output, manual fallback and no automatic publication.
- Support English, Hindi, Marathi and Kannada using explicit language instructions or script inference.
- Preserve the meaning, supplied facts and consequences. The warden previews, edits and explicitly approves before publication.
- Complaint submission and resolution are manual. Existing AI suggestions and reopening records remain historical.

## 5. Business Rules

- Attached room fee: INR 80,000 per academic year.
- Non-attached room fee: INR 70,000 per academic year.
- Use a fixed annual assessment without automatic prorated recalculation.
- Prevent duplicate fee assessments and overpayments.
- Payments are simulated, not real bank transactions.
- Prohibit room allocation beyond capacity.
- Prevent duplicate attendance for the same session. New marks require student QR and location verification. Attendance history is read-only and retains historical correction events.
- Enforce student ownership, assigned-hostel access for wardens, read-only campus-wide access for the Principal, and read-only department-level access for HODs.
- AI-generated content requires human approval.

## 6. Technical Requirements

- Python, FastAPI, SQLAlchemy and Jinja2.
- HTML, CSS and JavaScript frontend.
- Professional KLE institutional theme with charcoal and red accents. Use official logos only when authorized.
- SQLite for local development.
- Supabase PostgreSQL for online deployment.
- Configurable DATABASE_URL.
- JWT authentication and bcrypt password hashing.
- One role per account. Create demo accounts through database seeding. There is no additional administrator role.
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

## 10. Approved Human Decisions

The human approved D01–D11 on 2026-12-10 (Asia/Kolkata).

### D01 — Identity and Accounts

- Student login using USN.
- Staff login using unique staff IDs.
- One role per account.
- Create demo accounts through database seeding.
- The original four-role decision is retained as historical context. The approved post-deployment administrator enhancement in Section 13 extends it.


### D02 — Role Permissions

- Students access their own records.
- Wardens manage their assigned hostels.
- Principal has read-only campus-wide access.
- HOD has read-only department-level access.


### D03 — Room Management

- Suggest rooms based on room preference and available capacity.
- Each hostel has 72 fixed positions across Ground (G1–G18), First (F1–F18), Second (S1–S18) and Third (T1–T18). List floors in that order and room numbers numerically within each floor. Use the same tie-break after room preference and available beds in suggestions.
- Wardens configure each position independently with single, double or triple sharing and attached or non-attached bathroom. Unconfigured positions have no room record or allocatable beds. Fixed labels cannot be renamed.
- Sharing capacity does not affect the annual fee. The confirmed bathroom type at assessment sets the rate. Room configuration and transfers do not recalculate a posted assessment.
- Warden confirms room allocation.
- Over-capacity allocation is prohibited.


### D04 — Complaints

- Categories: Electrical, Plumbing, Cleanliness, Internet, Furniture, Safety and Other.
- Priorities: Low, Medium and High.
- Warden manages complaint resolution.
- Students approve AI-assisted complaints before submission.
- Wardens review AI-suggested solutions.


### D05 — Attendance

- Dynamic QR code with GPS verification.
- Warden-supervised password-based attendance as an alternative.
- Persist attendance sessions. Default to 15 minutes, a 60-second QR lifetime and a 100-metre geofence radius. Wardens can configure the center and radius and close sessions early.
- Students check in for themselves within their own hostel. A warden can supervise password check-in only for students in the same assigned hostel. Prevent duplicates across the two methods.
- Record mandatory correction reasons and preserve the original record. Wardens can review attendance for their hostel. The Principal and HOD have read-only access within their approved scopes.
- Validate distance on the server. Request student location only for an individual check-in and keep it out of persistent records. Client-provided location can be spoofed.


### D06 — Visitors

- Warden manages visitor registration.
- Record visitor name, contact, purpose, host student, entry and exit times.


### D07 — Fees

- Attached room: INR 80,000 per academic year.
- Non-attached room: INR 70,000 per academic year.
- Sharing capacity has no effect on the annual charge. Use the warden-confirmed bathroom type, including for an unallocated student.
- Fixed annual assessment without automatic prorated recalculation.
- Simulated UPI payments support full or partial settlement with explicit confirmation and receipt history. QR payloads stay in the app simulator and cannot initiate banking transactions.
- Prevent duplicate assessments and overpayments.


### D08 — Dashboards

- Role-specific database-driven statistics.
- Refresh data on page load.
- Provide a manual refresh option.
- Show personal records to students, assigned hostel operations to wardens, campus aggregates to the Principal and department aggregates to the HOD. Identify the attendance session and academic year used for each summary.
- Room Management supports exact USN and case-insensitive full or partial name lookup of active students in the warden's assigned hostel. Results show the student's name, USN and current room status.


### D09 — Notices

- Wardens generate, edit, publish and withdraw notices for their assigned hostel.
- Support English, Hindi, Marathi and Kannada.
- Require explicit warden approval of the exact draft before publication. Keep publication and withdrawal history.
- Students see active notices for their hostel. The Principal can read active notices campus-wide. HODs can read active notices directed to a hostel with an active student from their department.


### D10 — AI Privacy

- Send only locally projected, fixed operational concepts to Groq.
- Never transmit confidential student details, credentials or precise GPS information.


### D11 — Institutional Design

- Professional charcoal-and-red institutional theme.
- Use official logos only when authorized.

## 11. Final design approvals

The human approved G01–G03, the six-table design, the 38-endpoint baseline and all three ADRs. Phase 1 requires a separate implementation go-ahead.

- **G01 — Complaint reopening.** Only the owner of a resolved complaint can request reopening. A warden in the recorded hostel approves or rejects. Only approval changes status to Reopened. Prevent duplicate pending requests and preserve relevant prior actions in HostelActivity.
- **G02 — Visitor checkout correction.** Only a scoped warden can correct a missing checkout. Store the reason, actor and time, preserve the original record and correction history, and reject a checkout earlier than entry.
- **G03 — Fees without room allocation.** Store preferred room type separately from room assignment. A scoped warden confirms room type before assessment. A student with no room can be assessed at INR 80,000 for attached or INR 70,000 for non-attached. Later allocation must match the confirmed type. Existing annual assessments remain fixed.

## 12. Phase 2 design corrections

- Store account activation in `users.is_active`, non-null and true by default, with a follow-up migration that preserves the existing rows. Reject inactive users at login and during authenticated requests.
- Phase 2 included authenticated, CSRF-protected logout, bringing that baseline to 39 API pairs and six tables. The later Admin enhancement adds an audit table and account endpoints.
- Store optional full names for all user roles. Backfill only the four reserved demo identities and keep the other names unset until supplied from an approved source.
- Account status changes require authorized administration. Section 13 supersedes the original reactivation limitation with persisted account-wide session revocation.

## 13. Administrator and account onboarding

- The initial hosted release lacked onboarding. The developer approved an Administrator role with institution-wide dashboards and account administration. Hostel operations require explicit selection of an approved hostel. Existing role permissions are preserved.
- Administrators register staff and students, edit permitted account fields, reset passwords, manage activation and eligible role/scope assignments, and preserve at least one active administrator. Wardens can register students for their own hostel only.
- Students use SRN or USN or registered email. Staff and administrators use their IDs or registered emails with the existing account-type selector. Account changes and password resets revoke prior sessions. A password change requires the current password.
- Staff contact the Admin for verified corrections outside HostelSphere. There are no invitations, external email flows or automatic approvals. The first Admin is provisioned interactively by an operator. Existing account IDs, credentials and allocations remain compatible. The authorized design now has seven domain tables and 44 versioned API pairs. See [ADR-005](docs/adr/ADR-005-administrator-account-management.md).

## 14. Final UAT enhancement

- Canonical hostels are Sharada Girls Hostel and Anuj Boys Hostel. Each retains 72 fixed configurable positions. Eight centralized department codes supply user-facing labels. Existing legacy assignments require an operator map.
- Only the assigned warden may change the active academic year. Historical finance and attendance records remain unchanged. Human-facing times use Asia/Kolkata and AM/PM.
- Attendance uses scheduled sessions and a single rotating common QR. A corrected effective record makes the student present for the institutional date. Pending and unrecorded are distinct from final absences. HOD sees their department across both hostels. Principal sees institutional aggregates.
- HostelSphere Pay uses persistent orders with Demo UPI or QR checkout. Both methods update the same integer-paise fee ledger after explicit authorization. Receipts are marked as demonstrations.
- Notice audiences may target the hostel or one department in that hostel. The AI receives fixed public topics, and human approval remains required.
- Shared responsive components support role-specific dashboards and separate account editing, password reset and activation actions. Admin confirms their password before resetting another account.

## 15. Remaining implementation details

These implementation details await review.

| Decision | Open design questions |
| --- | --- |
| D01 | Formal account recovery, audit retention and any future external identity integrations. |
| D02 | Who maintains hostel and department assignments, and which individual fields and records the Principal and HOD may view. |
| D03 | Transfer history and any future changes to allocation or confirmation workflow. |
| D04 | Complaint assignment, optional lifecycle shortcuts and solution-review audit detail. |
| D05 | Session ownership, nondefault bounds, geofence center and accuracy, password provisioning and late check-in rules. |
| D06 | Visit approval rules, contact access and retention, and checkout audit retention. |
| D07 | Academic-year boundaries, simulator intent details, and manual fee adjustments and reversals. |
| D08 | Metrics, date ranges, and filters for each dashboard. |
| D09 | Recipient targeting within an assigned hostel, approval recording, how published edits are handled, and whether a notice can have multiple language versions. |
| D10 | Redaction rules and verification, the permitted fields and retention for local logs and records, and access to student, visitor and GPS data. |
| D11 | Which official logos are authorized and who grants authorization. |

## 16. Professional portal and simplified workflows

These developer-approved requirements supersede the corresponding earlier workflow decisions in sections 10–14. Portal pages share institutional navigation, active scope, account controls, compact tables and responsive forms. Styling is inspired by the institutional palette. HostelSphere is an academic project.

Wardens schedule and close attendance, display the common QR and view authorized history. No role can void, reinstate or manually record attendance. Historical records stay intact. Complaints follow a manual lifecycle with a final resolved state. Historical reopened complaints may finish the existing workflow. The visitor registry uses the existing name, contact, student, purpose, and recorded entry/exit fields with no language input. Payment and fee policies remain governed by the existing approved design.
