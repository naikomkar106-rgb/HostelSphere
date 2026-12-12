# HostelSphere relational data model specification

**Status:** DB01–DB12, the nullable room relationship, the six-table design and G01–G03 are human-approved. The developer approved database-backed account activation during Phase 2. The developer authorized the post-deployment Admin enhancement and seventh audit table. Revision 0005 is prepared. Production migration awaits separate approval.

## 1. Field conventions

All seven tables have the following fields. Types are SQLAlchemy-compatible names. **NN** means non-nullable, **Y** means nullable, **UQ** means unique, and **FK** means foreign key. An optional field defaults to NULL to represent absence or inapplicability. Required fields have no default unless listed. The service validates and trims required text and rejects blank values. FKs restrict deletion unless a future retention policy authorizes another behavior.

| Field | Type | Null | Key, default and reason |
| --- | --- | --- | --- |
| id | Integer | NN | PK, database-generated so identities are stable and independent of personal identifiers |
| created_at | DateTime(timezone=False) | NN | Service sets insertion time in UTC. Normalize aware input to UTC before storing and restore UTC awareness on reads. |

## 2. Entity and field specification

### UserAccount — users

| Field | Type | Null | Key, default or constraint |
| --- | --- | --- | --- |
| role | String(12) | NN | Check student, warden, principal, hod or admin. Require explicit selection. |
| full_name | String(120) | Y | Optional display name for all five roles. Missing names stay NULL. |
| email | String(254) | Y | Unique, normalized to lowercase by the service and checked at storage. Existing accounts default to NULL. |
| session_version | Integer | NN | Defaults to zero in ORM and database. Nonnegative. Advances on security-sensitive changes to invalidate cookies. |
| is_active | Boolean | NN | Default true in the ORM and database. Checked at login and on every protected request. |
| usn | String(32) | Y | UQ. Required for students only. |
| staff_id | String(32) | Y | UQ. Required for staff only. |
| password_hash | String(255) | NN | bcrypt hash supplied by authentication service |
| department_code | String(32) | Y | Validated code. Required for students and HODs, NULL for wardens, the Principal and Admins. |
| hostel_code | String(32) | Y | Validated code. Required for students and wardens, NULL for HODs, the Principal and Admins. |
| room_id | Integer | Y | FK rooms.id. Default NULL. A non-NULL value is allowed only for students and must reference an existing room. |
| preferred_room_type | String(12) | Y | Student-only. Default NULL. Check attached or non_attached. Independent of room_id. |
| confirmed_room_type | String(12) | Y | Student-only. Default NULL until warden confirmation. Check attached or non_attached. |
| room_type_confirmed_by | Integer | Y | Self-FK users.id. Required with confirmed type and confirmation timestamp. |
| room_type_confirmed_at | DateTime(timezone=False) | Y | Server UTC. Required with confirmed type and confirmer. |

**Checks and relationships.** Exactly one of USN and staff ID is present, in the branch appropriate to the role. A student has one hostel and department even before room allocation. A warden has one hostel, an HOD has one department, and the Principal has campus-wide read-only access. A database check requires NULL room_id for staff. Confirmation type, confirmer and time must be all NULL or all present. The service validates the confirmer's warden assignment or explicit Admin hostel. An Admin account stores no assigned hostel. Allocation and transfer must match the student's hostel and confirmed type. Preference is informational and can differ from confirmation. Reject changes that would leave an occupied room inconsistent with the confirmed type. Historical assessments remain fixed. The service normalizes login identifiers consistently before lookup and insertion. Format and case policy remain open.

**Account lifecycle.** Revision 0002 added activation. Revision 0005 preserves IDs, bcrypt hashes, roles, status and relationships, adds email and session version, and expands the role/scope checks. PostgreSQL changes constraints in place. SQLite rebuilds users transactionally and checks all foreign keys before commit. The last active administrator and role/scope changes are protected in the account service. SQLite serializes writes and PostgreSQL uses a transaction advisory lock plus row locks. See [ADR-005](adr/ADR-005-administrator-account-management.md).

