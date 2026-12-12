"""Versioned JSON authentication endpoints and protected Jinja2 pages."""

from pathlib import Path
from re import fullmatch
from uuid import uuid4

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.core.institution import DEPARTMENTS, HOSTELS, scope_label
from app.core.auth_security import SESSION_COOKIE, SESSION_SECONDS
from app.repositories.accounts import IdentifierKind
from app.routers.auth_dependencies import (
    AuthProblem, CurrentUser, authenticate_request, require_same_origin,
)
from app.services.authentication import Role
from app.services.authorization import has_role

api = APIRouter(prefix="/api/v1/auth", tags=["authentication"])
pages = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[1] / "templates")
templates.env.filters["scope_label"] = scope_label
templates.env.globals["scope_labels"] = lambda: HOSTELS | DEPARTMENTS
PRIVATE = {"Cache-Control": "no-store", "Referrer-Policy": "same-origin"}
PAGE_HEADERS = {
    **PRIVATE,
    "Content-Security-Policy": "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
}


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)

    identifier_kind: IdentifierKind
    identifier: str = Field(max_length=254)
    password: SecretStr = Field(max_length=256)


def auth_error_response(problem: AuthProblem) -> JSONResponse:
    headers = PRIVATE.copy()
    if problem.retry_after is not None:
        headers["Retry-After"] = str(problem.retry_after)
    return JSONResponse(
        status_code=problem.status, headers=headers,
        content={"error": {"code": problem.code, "message": problem.message,
                           "fields": [], "request_id": uuid4().hex}},
    )


def check_login_request(request: Request) -> None:
    require_same_origin(request)
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise AuthProblem(415, "UNSUPPORTED_MEDIA_TYPE", "Send login credentials as JSON.")
    client = request.client.host if request.client else "unknown"
    retry = request.app.state.login_limiter.retry_after(client)
    if retry is not None:
        raise AuthProblem(429, "LOGIN_RATE_LIMITED", "Too many login attempts.", retry)


@api.post("/token", dependencies=[Depends(check_login_request)])
def login(payload: LoginRequest, request: Request) -> JSONResponse:
    identity = request.app.state.authentication.authenticate(
        payload.identifier_kind, payload.identifier, payload.password.get_secret_value()
    )
    if identity is None:
        raise AuthProblem(401, "INVALID_CREDENTIALS", "Invalid login credentials.")
    security = request.app.state.session_security
    token, claims = security.issue(identity.id, identity.created_at, identity.session_version)
    response = JSONResponse({"data": {"expires_in": SESSION_SECONDS,
                                      "csrf_token": security.csrf_token(claims)}}, headers=PRIVATE)
    response.set_cookie(
        SESSION_COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
        secure=request.app.state.secure_session_cookie, samesite="lax", path="/",
    )
    return response


@api.get("/me")
def current_identity(request: Request, session: CurrentUser) -> JSONResponse:
    identity = session.identity
    proof = request.app.state.session_security.csrf_token(session.claims)
    return JSONResponse({"data": {"id": identity.id, "role": identity.role,
                                  "hostel_code": identity.hostel_code,
                                  "department_code": identity.department_code,
                                  "csrf_token": proof}}, headers=PRIVATE)


@api.post("/logout", status_code=204)
def logout(request: Request, session: CurrentUser) -> Response:
    response = Response(status_code=204, headers=PRIVATE)
    response.delete_cookie(
        SESSION_COOKIE, path="/", httponly=True, secure=request.app.state.secure_session_cookie,
        samesite="lax",
    )
    return response


@pages.get("/", response_class=RedirectResponse)
def homepage(request: Request) -> RedirectResponse:
    destination = "/home" if authenticate_request(request) is not None else "/login"
    return RedirectResponse(destination, status_code=303, headers=PRIVATE)


@pages.get("/login", response_class=HTMLResponse)
def login_page(request: Request) -> Response:
    target = request.query_params.get('next', '')
    target = target if target == '/attendance' or fullmatch(r'/pay/checkout/[0-9a-f]{32}', target) else None
    session = authenticate_request(request)
    if session is not None:
        return RedirectResponse(target or f"/home/{session.identity.role}", status_code=303, headers=PRIVATE)
    return templates.TemplateResponse(request, "login.html", context={'next_path': target}, headers=PAGE_HEADERS)


def render_landing(request: Request, role: Role | None = None) -> Response:
    session = authenticate_request(request)
    if session is None:
        return RedirectResponse("/login", status_code=303, headers=PRIVATE)
    if role is not None and not has_role(session.identity, role):
        raise AuthProblem(403, "ROLE_FORBIDDEN", "Access denied.")
    return templates.TemplateResponse(
        request, "landing.html",
        context={"identity": session.identity, "hostels": sorted(request.app.state.hostels),
                 "csrf_token": request.app.state.session_security.csrf_token(session.claims)},
        headers=PAGE_HEADERS,
    )


@pages.get("/home", response_class=HTMLResponse)
def landing_page(request: Request) -> Response:
    return render_landing(request)


@pages.get("/home/{role}", response_class=HTMLResponse)
def role_landing_page(request: Request, role: Role) -> Response:
    return render_landing(request, role)
