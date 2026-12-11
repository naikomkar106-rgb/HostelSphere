"""HTTP contracts using an isolated migrated SQLite fixture."""

import asyncio
from datetime import datetime

import bcrypt
import httpx
import jwt
import pytest
from fastapi import Depends

from app.core.auth_security import ALGORITHM, AUDIENCE, ISSUER, SESSION_COOKIE, SESSION_SECONDS, LoginRateLimiter
from app.core.config import get_settings
from app.main import create_app
from app.models import UserAccount
from app.routers.auth_dependencies import require_roles

BASE = "http://testserver"
ORIGIN = {"Origin": BASE}
PASSWORD = "synthetic-test-only"
TEST_KEY = "isolated-auth-test-key-not-used-in-production"
TOKEN = "/api/v1/auth/token"
ME = "/api/v1/auth/me"
LOGOUT = "/api/v1/auth/logout"


def student_login(password=PASSWORD, identifier="AUTH-STUDENT"):
    return {"identifier_kind": "usn", "identifier": identifier, "password": password}


def existing_token(app, account_id):
    identity = app.state.authentication.current_identity(account_id)
    return app.state.session_security.issue(account_id, identity.created_at)


@pytest.fixture
def auth_runner(sqlite_foundation, demo_hash, monkeypatch):
    _, _, factory = sqlite_foundation
    monkeypatch.setenv("JWT_SECRET", TEST_KEY)
    monkeypatch.setenv("AUTH_PUBLIC_ORIGIN", BASE)
    get_settings.cache_clear()
    with factory.begin() as db:
        student = UserAccount(role="student", usn="AUTH-STUDENT", password_hash=demo_hash,
                              hostel_code="DEMO-HOSTEL", department_code="DEMO-DEPT")
        warden = UserAccount(role="warden", staff_id="AUTH-WARDEN", password_hash=demo_hash,
                             hostel_code="DEMO-HOSTEL")
        principal = UserAccount(role="principal", staff_id="AUTH-PRINCIPAL", password_hash=demo_hash)
        hod = UserAccount(role="hod", staff_id="AUTH-HOD", password_hash=demo_hash,
                          department_code="DEMO-DEPT")
        db.add_all([student, warden, principal, hod])
        db.flush()
        ids = {entry.role: entry.id for entry in (student, warden, principal, hod)}

    def run(scenario):
        async def invoke():
            application = create_app()
            async with application.router.lifespan_context(application):
                transport = httpx.ASGITransport(app=application)
                async with httpx.AsyncClient(transport=transport, base_url=BASE) as client:
                    await scenario(client, application, ids)
        asyncio.run(invoke())

    yield run, factory, ids
    get_settings.cache_clear()


async def assert_homepage_redirect(client, destination):
    response = await client.get("/", follow_redirects=True)
    assert response.status_code == 200
    assert response.url.path == destination
    assert len(response.history) == 1
    redirect = response.history[0]
    assert redirect.status_code == 303
    assert redirect.headers["location"] == destination
    assert redirect.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("cookie", [None, "invalid-token"])
def test_homepage_redirects_unauthenticated_client_to_login(auth_runner, cookie):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        if cookie is not None:
            client.cookies.set(SESSION_COOKIE, cookie)
        await assert_homepage_redirect(client, "/login")
    run(scenario)


def test_homepage_redirects_authenticated_client_to_home(auth_runner):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        response = await client.post(TOKEN, headers=ORIGIN, json=student_login())
        assert response.status_code == 200
        await assert_homepage_redirect(client, "/home")
    run(scenario)


def test_homepage_redirects_expired_session_to_login(auth_runner, monkeypatch):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        response = await client.post(TOKEN, headers=ORIGIN, json=student_login())
        assert response.status_code == 200
        assert (await client.get(ME)).status_code == 200
        token = client.cookies.get(SESSION_COOKIE)
        claims = jwt.decode(token, TEST_KEY, algorithms=[ALGORITHM], audience=AUDIENCE, issuer=ISSUER)
        expiration = claims["exp"]

        class FrozenDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.fromtimestamp(expiration, tz)

        monkeypatch.setattr(jwt.api_jwt, "datetime", FrozenDateTime)
        assert client.cookies.get(SESSION_COOKIE) == token
        await assert_homepage_redirect(client, "/login")
    run(scenario)


