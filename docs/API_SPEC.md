# HostelSphere API specification

**Status:** A01–A12, G01–G03 and the security requirements are human-approved. The developer-approved Phase 2 correction established the 39-pair baseline. The developer-authorized account management enhancement extends it to 44. Production rollout remains pending.

**Evidence:** [AGENTS.md](../AGENTS.md), [PROJECT_SPEC.md](../PROJECT_SPEC.md), [DATA_MODEL_SPEC.md](DATA_MODEL_SPEC.md), [ASCR.md](../engineering_log/ASCR.md), [PROMPT_RECORDS.md](../engineering_log/PROMPT_RECORDS.md) and [INSPECTION_RECORDS.md](../engineering_log/INSPECTION_RECORDS.md). Database constraints, role scopes and the nullable room relationship come from the approved decisions. Existing inspection evidence is documentary.

## Architecture and frontend

Routers declare schemas, authenticate requests, call services and map results to HTTP responses. They perform no direct database queries. Services authorize resources and fields, implement business rules and own transaction boundaries. Repositories use scoped queries and SQLAlchemy models for the seven approved tables. Models define persistence and constraints. View routes use the approved charcoal-and-red theme and only authorized official logos. View routes render Jinja2 templates with allowlisted view models. Server-rendered pages call the same services as the APIs, and browser JavaScript uses same-origin JSON for refreshes and actions. Use HttpOnly JWT cookies and session-bound CSRF proof on authenticated writes, including Jinja2 forms and JSON actions. HTML is escaped, and API responses containing personal data are private and must not be shared-cacheable.

## Common contract

- All catalogue paths are relative to `/api/v1`. Each method and path pair counts as one endpoint.
- Unless noted, input and output use JSON. IDs are positive integers, timestamps are RFC 3339 UTC strings, money is integer paise, and flags are booleans. In field signatures, `?` means optional and `|null` means explicitly nullable. Object schemas are defined below. Unknown fields, blank required strings, invalid ranges and unsupported enum values fail validation. Route-specific string limits follow the data model. Free-text request limits and pagination limits require review (A03, A12).
- List routes accept optional `limit:int` and `cursor:string`. Cursors are opaque and bound to the authenticated scope, filters and stable order. An empty list is success. Use an ID tie-breaker on ordered reads.
- Success is `{"data": ...}`. Lists add `"page":{"next_cursor":string|null}`. A 204 response has no body. A 201 response supplies a Location header when a resource detail URL exists.
- Error format is `{"error":{"code":"ROOM_FULL","message":"The room has no available beds.","fields":[],"request_id":"..."}}`. Field errors contain a field path and safe reason. Never include secrets, raw AI provider responses, stack traces, personal details or information about inaccessible records.
- Unless marked public, every route requires authentication. Common errors apply to each route: 401 missing, invalid or expired authentication, 403 route role or action denied, 404 unknown or out-of-scope resource, 415 unsupported media type for requests with bodies, 422 invalid fields, 429 throttled, 500 unexpected failure, and 503 temporary service or database unavailability. A 409 indicates a conflict with current state. The catalogue lists success and additional or especially relevant errors. Read routes with no declared body accept none.
- Authenticate SRN/USN, staff ID, administrator ID, or a registered email within the selected account type with bcrypt. If more than one legacy identity matches, reject with the generic login failure. Account-wide session versions invalidate previously issued tokens after status, credential, identifier, role or scope changes. Use one role from the account record, verify signed JWTs and expiration, then resolve current access scope server-side. Reject inactive accounts both at login and on protected requests using the stored users.is_active flag. Never accept actor IDs, roles or scope claims from request fields as authority. Issue the JWT in an HttpOnly cookie with eight-hour expiry and the Secure attribute in HTTPS production. Return no JWT in JSON. Validate session-bound CSRF proof on authenticated POST, PUT, PATCH and DELETE requests. Reject invalid or missing proof with 403 CSRF_INVALID. SameSite=Lax and origin checks are proposed as additional protections. Rate-limit login and AI generation. Use environment variables for secrets. No self-service password recovery initially. Do not put tokens or passwords in URLs or logs. Login failures are generic.
- Protected lookups scope before returning content or updating rows, including for nested resources and list filters. Student ownership uses the authenticated ID. Wardens are limited to their assigned hostel, including operational records scoped at creation. Principal and HOD receive read-only, allowlisted dashboard data at campus and department scope respectively. Individual-field and historical projections remain implementation details. Enforce the approved read-only campus or department authorization on the server.
- Apply row locking in PostgreSQL and immediate write transactions in SQLite as specified in the data model. Check authority, state and balances within the transaction. Retry transient contention only as a full transaction with fresh reads; return 503 if the retry budget is exhausted.

