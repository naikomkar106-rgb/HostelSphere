"""Shared transaction and cursor policies for scoped hostel operations."""

from hmac import digest
from sqlite3 import SQLITE_BUSY, SQLITE_LOCKED
from time import sleep

import jwt
from sqlalchemy.exc import DBAPIError

from app.repositories.hostel_records import HostelRecords


class OperationProblem(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


class HostelOperations:
    records_type = HostelRecords

    def __init__(self, sessions, key, purpose):
        self.sessions = sessions
        self.key = digest(key, b"hostelsphere/" + purpose, "sha256")

    @staticmethod
    def hostel(actor, *roles):
        if actor.role not in roles or not actor.hostel_code:
            raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")
        return actor.hostel_code

    def write(self, actor, operation):
        for attempt in range(3):
            try:
                with self.sessions.begin() as db:
                    if db.get_bind().dialect.name == "sqlite":
                        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
                    records = self.records_type(db)
                    if not records.permitted_actor(actor):
                        raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")
                    result = operation(records)
                return result
            except DBAPIError as error:
                orig = error.orig
                retryable = ((getattr(orig, "sqlite_errorcode", 0) or 0) & 255) in (SQLITE_BUSY, SQLITE_LOCKED)
                retryable |= getattr(orig, "sqlstate", None) in {"40001", "40P01", "55P03"}
                if not retryable and not error.connection_invalidated:
                    raise
                if error.connection_invalidated or attempt == 2:
                    raise OperationProblem(503, "WRITE_UNAVAILABLE", "Changes are temporarily unavailable.") from None
                sleep(0.025 * (attempt + 1))

    def page_start(self, cursor, scope):
        if cursor is None:
            return None
        try:
            claims = jwt.decode(cursor, self.key, algorithms=["HS256"])
            key = claims["before"]
            if claims["scope"] != scope or type(key) is not int or key < 1:
                raise ValueError
            return key
        except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
            raise OperationProblem(422, "INVALID_CURSOR", "Invalid cursor for this listing.") from None

    def page_result(self, items, limit, scope):
        cursor = None
        if len(items) > limit:
            items = items[:limit]
            cursor = jwt.encode({"scope": scope, "before": items[-1]["id"]}, self.key, algorithm="HS256")
        return {"data": items, "page": {"next_cursor": cursor}}
