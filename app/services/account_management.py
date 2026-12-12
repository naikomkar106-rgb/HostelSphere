"""Account onboarding, changes and password management."""

import re
import unicodedata

import bcrypt
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core.auth_security import LoginRateLimiter
from app.models import UserAccount
from app.repositories.account_management import AccountManagementRecords
from app.services.hostel_operations import OperationProblem

ASSIGNABLE = frozenset(("student", "warden", "principal", "hod"))
STUDENT_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,31}")
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,31}")
EMAIL_LOCAL = re.compile(r"[a-z0-9!#$%&'*+/=?^_`{|}~.-]{1,64}")
EMAIL_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def password_bytes(password):
    try:
        return password.encode("utf-8")
    except UnicodeError:
        return b""


def hash_password(password, confirmation):
    encoded = password_bytes(password)
    if password != confirmation or len(password) < 12 or not 12 <= len(encoded) <= 72 or "\x00" in password:
        raise OperationProblem(422, "INVALID_PASSWORD",
                               "Use matching passwords of at least 12 characters and at most 72 UTF-8 bytes.")
    return bcrypt.hashpw(encoded, bcrypt.gensalt(rounds=12)).decode("ascii")


def check_password(password, digest):
    try:
        encoded = password_bytes(password)
        return 0 < len(encoded) <= 72 and bcrypt.checkpw(encoded, digest.encode("ascii"))
    except (ValueError, UnicodeError):
        return False


def clean_email(value):
    value = value.strip().lower()
    local, sep, domain = value.partition("@")
    if (not sep or len(value) > 254 or not EMAIL_LOCAL.fullmatch(local) or local.startswith(".")
            or local.endswith(".") or ".." in local or "." not in domain
            or any(not EMAIL_LABEL.fullmatch(label) for label in domain.split("."))):
        raise OperationProblem(422, "INVALID_EMAIL", "Enter a valid email address.")
    return value


def clean_name(value):
    value = value.strip()
    if not 1 <= len(value) <= 120 or any(unicodedata.category(char).startswith("C") for char in value):
        raise OperationProblem(422, "INVALID_NAME", "Enter a full name of up to 120 characters.")
    return value


def account_view(row):
    return {key: getattr(row, key) for key in (
        "id", "role", "full_name", "email", "usn", "staff_id", "hostel_code", "department_code", "is_active",
    )}


