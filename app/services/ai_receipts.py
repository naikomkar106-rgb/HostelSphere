"""Short-lived and purpose-bound receipts for later human-approved writes."""

from datetime import timedelta
from hmac import digest
from json import dumps

import jwt

from app.models.base import utc_now
from app.services.hostel_operations import OperationProblem


class DraftReceipts:
    def __init__(self, key, *, clock=utc_now):
        self.key = digest(key, b"hostelsphere/ai-receipts/v1", "sha256")
        self.clock = clock

    def fingerprint(self, value):
        return digest(self.key, dumps(value, ensure_ascii=False).encode("utf-8"), "sha256").hex()

    def issue(self, actor, purpose, **scope):
        expires = int((self.clock() + timedelta(minutes=20)).timestamp())
        claims = {"actor": actor.id, "hostel": actor.hostel_code, "purpose": purpose, "exp": expires} | scope
        return jwt.encode(claims, self.key, algorithm="HS256")

    def verify(self, token, actor, purpose, **scope):
        try:
            claims = jwt.decode(token, self.key, algorithms=["HS256"],
                                options={"require": ["actor", "hostel", "purpose", "exp"], "verify_exp": False})
            expected = {"actor": actor.id, "hostel": actor.hostel_code, "purpose": purpose} | scope
            if (any(claims.get(field) != value for field, value in expected.items())
                    or type(claims["exp"]) is not int or self.clock().timestamp() >= claims["exp"]):
                raise ValueError
            return claims
        except (jwt.InvalidTokenError, ValueError, TypeError):
            raise OperationProblem(422, "DRAFT_INVALID", "AI draft proof is invalid or expired. Regenerate or continue manually.") from None

    def complaint_snapshot(self, item):
        return self.fingerprint([getattr(item, field) for field in (
            "id", "hostel_code", "title", "description", "category", "priority", "status",
            "reopen_requested", "reopen_decision",
        )] + [item.reopen_requested_at.isoformat() if item.reopen_requested_at else None])