**Privacy.** Exclude password hashes from API responses, dashboard queries, application logs and AI input. USNs and staff IDs are private identifiers. Seed demo accounts with generated or operator-supplied secrets through the configured environment, retaining only their hashes.

Revision `0003_user_full_name` adds the nullable name after account activation. It fills only the four reserved demo identities with the expected role and scope. Names for other accounts remain unset. Authorized pages use a missing-name fallback and never infer a person's name from an identifier.

### Room — rooms

| Field | Type | Null | Key, default or constraint |
| --- | --- | --- | --- |
| hostel_code | String(32) | NN | Validated hostel code. Part of UQ(hostel_code, room_number). |
| room_number | String(32) | NN | Part of UQ(hostel_code, room_number). |
| room_type | String(12) | NN | Check attached or non_attached. |
| capacity | Integer | NN | Check greater than zero. |

**Checks and relationships.** Each room belongs to one hostel and can house many students. Rank eligible rooms by preference match, then available beds descending, then room number ascending. Once a type is confirmed, only rooms of that type are eligible for allocation. A warden of the assigned hostel must confirm the allocation. Occupancy is the count of accounts assigned to the room. The allocation service validates role and scope and enforces capacity transactionally, including during capacity reductions. Index room_id for occupancy queries. Warden input records the student's preferred type independently of confirmation and allocation.

**Fixed room layout and configuration.** Each hostel has four fixed floors in the order Ground, First, Second, Third, with 18 positions per floor: G1–G18, F1–F18, S1–S18 and T1–T18. Derive floor and numeric position from the canonical label. A virtual position has no row until a warden supplies both capacity (1, 2 or 3) and bathroom type (attached or non-attached). The existing database keeps both fields non-null and retains the positive-capacity check. The service enforces the narrower sharing range, fixed labels and occupancy rules. No floor column, allocation flag or additional table is needed.

Room lists and suggestions use floor order and numeric position. Suggestions apply eligibility, preferred bathroom type and available beds first. No unconfigured position is an allocation candidate. Unrecognized legacy labels stay stored and remain visible through a student's own existing allocation, but are excluded from the fixed layout and new allocations. There is no automatic relabeling or capacity conversion. A canonical row with an old out-of-range capacity can be corrected by its warden, subject to occupancy, and is ineligible for new allocation until corrected.

Sharing capacity has no effect on the annual fee. Attached bathroom confirmation sets INR 80,000 and non-attached confirmation sets INR 70,000 at posting. Historical fee rows retain their assessed type and amount after a room edit or transfer.

**Privacy.** Limit occupant lists by role and scope. Students see their own allocation. Room labels and occupancy counts should be exposed only where the role requires them.

### Complaint — complaints

Historical fields below remain in the schema. The current service accepts only manual submissions. Resolved is final, and reopening and AI solution writes are retired. Previously reopened items can progress to resolution.

| Field | Type | Null | Key, default or constraint |
| --- | --- | --- | --- |
| student_id | Integer | NN | FK users.id. Complaint owner. |
| hostel_code | String(32) | NN | Validated hostel code. Scope captured when filed. |
| title | String(200) | NN | Student-approved submission text if assisted by AI. |
| description | Text | NN | Student-approved submission text if assisted by AI. |
| category | String(16) | NN | Check electrical, plumbing, cleanliness, internet, furniture, safety or other. |
| priority | String(8) | NN | Check low, medium or high. |
| status | String(16) | NN | Default submitted so new rows enter the queue. Check submitted, acknowledged, in_progress, resolved or reopened. |
| ai_assisted | Boolean | NN | Explicit origin flag from the submission workflow. |
| student_approved_at | DateTime(timezone=False) | Y | Required for AI-assisted submission and absent for manual submission. |
| suggested_solution | Text | Y | Optional internal AI suggestion. |
| solution_reviewed_by_id | Integer | Y | FK users.id. Paired with solution_reviewed_at. |
| solution_reviewed_at | DateTime(timezone=False) | Y | Requires a stored suggestion and reviewer. |
| resolved_by_id | Integer | Y | FK users.id. Paired with resolved_at. |
| resolved_at | DateTime(timezone=False) | Y | Required with resolver when resolved and absent in other states. |
| reopen_requested | Boolean | NN | Default false. True means a request is pending. |
| reopen_reason | Text | Y | Required and nonblank for pending or decided requests. |
| reopen_requested_at | DateTime(timezone=False) | Y | Server UTC, paired with reason. |
| reopen_decision | String(8) | Y | Check approved or rejected. NULL before decision. |
| reopen_decided_by | Integer | Y | FK users.id. Required with decision and decision timestamp. |
| reopen_decided_at | DateTime(timezone=False) | Y | Required with decision and deciding user. At or after request time. |

