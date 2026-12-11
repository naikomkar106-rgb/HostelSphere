"""Unit cases for scoped authorization, session integrity and throttling."""

from concurrent.futures import ThreadPoolExecutor
from time import time

import jwt
import pytest

from app.core.auth_security import ALGORITHM, AUDIENCE, ISSUER, SESSION_SECONDS, LoginRateLimiter, SessionSecurity
from app.services.authentication import Identity
from app.services.authorization import ResourceScope, permits_scope

KEY = b"unit-test-key-not-used-outside-pytest"


def test_session_issues_exact_eight_hour_jwt_without_role_claims():
    security = SessionSecurity(KEY)
    token, claims = security.issue(1, "original-account-time")
    decoded = jwt.decode(token, KEY, algorithms=[ALGORITHM], audience=AUDIENCE, issuer=ISSUER)
    assert decoded["exp"] - decoded["iat"] == SESSION_SECONDS == 28800
    assert set(decoded) == {"sub", "jti", "av", "iat", "exp", "iss", "aud"}
    assert security.verify(token) == claims


@pytest.mark.parametrize("change", [
    {"sub": "0"}, {"sub": "9999999999999999999"}, {"jti": "bad"},
    {"exp": None}, {"exp": 0}, {"iss": "other"}, {"aud": "other"},
])
def test_validly_signed_tokens_still_require_expected_claims(change):
    now = int(time())
    payload = {"sub": "1", "jti": "a" * 32, "av": "b" * 64, "iat": now - 1,
               "exp": now - 1 + SESSION_SECONDS, "iss": ISSUER, "aud": AUDIENCE}
    token = jwt.encode(payload | change, KEY, algorithm=ALGORITHM)
    assert SessionSecurity(KEY).verify(token) is None


def test_csrf_proof_is_bound_to_session_even_for_same_account():
    security = SessionSecurity(KEY)
    _, first = security.issue(1, "original-account-time")
    _, second = security.issue(1, "original-account-time")
    first_token = security.csrf_token(first)
    assert security.verify_csrf(first, first_token)
    assert not security.verify_csrf(second, first_token)
    assert not security.verify_csrf(first, "é" * 64)


def test_token_binding_rejects_reused_account_id():
    security = SessionSecurity(KEY)
    _, claims = security.issue(1, "original-account-time")
    assert security.matches_account(claims, "original-account-time")
    assert not security.matches_account(claims, "replacement-account-time")


@pytest.mark.parametrize("identity,scope,write,allowed", [
    (Identity(1, "student", "H1", "D1"), ResourceScope(student_id=1), False, True),
    (Identity(1, "student", "H1", "D1"), ResourceScope(student_id=2), False, False),
    (Identity(2, "warden", "H1", None), ResourceScope(hostel_code="H1"), True, True),
    (Identity(2, "warden", "H1", None), ResourceScope(hostel_code="H2"), True, False),
    (Identity(2, "warden", None, None), ResourceScope(), False, False),
    (Identity(3, "principal", None, None), ResourceScope(hostel_code="H2"), False, True),
    (Identity(3, "principal", None, None), ResourceScope(), True, False),
    (Identity(4, "hod", None, "D1"), ResourceScope(department_code="D1"), False, True),
    (Identity(4, "hod", None, "D1"), ResourceScope(department_code="D2"), False, False),
    (Identity(4, "hod", None, "D1"), ResourceScope(department_code="D1"), True, False),
    (Identity(4, "hod", None, "D1"), ResourceScope(), False, False),
])
def test_resource_scope_and_read_only_roles(identity, scope, write, allowed):
    assert permits_scope(identity, scope, write=write) is allowed


def test_rate_limit_reservation_is_atomic_across_simultaneous_attempts():
    limiter = LoginRateLimiter(clock=lambda: 100)
    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(limiter.retry_after, ["same-client"] * 10))
    assert results.count(None) == 5
    assert results.count(60) == 5
    assert limiter.retry_after("different-client") is None


def test_throttle_keeps_cap_and_expires_at_boundary():
    now = 100
    limiter = LoginRateLimiter(limit=1, max_clients=1, clock=lambda: now)
    assert limiter.retry_after("first") is None
    assert limiter.retry_after("second") == 60
    now = 159.9
    assert limiter.retry_after("first") == 1
    now = 160
    assert limiter.retry_after("second") is None


def test_same_client_reopens_default_window_at_exact_expiry():
    now = 100.0
    limiter = LoginRateLimiter(clock=lambda: now)
    for _ in range(5):
        assert limiter.retry_after("same-client") is None
    now = 159.999
    assert limiter.retry_after("same-client") == 1
    now = 160.0
    assert limiter.retry_after("same-client") is None