def test_student_login_identity_landing_and_logout(auth_runner):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        assert (await client.get("/home/student")).status_code == 303
        assert (await client.get("/login")).status_code == 200
        response = await client.post(TOKEN, json=student_login(), headers=ORIGIN)
        assert response.status_code == 200
        cookie = response.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie
        assert "max-age=28800" in cookie and "; secure" not in cookie
        data = response.json()["data"]
        assert set(data) == {"expires_in", "csrf_token"}
        assert data["expires_in"] == SESSION_SECONDS
        assert response.headers["cache-control"] == "no-store"
        me = (await client.get(ME)).json()["data"]
        assert me == {"id": ids["student"], "role": "student", "hostel_code": "DEMO-HOSTEL",
                      "department_code": "DEMO-DEPT", "csrf_token": data["csrf_token"]}
        assert (await client.get("/home")).status_code == 200
        assert (await client.get("/home/warden")).status_code == 403
        assert (await client.post(LOGOUT, headers=ORIGIN)).json()["error"]["code"] == "CSRF_INVALID"
        assert (await client.post(LOGOUT, headers=ORIGIN | {"X-CSRF-Token": "wrong"})).status_code == 403
        response = await client.post(LOGOUT, headers=ORIGIN | {"X-CSRF-Token": me["csrf_token"]})
        assert response.status_code == 204 and response.content == b""
        assert "max-age=0" in response.headers["set-cookie"].lower()
        assert (await client.get(ME)).status_code == 401
    run(scenario)


@pytest.mark.parametrize("role", ["warden", "principal", "hod"])
def test_staff_id_and_role_landing(auth_runner, role):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        response = await client.post(TOKEN, headers=ORIGIN, json={
            "identifier_kind": "staff_id", "identifier": f"AUTH-{role.upper()}", "password": PASSWORD,
        })
        assert response.status_code == 200
        assert (await client.get(ME)).json()["data"]["role"] == role
        assert (await client.get(f"/home/{role}")).status_code == 200
    run(scenario)


def test_generic_invalid_credentials_and_redacted_validation(auth_runner):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        for payload in (student_login("wrong"), student_login(identifier="ABSENT"),
                        student_login(""), student_login(identifier=""),
                        student_login(identifier="AUTH-WARDEN")):
            response = await client.post(TOKEN, headers=ORIGIN, json=payload)
            assert response.status_code == 401
            assert response.json()["error"]["message"] == "Invalid login credentials."
        invalid = await client.post(TOKEN, headers=ORIGIN, json={
            "identifier_kind": "usn", "password": {"value": "private-validation-marker"},
        })
        assert invalid.status_code in (422, 429)
        assert "private-validation-marker" not in invalid.text
    run(scenario)


def test_structural_validation_and_unsupported_body(auth_runner):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        response = await client.post(TOKEN, headers=ORIGIN, json={"password": "secret-marker"})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "INVALID_INPUT"
        assert "secret-marker" not in response.text
        response = await client.post(TOKEN, headers=ORIGIN, data={"password": "secret-marker"})
        assert response.status_code == 415
        assert "secret-marker" not in response.text
    run(scenario)


@pytest.mark.parametrize("password", ["a" * 72, "é" * 36])
def test_bcrypt_accepts_72_bytes_but_never_truncates_73(auth_runner, password):
    run, factory, ids = auth_runner
    with factory.begin() as db:
        db.get(UserAccount, ids["student"]).password_hash = bcrypt.hashpw(
            password.encode(), bcrypt.gensalt(rounds=4)
        ).decode()

    async def scenario(client, app, ids):
        assert (await client.post(TOKEN, headers=ORIGIN, json=student_login(password))).status_code == 200
        assert (await client.post(TOKEN, headers=ORIGIN, json=student_login(password + "x"))).status_code == 401
    run(scenario)


def test_login_and_logout_reject_cross_origin_and_foreign_session_csrf(auth_runner):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        for headers in ({}, {"Origin": "http://foreign.example"}):
            response = await client.post(TOKEN, json=student_login(), headers=headers)
            assert response.status_code == 403
        first = await client.post(TOKEN, headers=ORIGIN, json=student_login())
        second = await client.post(TOKEN, headers=ORIGIN, json=student_login())
        first_proof = first.json()["data"]["csrf_token"]
        second_proof = second.json()["data"]["csrf_token"]
        assert first_proof != second_proof
        response = await client.post(LOGOUT, headers=ORIGIN | {"X-CSRF-Token": first_proof})
        assert response.status_code == 403
        response = await client.post(LOGOUT, headers={"Origin": "https://foreign.example",
                                                      "X-CSRF-Token": second_proof})
        assert response.status_code == 403
        assert (await client.get(ME)).status_code == 200
    run(scenario)


