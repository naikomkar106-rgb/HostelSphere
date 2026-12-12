"""Administrative account APIs and protected account pages."""

from typing import Annotated, Literal
from urllib.parse import unquote

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StrictBool, StringConstraints, model_validator

from app.core.auth_security import SESSION_COOKIE
from app.routers.auth import PRIVATE
from app.routers.auth_dependencies import AuthProblem, AuthSession, CurrentUser, require_roles
from app.routers.hostel_records import render_page, response
from app.routers.rooms import ResourceId, require_json
from app.services.authentication import Role

api = APIRouter(prefix="/api/v1", tags=["accounts"])
pages = APIRouter(include_in_schema=False)
Admin = Annotated[AuthSession, Depends(require_roles("admin"))]
Registrar = Annotated[AuthSession, Depends(require_roles("admin", "warden"))]
Code = Annotated[str, StringConstraints(min_length=1, max_length=32)]
FullName = Annotated[str, StringConstraints(min_length=1, max_length=120)]
Email = Annotated[str, StringConstraints(min_length=1, max_length=254)]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class PasswordFields(Payload):
    password: SecretStr = Field(max_length=256)
    confirmation: SecretStr = Field(max_length=256)


class ResetPassword(PasswordFields):
    administrator_password: SecretStr = Field(max_length=256)


class SelfPassword(PasswordFields):
    current_password: SecretStr = Field(max_length=256)


class Registration(PasswordFields):
    role: Literal["student", "warden", "principal", "hod"]
    identifier: Code
    full_name: FullName
    email: Email
    hostel_code: Code | None = None
    department_code: Code | None = None


class AccountEdit(Payload):
    role: Role | None = None
    identifier: Code | None = None
    full_name: FullName | None = None
    email: Email | None = None
    hostel_code: Code | None = None
    department_code: Code | None = None
    is_active: StrictBool | None = None

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set or any(
                name in self.model_fields_set and getattr(self, name) is None
                for name in ("role", "identifier", "is_active")):
            raise ValueError("Provide at least one valid change.")
        return self


def password_args(payload):
    return dict(password=payload.password.get_secret_value(), confirmation=payload.confirmation.get_secret_value())


@api.get("/accounts")
def list_accounts(request: Request, actor: Admin, role: Role | None = None, hostel_code: Code | None = None,
                  department_code: Code | None = None, is_active: bool | None = None,
                  search: Annotated[str, Header(alias="X-Account-Search", max_length=1524)] = "",
                  after: Annotated[int, Query(ge=0, le=2**31 - 1)] = 0,
                  limit: Annotated[int, Query(ge=1, le=100)] = 25):
    try:
        search = unquote(search, errors="strict")
    except UnicodeError:
        raise AuthProblem(422, "INVALID_SEARCH", "Enter a valid account search.") from None
    if len(search) > 254 or any(ord(char) < 32 or ord(char) == 127 for char in search):
        raise AuthProblem(422, "INVALID_SEARCH", "Enter a valid account search.")
    filters = dict(role=role, hostel_code=hostel_code, department_code=department_code, is_active=is_active)
    return response(request.app.state.accounts.search(actor.identity, search, filters, after, limit))


@api.post("/accounts", status_code=201, dependencies=[Depends(require_json)])
def create_account(request: Request, payload: Registration, actor: Registrar):
    fields = payload.model_dump(exclude={"password", "confirmation"})
    result = request.app.state.accounts.create(actor.identity, **fields, **password_args(payload))
    return response({"data": result}, 201)


@api.patch("/accounts/{account_id}", dependencies=[Depends(require_json)])
def edit_account(request: Request, account_id: ResourceId, payload: AccountEdit, actor: Admin):
    result = request.app.state.accounts.update(actor.identity, account_id, payload.model_dump(exclude_unset=True))
    return response({"data": result})


@api.put("/accounts/{account_id}/password", status_code=204, dependencies=[Depends(require_json)])
def reset_password(request: Request, account_id: ResourceId, payload: ResetPassword, actor: Admin):
    request.app.state.accounts.change_password(actor.identity, account_id, **password_args(payload),
                                               administrator=payload.administrator_password.get_secret_value())
    return Response(status_code=204, headers=PRIVATE)


@api.put("/auth/password", status_code=204, dependencies=[Depends(require_json)])
def change_password(request: Request, payload: SelfPassword, actor: CurrentUser):
    request.app.state.accounts.change_password(actor.identity, actor.identity.id, **password_args(payload),
                                               current=payload.current_password.get_secret_value())
    result = Response(status_code=204, headers=PRIVATE)
    result.delete_cookie(SESSION_COOKIE, path="/", httponly=True,
                         secure=request.app.state.secure_session_cookie, samesite="lax")
    return result


@pages.get("/admin/users")
def account_management(request: Request):
    return render_page(request, "accounts.html", ("admin",), require_hostel=False)


@pages.get("/warden/students/new")
def register_student(request: Request):
    return render_page(request, "accounts.html", ("warden",), allow_admin_scope=False)


@pages.get("/account/password")
def password_page(request: Request):
    return render_page(request, "accounts.html", ("student", "warden", "principal", "hod", "admin"),
                       require_hostel=False)