**Uniqueness, checks and relationships.** No additional UQ. Every complaint belongs to one student and one hostel. A warden can review or resolve many complaints. The service verifies the student personally approved the exact submitted content and the reviewer and resolver are wardens of the recorded hostel. Changing a suggestion clears its review metadata. Review and resolution are distinct actions. The service enforces Submitted → Acknowledged → In Progress → Resolved → Reopened, with Reopened → In Progress for repeat resolution. Only the owner can request reopening of a resolved complaint. A pending request requires resolved status, reason and request time, with the decision tuple NULL. Initially the flag is false and all metadata is NULL. A decision clears the pending flag and requires the complete request and decision tuples. The authorized hostel warden can decide exactly once per pending request. Approval moves status to reopened atomically. Rejection leaves it resolved. A new request replaces the latest snapshot. Existing request and decision audit events remain in hostel_activities. Serialize requests and decisions on the complaint row in PostgreSQL and use an immediate write transaction in SQLite. Append each request and decision audit event in the same transaction.

**Privacy.** Complaint text can contain sensitive details. Expose solution drafts to authorized wardens only. Minimize Groq input to fixed operational concepts and avoid copying raw complaint bodies into logs.

### HostelActivity — hostel_activities

New attendance rows are always QR/GPS. The service exposes no attendance correction or supervised password write. The stored method, correction and complaint-reopening variants below are retained for history, including effective void state. Visitor checkout and its separate correction audit remain operational.

One table for operational events with six explicit row kinds. Conditional fields must be populated only for their listed kinds.

| Field | Type | Null | Key, default or constraint |
| --- | --- | --- | --- |
| kind | String(25) | NN | Check session, attendance, correction, visit, visit_checkout_correction or complaint_reopen. |
| hostel_code | String(32) | NN | Validated hostel code. |
| student_id | Integer | Y | FK users.id. Required for attendance and visit. The student is the host for visits. |
| actor_id | Integer | NN | FK users.id. Authenticated actor recording the event. |
| session_id | Integer | Y | Self-FK hostel_activities.id. Required for attendance only. UQ(session_id, student_id). |
| attendance_id | Integer | Y | Self-FK hostel_activities.id. Required for correction only. |
| opened_at | DateTime(timezone=False) | Y | Session only, required. |
| closes_at | DateTime(timezone=False) | Y | Session only, required and later than opened_at. |
| closed_at | DateTime(timezone=False) | Y | Session only. Set by a warden for early closure. |
| geofence_latitude | Float | Y | Session only. Warden-configured latitude between −90 and 90. |
| geofence_longitude | Float | Y | Session only. Warden-configured longitude between −180 and 180. |
| qr_expiry_seconds | Integer | Y | Required for session only. Greater than zero. Snapshot of configured QR lifetime. |
| geofence_radius_m | Integer | Y | Required for session only. Greater than zero. Snapshot of configured geofence radius. |
| recorded_at | DateTime(timezone=False) | Y | Attendance only, required. Time of recorded check-in. |
| method | String(16) | Y | Attendance only, required. Check qr_gps or password. |
| correction_effect | String(12) | Y | Correction only, required. Proposed check void or reinstate. |
| correction_reason | Text | Y | Required and nonblank for attendance correction and visit_checkout_correction. |
| visit_id | Integer | Y | Self-FK hostel_activities.id and UQ when populated. Required only for visit_checkout_correction. |
| corrected_by | Integer | Y | FK users.id. Required only for visit_checkout_correction and equal to actor_id. |
| corrected_at | DateTime(timezone=False) | Y | Server UTC. Required only for visit_checkout_correction. |
| complaint_id | Integer | Y | FK complaints.id. Required only for complaint_reopen. |
| reopen_action | String(12) | Y | Required only for complaint_reopen. Check requested, approved or rejected. |
| reopen_event_reason | Text | Y | Required only for complaint_reopen. Snapshot of request reason. |
| visitor_name | String(120) | Y | Visit only, required. |
| visitor_contact | String(80) | Y | Visit only, required. Service validates and normalizes the contact phone number. |
| visit_purpose | String(240) | Y | Visit only, required. |
| entry_at | DateTime(timezone=False) | Y | Visit only, required. |
| exit_at | DateTime(timezone=False) | Y | Optional original checkout on visit. Required on visit_checkout_correction as the effective checkout timestamp. Otherwise NULL. |