## Role-permission matrix

| Module | Student (S) | Warden (W) | Principal (P) | HOD (H) |
| --- | --- | --- | --- | --- |
| Authentication | Login, own identity and logout | Login, own identity and logout | Login, own identity and logout | Login, own identity and logout |
| Dashboards | Own | Assigned hostel | Campus-wide read-only | Own department read-only |
| Rooms | Own current room | List, create, edit, suggest and confirm within hostel | Dashboard summary | Dashboard summary |
| Complaints | File, list, view and request reopening of own | Read and manage hostel cases, review AI solution | Dashboard summary | Dashboard summary |
| Attendance | Active hostel sessions, QR/GPS check-in and own history | Hostel sessions, supervised check-in, roster and corrections | Campus-wide read-only history | Department-scoped read-only history |
| Visitors | — | Hostel entry, list and exit | Dashboard summary if approved | Dashboard summary if approved |
| Fees | Own ledger and simulated payment flow | Hostel ledger and assessment posting | Dashboard summary | Dashboard summary |
| Notices | Active published notices for own hostel | Hostel drafts, approval, publication and withdrawal | Active notices campus-wide | Active notices for hostels with active students in own department |
| AI Complaint Assistant | Draft own complaint | Suggest a solution for a hostel complaint | — | — |
| AI Notice Generator | — | Draft for assigned hostel | — | — |

Administrator access to warden-scoped operations in this catalogue requires an explicit valid `X-Hostel-Code` header or `?hostel=CODE`. When both are supplied they must agree. A missing, duplicated or invalid scope returns 422 `INVALID_HOSTEL_SCOPE`. All existing read-only scopes and student-only operations retain their rules. Admin gets institution-wide dashboard and account data. Wardens can register students for their assigned hostel only. See the full [role matrix](ROLE_AUTHORIZATION.md).

## Response models

Fields listed below are allowlists. Nested values follow the common conventions. Any extra dashboard fields require A03 review.

| Model | Fields |
| --- | --- |
| Identity | id:int, role:enum, hostel_code:string or null, department_code:string or null, csrf_token:string on auth/me |
| SessionMetadata | expires_in:int fixed to 28800, csrf_token:string |
| Dashboard | role:enum, as_of:timestamp, scope:object, academic_year_start:int, metrics:object, fees:aggregate integer paise. Students receive their profile, Room or null and published notice summaries. Wardens receive assigned hostel occupancy, attendance session summaries and notices. The Principal receives campus totals and hostel rows. The HOD receives department counts and session summaries. |
| Room | id:int, room_number:string, room_type:attached or non_attached, capacity:int, occupied:int, available_beds:int |
| Complaint | id:int, title:string, description:string, category:enum, priority:enum, status:enum, ai_assisted:bool, created_at:timestamp. Warden-only fields include student_id:int, suggested_solution:string or null, solution_reviewed_at:timestamp or null. Owner and scoped warden views include reopen_requested:bool, reopen_reason:string or null, reopen_requested_at:timestamp or null, reopen_decision:approved/rejected or null, reopen_decided_by:int or null and reopen_decided_at:timestamp or null. |
| Session | id:int, opened_at:timestamp, closes_at:timestamp, closed_at:timestamp or null, qr_expiry_seconds:int, geofence_radius_m:int. Warden views include geofence_latitude and geofence_longitude, nullable for legacy sessions. |
| QR | qr_token:string, expires_at:timestamp, qr_image:string (SVG data URL). In password mode, attendance_password:string and expires_at:timestamp. |
| Attendance | id:int, session_id:int, method:qr_gps or password, recorded_at:timestamp, effective_state:recorded or void. Warden history includes student_id, usn, full_name and corrections. Warden roster mode also includes roster entries with student_id, usn, full_name and present, plus present and absent summary totals. |
| Correction | id:int, attendance_id:int, effect:void or reinstate, created_at:timestamp |
| Visit | id:int, host_student_id:int, visitor_name:string, visitor_contact:masked string, purpose:string, entry_at:timestamp, exit_at:timestamp or null. Scoped host details are host_usn:string or null, host_full_name:string or null and host_room:string or null. exit_at is the effective checkout. Scoped warden views include corrected_by:int or null, correction_reason:string or null and corrected_at:timestamp or null. |
| Assessment | id:int, academic_year_start:int, room_type:enum, amount_paise:int, paid_paise:int, balance_paise:int. Warden view includes student_id:int. |
| Payment | id:int, assessment_id:int, amount_paise:int, simulation_ref:string, created_at:timestamp, simulated:true |
| Simulation | simulation_token:string, amount_paise:int, expires_at:timestamp, simulated:true, qr_payload:string, qr_image:string (SVG data URL) |
| Notice | id:int, title:string, body:string, language:en/hi/mr/kn, published_at:timestamp or null. Warden view adds created_at, approved_at and withdrawn_at, ai_assisted and reviewed_digest (null outside a draft). Principal and HOD views include hostel_code. |
| ComplaintDraft | title:string, description:string, category:enum, priority:enum, draft_token:string |
| SolutionDraft | summary:string, steps:string[], preventive_measures:string[], suggested_solution:string, draft_token:string |
| NoticeDraft | title:string, body:string, language:en/hi/mr/kn, draft_token:string |