class AccountManagement:
    def __init__(self, sessions, hostels, departments):
        self.sessions = sessions
        self.hostels = hostels
        self.departments = departments
        self.password_attempts = LoginRateLimiter()

    def _fields(self, *, role, identifier, full_name, email, hostel_code, department_code, validate_identifier=True):
        if validate_identifier:
            identifier = identifier.strip()
        pattern = STUDENT_ID_PATTERN if role == 'student' else ID_PATTERN
        if validate_identifier and not pattern.fullmatch(identifier):
            raise OperationProblem(422, "INVALID_IDENTIFIER", "Enter a valid student or staff identifier.")
        if ((role in {"student", "warden"} and hostel_code not in self.hostels)
                or (role not in {"student", "warden"} and hostel_code is not None)
                or (role in {"student", "hod"} and department_code not in self.departments)
                or (role not in {"student", "hod"} and department_code is not None)):
            raise OperationProblem(422, "INVALID_SCOPE", "Select a valid hostel and department for this role.")
        return dict(role=role, full_name=clean_name(full_name) if full_name is not None else None,
                    email=clean_email(email) if email is not None else None, hostel_code=hostel_code,
                    department_code=department_code, usn=identifier if role == "student" else None,
                    staff_id=None if role == "student" else identifier)

    @staticmethod
    def _actor(records, identity, roles):
        row = records.account(identity.id, lock=True)
        if (row is None or not row.is_active or row.role not in roles or row.role != identity.role
                or row.hostel_code != identity.hostel_code or row.department_code != identity.department_code
                or row.session_version != identity.session_version):
            raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")
        return row

    def _write(self, operation):
        try:
            with self.sessions.begin() as db:
                records = AccountManagementRecords(db)
                records.lock_changes()
                result = operation(records)
            return result
        except IntegrityError:
            raise OperationProblem(409, "ACCOUNT_CONFLICT", "That email or account identifier is already in use.") from None
        except DBAPIError:
            raise OperationProblem(503, "WRITE_UNAVAILABLE", "Account changes are temporarily unavailable.") from None

    def search(self, identity, search, filters, after, limit):
        if identity.role != "admin":
            raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")
        with self.sessions() as db:
            results = AccountManagementRecords(db).search(search.strip(), filters, after, limit + 1)
            return {"data": [account_view(row) for row in results[:limit]],
                    "page": {"next_after": results[limit - 1].id if len(results) > limit else None}}

    def create(self, identity, *, role, identifier, full_name, email, hostel_code, department_code,
               password, confirmation):
        if role not in ASSIGNABLE or (identity.role != "admin" and (
                identity.role != "warden" or role != "student"
                or hostel_code not in (None, identity.hostel_code))):
            raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")
        if identity.role == "warden":
            hostel_code = identity.hostel_code
        fields = self._fields(role=role, identifier=identifier, full_name=full_name, email=email,
                              hostel_code=hostel_code, department_code=department_code)
        digest = hash_password(password, confirmation)

        def operation(records):
            actor = self._actor(records, identity, {"admin", "warden"})
            if records.identifier_taken(identifier.strip()):
                raise OperationProblem(409, "ACCOUNT_CONFLICT", "That account identifier is already in use.")
            row = records.save(UserAccount(**fields, password_hash=digest))
            records.audit(actor.id, row.id, "create", {"role": role, "hostel_code": hostel_code,
                                                      "department_code": department_code})
            return account_view(row)

        return self._write(operation)

    def update(self, identity, target_id, changes):
        def operation(records):
            actor = self._actor(records, identity, {"admin"})
            target = self._target(records, target_id)
            role = changes.get("role", target.role)
            before = account_view(target)
            values = self._fields(
                role=role, identifier=changes.get("identifier", target.usn or target.staff_id),
                full_name=changes.get("full_name", target.full_name), email=changes.get("email", target.email),
                hostel_code=changes.get("hostel_code", target.hostel_code),
                department_code=changes.get("department_code", target.department_code),
                validate_identifier="identifier" in changes or role != target.role,
            )
            values["is_active"] = changes.get("is_active", target.is_active)
            if target.role == "admin" and target.is_active and (role != "admin" or not values["is_active"]):
                if records.active_admin_count() <= 1:
                    raise OperationProblem(409, "LAST_ACTIVE_ADMIN", "Keep at least one active administrator.")
            changed = {field for field, value in values.items() if value != before[field]}
            if changed & {"role", "hostel_code", "department_code"} and records.has_history(target):
                raise OperationProblem(409, "ACCOUNT_HAS_HISTORY", "Existing allocations or records prevent changing role or scope.")
            if changed & {"usn", "staff_id"} and records.identifier_taken(values["usn"] or values["staff_id"], target.id):
                raise OperationProblem(409, "ACCOUNT_CONFLICT", "That account identifier is already in use.")
            for key in changed:
                setattr(target, key, values[key])
            if changed - {"full_name"}:
                target.session_version += 1
            if changed:
                safe = changed & {"role", "hostel_code", "department_code", "is_active"}
                records.audit(actor.id, target_id, "edit", {"fields": sorted(changed),
                    "before": {key: before[key] for key in safe},
                    "after": {key: values[key] for key in safe}})
            return account_view(target)

        return self._write(operation)

    @staticmethod
    def _target(records, target_id):
        target = records.account(target_id, lock=True)
        if target is None:
            raise OperationProblem(404, "ACCOUNT_NOT_FOUND", "Account not found.")
        return target

    def change_password(self, identity, target_id, password, confirmation, *, current=None, administrator=None):
        if self.password_attempts.retry_after(str(identity.id)) is not None:
            raise OperationProblem(429, "PASSWORD_RATE_LIMITED", "Too many password attempts. Try again shortly.")
        digest = hash_password(password, confirmation)

        def operation(records):
            actor = self._actor(records, identity, {"admin"} if current is None else {identity.role})
            target = self._target(records, target_id)
            if current is None and (administrator is None or not check_password(administrator, actor.password_hash)):
                raise OperationProblem(403, "PASSWORD_VERIFICATION_FAILED", "Administrator password verification failed.")
            if current is not None and (actor.id != target.id or not check_password(current, target.password_hash)):
                raise OperationProblem(403, "PASSWORD_VERIFICATION_FAILED", "The current password is incorrect.")
            target.password_hash = digest
            target.session_version += 1
            records.audit(actor.id, target.id, "reset" if current is None else "password_change", {})

        self._write(operation)

    def bootstrap(self, *, identifier, full_name, email, password, confirmation):
        fields = self._fields(role="admin", identifier=identifier, full_name=full_name, email=email,
                              hostel_code=None, department_code=None)
        digest = hash_password(password, confirmation)

        def operation(records):
            if records.bootstrap_exists():
                raise OperationProblem(409, "BOOTSTRAP_COMPLETE", "Administrator bootstrap has already been completed.")
            if records.identifier_taken(identifier.strip()):
                raise OperationProblem(409, "ACCOUNT_CONFLICT", "That account identifier is already in use.")
            row = records.save(UserAccount(**fields, password_hash=digest))
            records.audit(None, row.id, "bootstrap", {"role": "admin"})
            return row.id

        return self._write(operation)