**Checks and relationships.** Encode each kind's required and forbidden fields with explicit NULL checks. The service verifies self-reference kinds and equal hostel scope, including the correction's target. Sessions require opening and closing times, a positive QR lifetime and a positive geofence radius. Attendance requires an existing session, a student and one verification method. QR/GPS requires both checks. Password attendance is recorded under supervision by an assigned warden. Corrections require an existing attendance target, an authorized actor, a reason and an effect. Visits require a student host, contact details and entry time. Authorized wardens record entry and checkout. Checkout requires an open visit and must not precede entry. One session has many attendance records. One attendance record may have many correction events. A correction leaves the original row and uniqueness key in place. A proposed void or reinstatement is an appended event. The workflow for adding missing attendance or other corrections requires review. One visit has one student host. Index attendance_id for correction history. Serialize corrections for one attendance record, retain the original check-in, and derive its effective state from the latest correction in the serialized sequence.

| Event kind | Required fields beyond common fields and actor/hostel | Optional fields for this kind |
| --- | --- | --- |
| session | opened_at, closes_at, qr_expiry_seconds, geofence_radius_m | geofence_latitude and geofence_longitude for legacy rows, closed_at for manual closure. New sessions require a valid center pair in the service. |
| attendance | student_id, session_id, recorded_at, method | None |
| correction | attendance_id, correction_effect, correction_reason | None |
| visit | student_id, visitor_name, visitor_contact, visit_purpose, entry_at | exit_at |
| visit_checkout_correction | visit_id, exit_at, corrected_by, corrected_at, correction_reason | None |
| complaint_reopen | complaint_id, reopen_action, reopen_event_reason | None |

A checkout correction targets an unclosed source visit of the same hostel with no earlier correction. Only a scoped warden can append it. The service checks entry_at ≤ corrected exit_at ≤ corrected_at. Keep the original visit unchanged and derive effective exit from the recorded checkout or linked correction. Serialize ordinary checkout and correction on the visit row in PostgreSQL or with an immediate transaction in SQLite. UQ(visit_id) prevents multiple corrections for one missing checkout. Use effective exit to filter open visits. A complaint audit event targets an in-scope complaint and records the authenticated owner or warden, action, reason and created_at. Restrict audit-event reads to authorized views.

All other kind-specific fields must be NULL. The conditional database checks explicitly test presence before testing values. The service validates referenced kinds, matching hostel codes and role permissions.

**Privacy.** Attendance stores the successful verification method. Keep QR payloads, passwords, and raw GPS coordinates out of event rows. Restrict visitor contacts and correction reasons to explicitly authorized views and avoid logging those fields.

Prepared revision `0004_attendance_settings` adds three nullable session fields to preserve existing rows and all six tables. The service requires a finite center pair for new sessions, accepts a valid prior center as the hostel default, and records closure without replacing the scheduled end. These fields hold facility location and manual-close time. Student GPS is used transiently and is neither persisted nor sent to external services. A present/absent roster reflects current active hostel membership, since no enrollment snapshot is stored.