## Consolidated endpoint catalogue

The scope column is mandatory on every request. Each behavior cell includes validation, business rules and endpoint-specific security or edge cases. Common statuses and validations above are inherited.


### Authentication

| Endpoint and purpose | Method and path | Roles | Scope | Request | Validation, rules and security | Response and endpoint errors |
| --- | --- | --- | --- | --- | --- | --- |
| 1. Sign in | POST /auth/token | Public | Account resolved from typed identifier | identifier_kind:usn/staff_id/admin, identifier:string(254), password:string | Verify bcrypt and role-compatible identifier, rate-limit, and return the same failure for unknown IDs, wrong passwords and inactive accounts. Reject cross-origin requests, set the JWT cookie on success and return session metadata with Cache-Control: no-store. | 200 SessionMetadata, 401 INVALID_CREDENTIALS |
| 2. Current identity | GET /auth/me | S W P H A | Own account | None | Resolve the current active account and role. Return session-bound CSRF proof for same-origin use. Return no login identifier, hash or room roster. Set Cache-Control: no-store. | 200 Identity, 401 ACCOUNT_UNAVAILABLE |
| 3. Sign out | POST /auth/logout | S W P H A | Own authenticated session | No JSON body. Same-origin proof and X-CSRF-Token header required. | Validate active identity and session-bound CSRF. Clear the HttpOnly authentication cookie. A copied token is not revoked by cookie removal. | 204 no body, 401 ACCOUNT_UNAVAILABLE or 403 CSRF_INVALID |

### Dashboards

| Endpoint and purpose | Method and path | Roles | Scope | Request | Validation, rules and security | Response and endpoint errors |
| --- | --- | --- | --- | --- | --- | --- |
| 4. Read dashboard | GET /dashboard | S W P H A | Self / hostel / campus / department / campus and accounts | academic_year_start?:int (1–9999) | Compute scoped aggregates on each read. Default to the current UTC calendar year as the academic-year start label. Return no attendance summary rows where no session exists. | 200 Dashboard, 401 ACCOUNT_UNAVAILABLE, 403 ROLE_FORBIDDEN, 422 INVALID_INPUT |

Staff attendance uses the latest open session per hostel when available, otherwise the latest started session. Present excludes voided records. Absent is calculated against the current active scoped roster. Room inventory includes configured fixed positions, and occupancy counts all allocations into those rooms. Fee totals use posted assessments and recorded payments for the selected year. HOD financial and complaint summaries use current active students in the authorized department and expose aggregates only.

### Rooms

| Endpoint and purpose | Method and path | Roles | Scope | Request | Validation, rules and security | Response and endpoint errors |
| --- | --- | --- | --- | --- | --- | --- |
| 5. Read own room | GET /me/room | S | Self | None | Resolve allocation internally and return room:null for an unallocated student. Never expose roommates. | 200 {room:Room or null} |
| 6. List rooms | GET /rooms | W | Own hostel | room_type?:enum, available_only?:bool, list | Return persisted records for fixed positions in floor and numeric room order. Filter by bathroom type and derived availability. List omits occupants. Unconfigured positions are rendered by the warden page. | 200 Room[] |
| 7. Create room | POST /rooms | W | Own hostel, derived | room_number:string(32), room_type:enum, capacity:int from 1 to 3 | Configure an unused fixed position with a chosen capacity and bathroom type. Uniqueness remains per hostel. | 201 Room, 409 ROOM_NUMBER_EXISTS, 422 INVALID_ROOM_IDENTIFIER for a noncanonical label |
| 8. Edit room | PATCH /rooms/{room_id} | W | Own hostel | room_number?:string(32), room_type?:enum, capacity?:int from 1 to 3 | Require at least one field. If supplied, room_number must equal the existing label. Serialize edits with allocations, reject a reduction below occupancy and block bathroom-type changes while occupied. | 200 Room, 409 ROOM_IDENTIFIER_FIXED, CAPACITY_BELOW_OCCUPANCY or ROOM_TYPE_MISMATCH |
| 9. Suggest rooms | GET /students/{student_id}/room-suggestions | W | Target student and rooms in own hostel | preferred_room_type?:enum, list | Use requested preference as a ranking preview, or the stored preference if omitted. Filter by confirmed type when present. Rank preference match, available beds descending, then floor and numeric room order. Only configured rooms with free beds are eligible. Suggestions reserve no bed. | 200 Room[] |
| 10. Confirm room type or allocation | PUT /students/{student_id}/room | W | Student and any destination in own hostel | room_id?:int, preferred_room_type?:enum, confirmed_room_type?:enum | Require at least one field. The warden can record a student's preference alone without changing confirmation or allocation. A warden can confirm type alone and leave room_id unchanged, including NULL. Allocation or transfer requires a type confirmed in this request or already stored and a matching eligible room. Serialize under the student and affected room locks. Reject inconsistent occupied-room changes. A retry that leaves the same allocation consumes no extra bed. | 200 {room:Room or null,preferred_room_type:enum or null,confirmed_room_type:enum or null}, 409 ROOM_FULL, ROOM_TYPE_MISMATCH or ROOM_TYPE_UNCONFIRMED |

