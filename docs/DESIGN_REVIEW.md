# HostelSphere AISD design review

**Status:** The human approved G01–G03, all three ADRs and the six-table database design. The original 38-endpoint baseline was amended to 39 by developer-approved logout. The account-management extension is covered by [ADR-005](adr/ADR-005-administrator-account-management.md).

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

## Final UAT review

The additive release preserves account and ledger rows. The deployed readiness gate requires a compatibility-only release before schema expansion. The payment engine locks order and assessment writes. Date-based attendance keeps existing sessions and correction history. Shared UI assets support mobile navigation and checkout. The local suite and Chromium verify the new workflows. Live PostgreSQL and physical-device acceptance remain separate release checks.

## Administrator and onboarding review

The operator bootstrap, Admin account operations and warden registration use existing login protection and audited account transactions. The service protects historic room and hostel references and checks the version of the writer's session inside the transaction. The Admin dashboard uses live query-backed account and operations totals. Explicit hostel selection keeps operational resource IDs scoped, and separate protections remain on student-only endpoints. There are seven tables and 44 versioned operations. SQLite migration preservation and offline PostgreSQL compilation are tested. Live PostgreSQL, the hosted health check, rollout ordering and operator provisioning retain a human release gate. See [account rollout](DEPLOYMENT.md#account-management-rollout) and the [verification report](../testing_evidence/REPORT.md).

## Historical implementation handoff

The three prior design blockers are resolved in the documents. Preserve the approved scope. Phase 2 migration and execution require explicit approval. Technical choices such as geofence centers, fallback verifiers, audit retention, academic-year boundaries, thresholds and production configuration remain phase-level work. The [engineering logs](../engineering_log/TEST_DESIGN_RECORDS.md) retain the human-reported foundation results. No Phase 2 runtime result is recorded. See the [implementation roadmap](IMPLEMENTATION_PLAN.md).


## Professional portal follow-up

Reviewed the shared portal shell, narrowed role permissions, preserved data relationships and scope checks, and the migration-free operating model. Attendance and complaint legacy mutations are retired at the HTTP boundary and removed from service writes. The privacy trade-off is a public, locally screened notice instruction in place of topic-only egress. Review this behavior before hosted publication. See [the portal redesign](PORTAL_REDESIGN.md).