### FeeLedger — fee_ledger

One assessment row per student per academic year, with child rows for individual confirmed simulated payments. Amounts are positive integer paise.

| Field | Type | Null | Key, default or constraint |
| --- | --- | --- | --- |
| entry_kind | String(12) | NN | Check assessment or payment. |
| student_id | Integer | NN | FK users.id. Part of UQ(student_id, academic_year_start). |
| hostel_code | String(32) | NN | Validated hostel code. Assessment scope captured at posting. Payments inherit that scope. |
| assessment_id | Integer | Y | Self-FK fee_ledger.id. Required for payments only. |
| academic_year_start | Integer | Y | Required on assessments only. Part of UQ(student_id, academic_year_start). |
| assessed_room_type | String(12) | Y | Required on assessments only. Check attached or non_attached. |
| amount_paise | BigInteger | NN | Greater than zero. Assessment amount must match assessed room type. |
| simulation_ref | String(80) | Y | UQ. Required for payment rows only. Identifies a simulated confirmation for idempotency. |

**Checks and relationships.** An attached assessment is 8,000,000 paise and a non-attached assessment is 7,000,000 paise. Use the warden-confirmed type even if room_id is NULL. Lock the student row in PostgreSQL or start an immediate write transaction in SQLite before reading the confirmation and inserting the assessment. Room-type confirmation and allocation use the same serialization. Snapshot the type and amount. A later confirmation or allocation never recalculates an assessment. A payment carries no year or room type of its own. Each assessment may have many payments. The service verifies that a payment references an assessment with the same student and hostel, checks the outstanding amount, and appends the payment in a single transaction. The balance is the assessment amount minus confirmed payments. Index assessment_id. Retain payment rows as immutable history under the proposed design. Adjustment and reversal policy remains open.

**Privacy.** Store only simulated references and amounts. Keep actual banking details, payment credentials and real transaction data out of the ledger. Scope reads by student ownership and authorized hostel or department. Never treat a simulation reference as proof of a banking transaction.

The fee interfaces use student ownership and wardens' recorded assessment hostel. The warden roster uses current active students, and annual hostel totals include all assessments posted for that hostel and year. A payment intent stays outside the database until confirmation. Its QR contains training text only, with an amount and opaque reference. Identical confirmations return the original row while the signing key remains available. Room transfers leave the ledger intact.

### Notice — notices

One language per notice row. The baseline can publish a single row. A self-reference supports revisions if the human approves that workflow.

| Field | Type | Null | Key, default or constraint |
| --- | --- | --- | --- |
| hostel_code | String(32) | NN | Validated hostel code. |
| author_id | Integer | NN | FK users.id. |
| supersedes_id | Integer | Y | Self-FK notices.id. UQ if set, to keep revision history linear. |
| title | String(200) | NN | Notice title. |
| body | Text | NN | Notice content. |
| language | String(2) | NN | Check en, hi, mr or kn. Explicit selection. |
| ai_assisted | Boolean | NN | Explicit origin flag. |
| approved_by_id | Integer | Y | FK users.id. Paired with approved_at. |
| approved_at | DateTime(timezone=False) | Y | NULL while awaiting approval. |
| published_at | DateTime(timezone=False) | Y | NULL while unpublished. Requires approval and must be at or after approved_at. |
| withdrawn_at | DateTime(timezone=False) | Y | NULL until withdrawn. Requires publication and must be at or after published_at. |

**Checks and relationships.** Each notice belongs to one hostel and one author. A user may author or approve many notices. Publication always requires the human approval of a warden scoped to the notice hostel, including manual notices. The service checks author, approver and publisher permissions, prevents approval reuse after draft edits, and keeps published content immutable. Any future revision workflow must validate scope, prevent cycles, and publish a newly approved row. Withdrawn rows remain stored. Active publication means published_at is set and withdrawn_at is unset.

**Privacy.** Show active published notices only to authorized recipients. Keep draft text and approval details out of student views. Validate and safely render notice content. Send only fixed operational concepts to Groq.