**Fixed layout and page integration.** The warden-only HTML page at GET /warden/rooms is outside the 39-JSON-route catalogue. It renders all 72 positions, including positions without a row, and joins them to the scoped room listing for live capacities and counts. A first save uses POST, an edit uses PATCH, and the suggestion and confirmation routes supply allocation controls. An unconfigured position has no database ID and cannot be allocated. A nonexistent/unavailable-for-configuration room resource returns ROOM_NOT_FOUND. A configured but full room returns ROOM_FULL. Bathroom type and sharing capacity are independent.

**Warden student selection.** The same HTML route accepts `X-Student-Search`, a percent-encoded search of up to 120 decoded characters. Match an exact USN or a full or partial name using Unicode case folding. Return at most 25 active matches from the assigned hostel, with a prompt to refine when more exist. Show each student's name, USN and room status. Reject blank searches and display a generic empty state for no matches. The legacy `X-Student-USN` exact lookup retains its original contract for existing clients, including visitor registration. The JSON suggestion and confirmation routes use the selected internal ID, independently recheck scope and require CSRF on writes.

**Room-number ordering.** Canonical labels are G1–G18, F1–F18, S1–S18 and T1–T18. Surrounding whitespace is trimmed. Use Ground, First, Second and Third order and ascending numeric position on each floor. The same key is the deterministic tie-break after preference and available beds in suggestions. Restart at page one if an older cursor is rejected. Lists reflect live occupancy; changes between requests can alter subsequent pages.

### Complaints

| Endpoint and purpose | Method and path | Roles | Scope | Request | Validation, rules and security | Response and endpoint errors |
| --- | --- | --- | --- | --- | --- | --- |
| 11. List complaints | GET /complaints | S W | Own / own hostel | status?:enum, category?:enum, priority?:enum, list | Apply scope before filters. Return only role-approved fields. | 200 Complaint[] |
| 12. Read complaint | GET /complaints/{complaint_id} | S W | Own / recorded hostel | None | Omit internal suggestions and review details from student responses. | 200 Complaint, 404 COMPLAINT_NOT_FOUND |
| 13. File complaint | POST /complaints | S | Self and assigned hostel, including unallocated students | title:string(200), description:string, category:enum, priority:enum, draft_token?:string, approve_ai?:bool | Use seven approved categories and Low/Medium/High. Set status to submitted and actor server-side. Assisted submission requires affirmative approval of the final submitted fields and a valid origin token bound to the student. Manual entry is supported. | 201 Complaint, 422 APPROVAL_REQUIRED or DRAFT_INVALID |
| 14. Change status or decide reopening | PATCH /complaints/{complaint_id}/status | W | Recorded hostel | expected_status:enum, status?:enum, reopen_decision?:approved/rejected | Require exactly one of status and reopen_decision. The direct status operation cannot set reopened. A reopening decision requires resolved status and a pending owner request. Approval moves to reopened, rejection leaves resolved. Set decision actor and time, clear the pending flag and append an audit event in one transaction. Ordinary transitions preserve the approved lifecycle. | 200 Complaint, 409 STATUS_CONFLICT, TRANSITION_NOT_ALLOWED or REOPEN_REQUEST_NOT_PENDING |
| 15. Request reopening | POST /complaints/{complaint_id}/reopen-requests | S | Own resolved complaint | reason:string | Require a nonblank reason, resolved status and no pending request. Set request metadata, reset the latest decision fields and append a request event in the same transaction. Preserve earlier audit events. Scope before lookup. | 201 {complaint_id:int,state:pending}, 409 REOPEN_REQUEST_EXISTS or COMPLAINT_NOT_RESOLVED |
| 16. Review AI solution | PUT /complaints/{complaint_id}/solution-review | W | Recorded hostel | draft_token:string, suggested_solution:string, approve:bool | Under the complaint lock, verify actor, snapshot and exact suggestion. Explicit approval records the reviewer and time and leaves complaint status unchanged. | 200 Complaint, 409 DRAFT_STALE, 422 DRAFT_INVALID or APPROVAL_REQUIRED |

