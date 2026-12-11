"""Reusable permissions for later domain services and current landing pages."""

from dataclasses import dataclass

from app.services.authentication import Identity, Role


@dataclass(frozen=True)
class ResourceScope:
    student_id: int | None = None
    hostel_code: str | None = None
    department_code: str | None = None


def has_role(identity: Identity, *roles: Role) -> bool:
    return identity.role in roles


def permits_scope(identity: Identity, scope: ResourceScope, *, write: bool) -> bool:
    """Evaluate trusted resource scope after a route's specific role/action check."""
    if identity.role == "student":
        return scope.student_id == identity.id
    if identity.role == "warden":
        return identity.hostel_code is not None and scope.hostel_code == identity.hostel_code
    if identity.role == "principal":
        return not write
    if identity.role == "hod":
        return not write and identity.department_code is not None and scope.department_code == identity.department_code
    return False
