# HostelSphere role authorization

Only the assigned warden may update the active academic year. An Admin with a selected hostel cannot. HOD attendance covers only their department, and Principal receives date-based campus aggregates. Payment order access is owner-only. Receipt downloads are scoped to the owner or the authorized hostel manager. Administrator password reset requires re-authentication.

| Role | Accounts | Hostel operations | Dashboard |
| --- | --- | --- | --- |
| Student | Change own password | Own allowed records, QR check-in, complaints and simulated payments | Personal |
| Warden | Register students in the assigned hostel, change own password | Management in the assigned hostel, schedule/close attendance sessions, common QR and read-only attendance history, notice AI | Assigned hostel |
| Principal | Change own password | Existing read-only attendance and notice views | Campus-wide |
| HOD | Change own password | Existing read-only attendance and notice views for the authorized department | Department |
| Administrator | Search, register four original roles, edit eligible assignments, activate/deactivate, reset passwords and change own password | Warden management capabilities for an explicitly selected valid hostel, including notice AI. No role may correct or manually mark historical attendance | Campus-wide operations and account totals |

The server resolves the authenticated account on every request. Administrator actions within a hostel require a single allowlisted `X-Hostel-Code` header or `?hostel=CODE`. When both are supplied they must agree. The selected value cannot expand anybody else's role or scope. The Admin's account remains campus-scoped, and the actor ID in operation history is the original Admin account. Admin cannot use student-only operations by choosing a hostel. Role, scope, account status and password changes never bypass origin checks or session-bound CSRF.

Account role and scope changes are rejected where a room allocation, room-type confirmation or historical reference would make the change unsafe. There is no account deletion. Direct database changes bypass application controls and require a reviewed operator procedure.