### Attendance

| Endpoint and purpose | Method and path | Roles | Scope | Request | Validation, rules and security | Response and endpoint errors |
| --- | --- | --- | --- | --- | --- | --- |
| 17. List sessions | GET /attendance/sessions | W S | Own hostel | state?:open/closed, list | Students see active sessions only. Derive state from server time and manual closure. Only wardens see configured centers. No session credentials in lists. | 200 Session[] |
| 18. Open or close session | POST /attendance/sessions | W | Own hostel | action?:start/close, session_id?:int for close, duration_minutes?:1–1440, geofence_radius_m?:1–10000, latitude?:number, longitude?:number | Default to start, 15 minutes and radius 100 metres. Start with a pair of coordinates or the latest saved hostel center. Close requires only action and session ID. Persist manual closure and reject check-in from that boundary. | 201 Session on start, 200 Session on close, 409 GEOFENCE_NOT_CONFIGURED or SESSION_CLOSED |
| 19. Issue session credential | POST /attendance/sessions/{session_id}/qr-token | W | Own open session | credential?:qr/password query | QR response includes an SVG image and signed token valid for at most 60 seconds and no later than session close. Password option discloses the derived session password only to the warden. No-store response. | 200 QR or supervised password, 409 SESSION_CLOSED, 503 QR_RENDER_UNAVAILABLE |
| 20. Record QR/GPS check-in | POST /attendance/sessions/{session_id}/check-ins/qr | S | Self, own hostel and scoped session | qr_token:string, latitude:number, longitude:number | Latitude within −90 to 90 and longitude within −180 to 180. Verify token integrity, session and expiry, then radius. Reject duplicates across both attendance methods. Coordinates are transient and excluded from logs and storage. | 201 Attendance, 403 OUTSIDE_GEOFENCE, 409 SESSION_CLOSED or ATTENDANCE_DUPLICATE, 410 QR_EXPIRED, 422 QR_INVALID |
| 21. Record supervised check-in | POST /attendance/sessions/{session_id}/check-ins/password | W | Own session and target student in own hostel | student_id:int, attendance_password:string | Verify the server-derived session password. Require authenticated supervision, apply a per-process attempt limit and exclude passwords from logs. Same uniqueness constraint as QR/GPS. | 201 Attendance, 403 ATTENDANCE_PASSWORD_INVALID, 409 ATTENDANCE_DUPLICATE or SESSION_CLOSED, 429 ATTENDANCE_RATE_LIMITED |
| 22. Read attendance | GET /attendance/records | S W P H A | Own / own hostel / campus / own department | session_id?:int, roster?:bool, list | Warden roster mode requires a session and returns current active hostel roster and effective present/absent totals. Warden history includes correction evidence. P and H are read-only. HOD history is attributed to current students in the recorded hostel and assigned department. Keep raw GPS and secrets out of responses. | 200 Attendance[] with optional roster and summary |
| 23. Correct attendance | POST /attendance/records/{attendance_id}/corrections | W | Original record in own hostel | effect:void/reinstate, reason:string | Serialize per attendance record, append the event, reject redundant state change, and preserve original unique check-in key. Only an assigned warden may record corrections. Missing check-in handling remains open. | 201 Correction, 409 CORRECTION_STATE_CONFLICT |

The attendance HTML page is outside the JSON count. At exact QR expiry, validation rejects the token. At exact session expiry, all check-in methods reject; manual closure also invalidates existing credentials. Only an assigned warden enters the supervised password for a selected student. The student page requests location once on submission. The server compares the reported point to the configured center with Haversine distance and accepts the radius boundary. Browser GPS can be spoofed and is not persisted or continuously tracked.

Server-side SVG rendering requires `qrcode>=8.2,<9`. Device camera decoding uses native `BarcodeDetector` where available. Other browsers can use manual QR text entry with location permission, or a warden can record a supervised check-in.

### Visitors

