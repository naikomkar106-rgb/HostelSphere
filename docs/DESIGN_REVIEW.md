# HostelSphere AISD design review

**Status:** The human approved G01–G03, all three ADRs and the six-table database design. The original 38-endpoint baseline was amended to 39 by developer-approved logout. Phase 2 account-status and test corrections await execution approval.

| Area | Agent document verification |
| --- | --- |
| Data model and relationships | Six tables, integer PKs, nullable student-only room FK, validated scope codes and conditional activity fields remain consistent. ER links cover room-type confirmation, reopening decisions and audit events, and checkout corrections. |
| G01 | Complaints store one pending request and its latest decision. Owner and scoped warden actions use existing endpoints. Approval alone reopens the complaint. Audit rows preserve previous cycles. |
| G02 | The existing checkout endpoint stores missing-checkout corrections as linked activities with actor, reason and time. The original visit remains intact and effective checkout is derived. |
| G03 | Preferred and confirmed type are separate from room_id. Scoped wardens confirm type without allocating a room. Assessments snapshot the rate, and later allocations must match the confirmed type. |
| API and scope | 39 method-and-path pairs cover the ten modules. G01–G03 reuse existing routes. Authorized logout accounts for the difference from 38. Six models and 39 endpoints are documented deviations from the respective AISD recommendations. |
| Phase 2 account status | The earlier user schema omitted account status. The approved follow-up adds a default-true Boolean, with prepared upgrade tests and source checks. Activation, token reuse policy and runtime verification remain review items. |
| Architecture and engineering evidence | ADR-001 through ADR-003 are accepted. Prompt and inspection records distinguish approvals from agent document findings. The ASCR and earlier evidence remain available. |
| Security | Cookie JWT, CSRF, rate limiting, role and scope authorization, environment-based secrets, AI redaction and review, and privacy-safe logs are documented. |
| SQLite and Supabase PostgreSQL | The documentation defines FK enforcement, portable types and transaction strategies for allocation, assessments, payments, reopening and checkout. These are design claims awaiting runtime verification. |
| Render readiness | Render and Supabase are deployment targets. Production configuration, migrations, runtime health and smoke checks belong to Phase 7. |

## Implementation handoff

The three prior design blockers are resolved in the documents. Preserve the approved scope. Phase 2 migration and execution require explicit approval. Technical choices such as geofence centers, fallback verifiers, audit retention, academic-year boundaries, thresholds and production configuration remain phase-level work. The [engineering logs](../engineering_log/TEST_DESIGN_RECORDS.md) retain the human-reported foundation results. No Phase 2 runtime result is recorded. See the [implementation roadmap](IMPLEMENTATION_PLAN.md).