For read-only oversight, the Principal sees active publications across campus. The HOD sees an active publication if the target hostel has an active student in the HOD's department. This uses current roster membership because the notice has hostel-level targeting. A scoped warden can approve a draft they authored. Approval and publication are recorded together under the notice lock after the server checks the digest of the reviewed content. Withdrawal retains the approved content and timestamps.

### AccountAudit — account_audits

| Field | Type | Null | Key, default or constraint |
| --- | --- | --- | --- |
| actor_id | Integer | Y | FK users.id, restrict delete. Null only for operator bootstrap. |
| target_id | Integer | NN | FK users.id, restrict delete. Indexed for audit review. |
| action | String(24) | NN | Check bootstrap, create, edit, reset or password_change. |
| details | JSON | NN | Field names and relevant role/scope/status transitions only. Never holds password, hash, email, name or identifier values. |

Each event has one target and zero or one actors. Successful account writes and their events commit together. The application exposes no update or deletion of audit rows. Audit data stays separate from hostel operational records.

## Final UAT expansion at revision 0006

| Change | Rules |
| --- | --- |
| `hostel_settings` | One row per hostel code. Stores active academic-year start (1900–9998), update actor FK and UTC time. Only the assigned warden can write. |
| `payment_orders` | Unique reference, owner, hostel, year, assessment FK, positive paise, method, UTC creation/expiry and state. A successful order links to one unique ledger payment. |
| `notices.department_code` | Nullable audience restriction. Existing notices remain hostel-wide. |
| User search index | Expression index on lowercase full name. The original identifier and email uniqueness rules remain. |

There are nine domain tables. SQLite writes serialize checkout and scheduling. PostgreSQL uses row locks for checkout and scoped advisory locks for scheduling and academic year updates. Checkout uses its reference as the immutable ledger simulation reference. Expiry derives from the stored deadline and is persisted on the next checkout write. Migration DDL and human-approved legacy scope mapping are separate operations.

## 3. Relationships and cardinalities

Validated hostel codes group rooms, users, complaints, activities, ledger entries and notices. Department codes group students and HODs. These scopes have no foreign keys. A user has zero or one room, and only students can have rooms. A room has zero or more current students, bounded by capacity. Accounts can own many complaints or ledger entries, participate in many activity rows, and author or review multiple notices as their role allows. Complaint reviewer and resolver, activity student, notice approver and notice predecessor links are optional as specified above. Attendance-to-session, correction-to-attendance and payment-to-assessment links are mandatory for their row kinds.

```mermaid
erDiagram
    ROOMS o|--o{ USERS : houses
    USERS o|--o{ USERS : confirms_room_type_for
    USERS ||--o{ COMPLAINTS : submits
    USERS o|--o{ COMPLAINTS : decides_reopening
    USERS o|--o{ COMPLAINTS : reviews_solution
    USERS o|--o{ COMPLAINTS : resolves
    USERS ||--o{ HOSTEL_ACTIVITIES : records
    USERS o|--o{ HOSTEL_ACTIVITIES : student_or_host
    HOSTEL_ACTIVITIES o|--o{ HOSTEL_ACTIVITIES : session_for
    HOSTEL_ACTIVITIES o|--o{ HOSTEL_ACTIVITIES : attendance_corrected_by
    HOSTEL_ACTIVITIES o|--o| HOSTEL_ACTIVITIES : visit_corrected_by
    USERS o|--o{ HOSTEL_ACTIVITIES : records_visit_correction
    COMPLAINTS o|--o{ HOSTEL_ACTIVITIES : reopening_history
    USERS ||--o{ FEE_LEDGER : owns
    FEE_LEDGER o|--o{ FEE_LEDGER : assessment_for
    USERS ||--o{ NOTICES : authors
    USERS o|--o{ NOTICES : approves
    NOTICES o|--o| NOTICES : supersedes
    USERS o|--o{ ACCOUNT_AUDITS : acts
    USERS ||--o{ ACCOUNT_AUDITS : is_subject
    USERS ||--o{ PAYMENT_ORDERS : owns
    FEE_LEDGER ||--o{ PAYMENT_ORDERS : assessment_for
    FEE_LEDGER o|--o| PAYMENT_ORDERS : settlement_for
    USERS ||--o{ HOSTEL_SETTINGS : updated
```