| Endpoint and purpose | Method and path | Roles | Scope | Request | Validation, rules and security | Response and endpoint errors |
| --- | --- | --- | --- | --- | --- | --- |
| 24. List visits | GET /visits | W | Own hostel | state?:open/closed, X-Visit-Search?:percent-encoded visitor name or host USN text up to 120 decoded characters, list | Validate filter, mask contact and restrict host details to current hostel scope. | 200 Visit[] |
| 25. Record entry | POST /visits | W | Host student in own hostel | host_student_id:int, visitor_name:string(120), visitor_contact:string(80), purpose:string(240) | Validate the Indian mobile number and normalize to +91 format as a proposed representation and timestamp from server. Check host account role and hostel. A host room is optional. | 201 Visit, 422 CONTACT_INVALID |
| 26. Record exit or correct missing checkout | PUT /visits/{visit_id}/checkout | W | Visit in own hostel | exit_at?:timestamp, correction_reason?:string | No fields means ordinary server-timed checkout. Provide both fields for a missing checkout correction. Check entry_at ≤ exit_at ≤ server UTC and nonblank reason. Append a linked correction with authenticated warden and correction time, preserving the original visit. Serialize both paths on the source visit. The approved duplicate-checkout rule rejects repeats of either path and preserves the first recorded result. | 200 Visit, 409 VISIT_STATE_CONFLICT, 422 invalid correction |

### Fees

| Endpoint and purpose | Method and path | Roles | Scope | Request | Validation, rules and security | Response and endpoint errors |
| --- | --- | --- | --- | --- | --- | --- |
| 27. List assessments | GET /fee-assessments | S W | Self / recorded hostel; W roster uses current eligible hostel members | academic_year_start?:int, student_id?:int for W, roster?:bool for W, status?:unassessed/unpaid/partial/paid in roster mode, X-Fee-Student-Search?:URI-encoded header, list | Accept years 1–9999. Roster mode requires a year and excludes student_id. Match USN or name as a case-insensitive substring. Return confirmed bathroom type and optional assessment per student. Summary totals cover all recorded hostel assessments for the selected year. | 200 Assessment[] or roster data with hostel summary, 403 ROLE_FORBIDDEN, 422 INVALID_INPUT |
| 28. Post annual assessment | POST /fee-assessments | W | Target student in own hostel | student_id:int, academic_year_start:int | Under the student lock, use the stored warden-confirmed room type even when room_id is NULL. Snapshot the approved rate of 8,000,000 or 7,000,000 paise. Reject unconfirmed type or duplicate assessment. Any later room allocation or type change leaves the posted amount unchanged. | 201 Assessment, 409 ASSESSMENT_EXISTS or ROOM_TYPE_UNCONFIRMED |
| 29. List payment history | GET /fee-assessments/{assessment_id}/payments | S W | Own assessment / assessment hostel | list | Validate parent scope and list confirmed child rows only. Never return real payment data. | 200 Payment[] |
| 30. Create simulated payment intent | POST /fee-assessments/{assessment_id}/payment-intents | S | Own assessment | amount_paise:positive int | Check amount and current balance. Return a five-minute signed simulation intent bound to student, assessment, amount and random reference. The training QR contains plain text, without a UPI URI or account details. Issuing an intent does not reserve money. | 201 Simulation, 409 OVERPAYMENT, 503 QR_RENDER_UNAVAILABLE |
| 31. Confirm simulated payment | POST /fee-assessments/{assessment_id}/payments | S | Own assessment | simulation_token:string, confirm:bool true | Require explicit confirmation and verify signed scope and simulator context. Persist only confirmed payment. Lock assessment and recheck balance. Identical authenticated retry returns original payment, including after token expiry if already committed. Expired unused intent is rejected. | 201 Payment or 200 retry, 409 OVERPAYMENT or SIMULATION_REF_CONFLICT, 410 SIMULATION_EXPIRED, 422 SIMULATION_INVALID |

### Notices