def test_inactive_account_rejects_password_and_previously_issued_cookie(auth_runner):
    run, factory, _ = auth_runner

    async def scenario(client, app, ids):
        sign_in = await client.post(TOKEN, headers=ORIGIN, json=student_login())
        assert sign_in.status_code == 200
        token = client.cookies.get(SESSION_COOKIE)
        claims = app.state.session_security.verify(token)
        assert claims is not None and claims.account_id == ids["student"]
        me = await client.get(ME)
        assert me.status_code == 200 and me.json()["data"]["id"] == ids["student"]

        with factory.begin() as db:
            db.get(UserAccount, ids["student"]).is_active = False

        assert client.cookies.get(SESSION_COOKIE) == token
        identity = app.state.authentication.current_identity(ids["student"])
        assert identity is None and app.state.session_security.verify(token) == claims
        response = await client.get(ME)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "ACCOUNT_UNAVAILABLE"
        response = await client.post(TOKEN, headers=ORIGIN, json=student_login())
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"
    run(scenario)


def test_missing_and_tampered_jwt_are_rejected(auth_runner):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        assert (await client.get(ME)).status_code == 401
        token, _ = existing_token(app, ids["student"])
        header, payload, signature = token.split(".")
        wrong_first = "B" if signature[0] == "A" else "A"
        tampered = f"{header}.{payload}.{wrong_first}{signature[1:]}"
        for candidate in (tampered, "invalid"):
            client.cookies.set(SESSION_COOKIE, candidate)
            assert (await client.get(ME)).status_code == 401
    run(scenario)


def test_jwt_expiration_exact_boundary_with_valid_login_cookie(auth_runner, monkeypatch):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        response = await client.post(TOKEN, headers=ORIGIN, json=student_login())
        assert response.status_code == 200
        token = client.cookies.get(SESSION_COOKIE)
        claims = jwt.decode(token, TEST_KEY, algorithms=[ALGORITHM], audience=AUDIENCE, issuer=ISSUER)
        expiration = claims["exp"]
        now = expiration - 0.001

        class FrozenDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.fromtimestamp(now, tz)

        # Patch the clock used by PyJWT's signature/claims validation.
        monkeypatch.setattr(jwt.api_jwt, "datetime", FrozenDateTime)
        for validated_at, expected_status in (
            (expiration - 0.001, 200), (expiration, 401), (expiration + 0.001, 401),
        ):
            now = validated_at
            assert client.cookies.get(SESSION_COOKIE) == token
            response = await client.get(ME)
            assert response.status_code == expected_status
            if expected_status == 200:
                assert response.json()["data"]["id"] == ids["student"]
            else:
                assert response.json()["error"]["code"] == "ACCOUNT_UNAVAILABLE"
    run(scenario)


def test_existing_cookie_uses_current_database_role_and_scope(auth_runner):
    run, factory, ids = auth_runner

    async def scenario(client, app, ids):
        client.cookies.set(SESSION_COOKIE, existing_token(app, ids["warden"])[0])
        assert (await client.get("/home/warden")).status_code == 200
        with factory.begin() as db:
            account = db.get(UserAccount, ids["warden"])
            account.role = "principal"
            account.hostel_code = None
        assert (await client.get("/home/warden")).status_code == 403
        me = (await client.get(ME)).json()["data"]
        assert me["role"] == "principal" and me["hostel_code"] is None
        assert (await client.get("/home/principal")).status_code == 200
    run(scenario)


def test_login_http_rate_limit_and_retry_after(auth_runner):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        now = 100.0
        app.state.login_limiter = LoginRateLimiter(clock=lambda: now)
        for _ in range(5):
            assert (await client.post(TOKEN, headers=ORIGIN, json=student_login("wrong"))).status_code == 401
        now = 159.999
        response = await client.post(TOKEN, headers=ORIGIN, json=student_login())
        assert response.status_code == 429
        assert response.headers["Retry-After"] == "1"
        assert "set-cookie" not in response.headers
        now = 160.0
        assert (await client.post(TOKEN, headers=ORIGIN, json=student_login())).status_code == 200
    run(scenario)


def test_secure_cookie_policy_and_current_user_dependency_for_writes(auth_runner):
    run, _, _ = auth_runner

    async def scenario(client, app, ids):
        app.state.secure_session_cookie = True
        response = await client.post(TOKEN, headers=ORIGIN, json=student_login())
        assert "; secure" in response.headers["set-cookie"].lower()
        assert (await client.get(ME)).status_code == 401

        guard = require_roles("student")
        @app.post("/test-only-write", dependencies=[Depends(guard)])
        def test_only_write():
            return {"accepted": True}

        client.cookies.clear()
        token, claims = existing_token(app, ids["student"])
        client.cookies.set(SESSION_COOKIE, token)
        assert (await client.post("/test-only-write", headers=ORIGIN)).status_code == 403
        proof = app.state.session_security.csrf_token(claims)
        assert (await client.post("/test-only-write",
                                  headers=ORIGIN | {"X-CSRF-Token": proof})).status_code == 200
    run(scenario)