## 4. Database constraints and business rules

| Rule | Enforcement |
| --- | --- |
| Unique IDs and one role | Database UQ constraints on USN and staff ID, a single mandatory role, and role-dependent identifier checks. Normalize identifier input before reads and writes. |
| Room capacity | Serialize all allocation, transfer and capacity writes. In PostgreSQL use READ COMMITTED, lock the student row, then lock affected source and destination room rows in ascending ID order. Read capacity and occupancy in fresh statements after locking the rooms. Capacity reductions also lock the affected room before checking occupancy. In SQLite begin an immediate write transaction before reading the student or any room or occupancy data. Recheck occupancy in the same transaction and reject over-capacity writes. Room suggestions do not reserve space. |
| Attendance | Pairwise UQ on session and student, regardless of verification method. The service verifies session validity, hostel scope and successful verification before recording. QR with GPS requires verification of the dynamic code and location. Password attendance requires an authenticated warden assigned to that hostel to supervise and record it. Append corrections without releasing the uniqueness key. |
| Annual assessments | UQ on student and academic-year start on assessment rows. Payments have NULL academic year, so they do not consume another annual assessment key. An assessment is fixed when posted and a room change does not automatically recalculate it. |
| Payments | Reject zero, negative or over-balance amounts. In PostgreSQL use READ COMMITTED, lock the assessment row and then read the payment total in a fresh statement. In SQLite begin an immediate write transaction before reading the assessment, simulation reference or payment total. Recheck scope, balance and idempotency before committing. Persist one row per simulated reference. Return the existing outcome on an identical retry and reject a reference reused with conflicting details. |
| Data boundaries | Apply role predicates to every repository read and write, including aggregates and lookups by ID. Students can access their own authorized records. Wardens match their single validated hostel code, the Principal has read-only campus access, and HODs have read-only department access. Until detailed scopes are approved, restrict individual fields and historical access to explicitly authorized use. |
| Human approval and persistence | Pair approval actors and timestamps as defined in the field tables. Verify authenticated actors and approval of the actual content in the service. Publish within the same transaction as approval validation. Retain published notices through withdrawal; exclude them from live student views once withdrawn. |

Database checks cover row shape and value domains. They cannot by themselves prove a referenced account's role, establish reviewer authority, or enforce aggregate capacity and balance rules. All writes, including seed and maintenance paths, must preserve the same invariants. Restrict direct writes to the application and authorized maintenance. Hostel and role changes that affect allocation must follow the same locking and scope checks as allocation writes. Treat unique collisions as domain outcomes and retry transient contention by restarting the complete transaction with a fresh read.

## 5. SQLite and PostgreSQL compatibility

- Use integer PKs, ordinary FKs and UQ constraints, explicit CHECK expressions, and bounded strings with application validation of lengths and allowed values. SQLite does not enforce declared string lengths in the same way as PostgreSQL.
- Enable SQLite foreign key enforcement on every connection. Validate hostel and department codes against shared allowlists on every write path. Use portable strings with checks for controlled values and SQLAlchemy Boolean with SQLite boolean-domain enforcement. Write NULL branches explicitly because a CHECK expression that evaluates to unknown can pass.
- These composite and single-column UQ designs rely on ordinary uniqueness semantics that allow multiple NULL values on both engines. Required keys are populated on the applicable row kinds.
- Use UTC-normalized date-times consistently on both engines with service-side UTC defaults. Convert local attendance windows and academic-year boundaries explicitly in the service. Use integer paise and integer arithmetic for fee calculations.
- PostgreSQL can serialize affected rows with row locks. SQLite can serialize writers with an immediate write transaction instead. Keep both transaction paths short and keep HTTP or AI-provider calls outside locks. Use the same logical invariants on both engines.

## 6. Design choices and reasons