| Endpoint and purpose | Method and path | Roles | Scope | Request | Validation, rules and security | Response and endpoint errors |
| --- | --- | --- | --- | --- | --- | --- |
| 32. List notices | GET /notices | S W P H A | Own hostel / assigned hostel / campus / hostels with active students in own department | state?:draft/published/withdrawn for W, list | Non-wardens see active publications only. Notice title and content are plain text. | 200 Notice[], 403 ROLE_FORBIDDEN |
| 33. Read notice | GET /notices/{notice_id} | S W P H | Same as list | None | Scope before lookup. Hide withdrawn and unpublished notices from non-wardens. | 200 Notice, 404 NOTICE_NOT_FOUND |
| 34. Save notice draft | POST /notices | W | Own hostel | title:string(200), body:string(12000), language:en/hi/mr/kn, draft_token?:string | Save an unapproved draft. An AI receipt binds the warden, hostel, draft purpose and language and sets the AI origin flag. | 201 Notice, 422 DRAFT_INVALID |
| 35. Edit notice draft | PATCH /notices/{notice_id} | W | Own hostel | title?:string(200), body?:string(12000), language?:enum, draft_token?:string | Require at least one non-null content field. Atomically clear approval on change and retain the origin flag. Published content is immutable. | 200 Notice, 409 NOTICE_NOT_DRAFT, 422 DRAFT_INVALID or INVALID_INPUT |
| 36. Approve and publish notice | POST /notices/{notice_id}/publication | W | Own hostel and scoped warden | approve:bool true, reviewed_digest:string | Provide digest for the exact reviewed revision in warden draft reads. Under lock, compare reviewed digest and record approval and publication atomically. Reject stale content, unauthorized approvers and withdrawn notices. | 201 Notice, 403 APPROVER_NOT_AUTHORIZED, 409 NOTICE_CHANGED or NOTICE_NOT_DRAFT, 422 APPROVAL_REQUIRED |
| 37. Withdraw notice | DELETE /notices/{notice_id}/publication | W | Own hostel | None | Mark published row withdrawn using server time. Remove from student views, preserve row and history. Repeated withdrawal is a no-op. Never-published notice has no publication. | 204, 404 PUBLICATION_NOT_FOUND |

### AI assistants

| Endpoint and purpose | Method and path | Roles | Scope | Request | Validation, rules and security | Response and endpoint errors |
| --- | --- | --- | --- | --- | --- | --- |
| 38. Generate complaint draft or solution | POST /ai/complaint-assistance | S for draft, W for solution | Own proposed content / own hostel complaint | mode:draft/solution, description?:string(4000) only for draft, complaint_id?:int only for solution | Require exactly the fields for the mode. Extract fixed issue concepts and verify the structured output. Bind the solution receipt to the warden, complaint snapshot and exact suggestion. Generation returns transient data. | 200 ComplaintDraft or SolutionDraft, 422 REDACTION_REQUIRED, 429 AI_RATE_LIMITED, 502 AI_OUTPUT_INVALID, 503 provider unavailable |
| 39. Generate notice draft | POST /ai/notice-assistance | W | Own hostel | topic?:string(200), instructions?:string(4000), language:en/hi/mr/kn, tone?:professional/formal/friendly/concise | Require a topic or instructions. Send only recognized concepts, the language code and selected tone. Require a title, body and matching language tag and script. The response is transient. | 200 NoticeDraft, 422 REDACTION_REQUIRED, 429 AI_RATE_LIMITED, 502 AI_OUTPUT_INVALID, 503 provider unavailable |

### Account management

Account projections include ID, role, full name, email, USN or staff ID, hostel, department and activation status. Staff requests and operator confirmation happen outside the app. There is no public recovery or registration.

| Endpoint and purpose | Method and path | Roles | Scope and validation | Response or endpoint errors |
| --- | --- | --- | --- | --- |
| 40. Find accounts | GET /accounts | A | Campus. Filter by `role`, `hostel_code`, `department_code`, `is_active`. Send an optionally percent-encoded name, email or ID in `X-Account-Search`. Use integer `after` and `limit` for pagination, with `page.next_after` in the response. | 200 paginated account projections |
| 41. Register | POST /accounts | A W | Require `role`, `identifier`, `full_name`, `email`, `password`, `confirmation`, plus role-appropriate allowlisted `hostel_code` and `department_code`. Admin registers the four original roles. Warden can register students only. Warden hostel defaults to the assigned hostel and any different value is rejected. Passwords must match, have at least 12 characters and be at most 72 UTF-8 bytes. | 201 account, 403 forbidden scope, 409 duplicate email/identifier, 422 invalid fields |
| 42. Edit account | PATCH /accounts/{account_id} | A | At least one permitted field from `role`, `identifier`, `full_name`, `email`, `hostel_code`, `department_code`, `is_active`. Use explicit null to clear nullable fields. Role/scope changes must preserve history. The last active administrator cannot be demoted or deactivated. | 200 account, 404 unknown account, 409 conflicts/history/last active Admin, 422 invalid fields |
| 43. Reset password | PUT /accounts/{account_id}/password | A | Validate `password` and `confirmation`; replace hash, advance session version and audit atomically. | 204, 404 unknown account or 422 invalid password |
| 44. Change own password | PUT /auth/password | S W P H A | Validate `current_password`, `password`, `confirmation`; verify the current secret. Change password and revoke all previous sessions, clearing the current cookie. | 204, 403 incorrect current password or 422 invalid password |

## Shared Groq service and human approval

Both AI routes use one server-side Groq service with strict JSON Schema and local validation. Scope complaint records before reading them. Project free text onto fixed operational concepts and keep the original text in the application. Requests with attempted prompt overrides or unrecognized topics return `REDACTION_REQUIRED` where required to safely generate a draft. The model receives no tools, database access or action permissions. Reject malformed, truncated or unexpected output. Return sanitized provider authentication, access, quota, model and request errors. Both features share a budget of four generation requests per account per minute and 30 per worker. The async adapter permits at most two attempts with an eight-second wall-clock budget per attempt and a capped response size. Quota responses are not retried.

AI responses are transient suggestions. Signed receipts last 20 minutes and contain no raw text. Complaint and notice receipts prove origin and permit edits, so they can be reused by the same scoped actor until expiry. Every assisted complaint submission still needs explicit approval of the final fields. The solution receipt binds a keyed digest of the complaint snapshot and generated solution. The warden reviews the exact solution before storing it. Notices require a separate approval and publication of the latest persisted revision. Exact dates, times, fees and other details excluded by projection can be entered locally by the reviewer. Manual workflows remain available without a configured AI provider.

## Final UAT API additions

- `POST /fee-assessments/{assessment_id}/orders` creates a student-owned sandbox order with positive paise and method `demo_upi` or `qr`.
- `GET /payment-orders/{reference}` gives private order status. `POST /payment-orders/{reference}/actions` supports `authorize`, `cancel`, `expire` and explicit `simulate_decline`. Successful completion is idempotent.
- `GET /payment-receipts/{payment_id}` returns a demonstration PDF to the owner or hostel-scoped management.
- `GET /academic-year` returns active years in scope. `PUT /academic-year` accepts `academic_year_start` only for the native assigned warden. Selecting a hostel does not authorize an Admin to write it.
- `GET /attendance/daily?day=YYYY-MM-DD` uses the institutional date. Scoped recent dates are returned for the date picker. A student receives only their own result, a warden the assigned hostel, an explicitly scoped Administrator the selected hostel, an HOD their department, and a Principal aggregates without names.
- Attendance creation adds paired aware opening and closing times. Notice editing adds a department audience. Admin password reset requires `administrator_password`. Checkout HTML routes are outside the versioned API count.

The post-UAT total is **51 versioned method-and-path pairs**. The previous catalogue below is historical.

## Historical route count and AISD rationale

**44 method-and-path pairs.** The original 39 (authentication 3, dashboards 1, rooms 5, complaints 6, attendance 7, visitors 3, fees 5, notices 6 and AI 2) plus five account routes. Jinja2 view routes and static assets are outside this JSON API count.

Render uses plain-text `/healthz` as an operational database-connectivity and production schema revision check outside the JSON catalogue. It returns `200 ok` or `503 unavailable` with no connection details.

The human supplied the AISD Project Studio Guide Section 1.2 recommendation of **8–12 API routes**. The catalogue exceeds the upper recommendation by **32**. The original 38-route baseline omitted logout. The authorized Phase 2 logout adds one method-and-path pair. This later enhancement adds account registration, search, edit, reset and the authenticated password change while preserving the original module routes. One scoped dashboard, shared role-aware resource routes, a single visitor checkout/correction route and a common Groq service minimize duplication. G01–G03 reuse existing resources for warden decisions, visitor correction and type confirmation. Separate routes preserve meaningful authorization and state changes for supervised attendance, simulated payment confirmation, publication, and student reopening requests distinct from warden status decisions.

## Remaining implementation details

| Area | Details for final design review |
| --- | --- |
| Authentication and request controls | CSRF derivation and rotation, local cookie behavior, per-token revocation and treatment of previously issued tokens after account reactivation, validation and pagination limits, and rate-limit thresholds. |
| Access, dashboards and rooms | Field-level and historical read access, governance of code allowlists, dashboard counters and filters, preference input, and transfer history. |
| Complaint reopening | Audit retention and field access for historical reopening events. |
| Attendance | Browser camera coverage, GPS accuracy tolerances beyond distance, whether to limit overlapping sessions, and missing check-in correction policy. |
| Visitors | Contact and checkout audit retention. |
| Fees | Institutional cutover date for academic years, reversals or adjustments, and signing-key rotation during a pending simulation. |
| Notices, AI and branding | Second-warden approval if required by policy, published revision workflow, AI draft receipt expiry and replay, redaction and retention, and sources of authorized logos. |

No API implementation, runtime verification or deployment evidence is recorded.