| Proposed choice | Reason |
| --- | --- |
| Use room_id for occupancy and derive counts. | Avoids drift between assignments and a stored occupancy counter. Transfer history remains subject to review. Unallocated students retain their validated hostel code. |
| Store a hostel reference on complaints, events, assessed fees and notices. | Preserves the operational scope of a record when account assignments change. Historical department scope still needs a policy. |
| Give attendance sessions and corrections explicit activity row kinds. | Makes attendance uniqueness and correction history possible with a shared hostel-event table. Kind checks and scoped service validation prevent mixed field sets. |
| Use parent-child fee rows and fixed room-type snapshots. | Preserves payment history and the assessed rate with a portable uniqueness key and a single assessment row to lock. |
| Use validated hostel and department codes. | Keeps authorization scopes within the approved six tables. Apply the same canonical allowlists during validation, seeding and maintenance. |
| Treat student approval as a submission gate. | The complaint row records the approved version. Persistent AI complaint drafts are outside the proposed design. |
| Preserve published notice content and withdrawal metadata. | Keeps publication history. Version links are reserved for an approved revision workflow. |

## 7. Remaining technical ambiguities

| Area | Details for verification |
| --- | --- |
| Identity and scope | Login identifier format and normalization, account lifecycle and password resets, designated allowlist maintainers, code rename/retirement, and historical and individual-field access after transfers. |
| Rooms | Preference input, transfer procedures and historical allocation retention. |
| Complaints | Assignment, optional lifecycle shortcuts, solution review metadata and audit retention. |
| Attendance | Session ownership, QR duration defaults and rotation, geofence center and radius defaults, eligible fallback and late check-ins, correction authority, and handling missing attendance or corrections beyond void/reinstate. |
| Visitors | Contact data access and retention and phone normalization details. |
| Fees | Academic-year boundaries, simulator confirmation details and policy for manual adjustments or reversals. |
| Dashboards | Role-specific metrics, date filters and access. Use database-driven statistics with page-load and manual refresh. Complex historical analytics are excluded. |
| Notices | Recipient rules within the hostel, self-approval versus a second warden, and handling published revisions. |
| Privacy and branding | Redaction and verification rules, local audit and retention, and authorization for specific KLE logos. Apply the charcoal-and-red theme. |

## 8. Model count and scope trade-offs

The original six operational models remain. The seventh model holds account administration events because they can span the institution and have different privacy and retention requirements from hostel activities.

Exactly six application-domain tables are approved. Notice is a justified deviation from the AISD three-to-five-model recommendation. Language, review, publication and withdrawal form a distinct lifecycle, and published content persists. Merging notices into hostel events would mix document content with operational records and make workflow constraints and access harder to follow.

Validated codes replace the three scope tables. The database cannot enforce code membership with foreign keys or cascade code changes. Use canonical allowlists consistently for application writes, seed data and maintenance. Renames, retired codes and historical data need explicit policies. One code limits a warden to one assigned hostel. Typed event and ledger rows keep the model count low, with additional conditional checks and service validation.

## 9. Planned boundary and database constraint tests

- Register a student with valid hostel and department codes and no room. Verify an omitted or explicit NULL room_id, and that no bed is consumed.
- Accept NULL room_id for wardens, HODs and the Principal. Reject a non-NULL room_id for each staff role even when it references an existing room.
- Allow an in-scope student allocation below capacity. Reject a nonexistent room ID through the FK, a mismatched hostel through the service, and an allocation when capacity is exhausted.
- On both engines, race two assignments against the last bed and two payments against one remaining balance. Verify that neither limit can be exceeded.
- Check event-kind constraints, duplicate attendance across methods, and repeated simulated payment references. These tests have not been executed.
- Verify duplicate reopening requests, warden scope, rejection without status change, approval with exactly one transition, and preservation of previous audit cycles.
- Verify an authorized correction preserves the original visit, requires a reason, rejects timestamps earlier than entry, and safely races ordinary checkout.
- Assess both room types for students with NULL room_id after confirmation. Reject mismatched allocations and verify later changes do not recalculate an assessment.
