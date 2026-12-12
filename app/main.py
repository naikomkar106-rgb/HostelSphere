"""FastAPI entry point. Startup configures authentication without connecting."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from secrets import token_bytes

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import literal_column, select, table
from sqlalchemy.exc import SQLAlchemyError

from app.core.auth_security import LoginRateLimiter, SessionSecurity
from app.core.config import get_settings
from app.core.database import SCHEMA_REVISION, build_engine, build_session_factory
from app.routers.academic_year import api as academic_year_api
from app.services.academic_year import AcademicYearService
from app.routers.payments import api as payment_api, pages as payment_pages
from app.services.payments import PaymentService
from app.routers.accounts import api as account_api, pages as account_pages
from app.routers.ai import api as ai_api
from app.routers.attendance import api as attendance_api, pages as attendance_pages
from app.routers.dashboard import api as dashboard_api
from app.routers.fees import api as fee_api, pages as fee_pages
from app.routers.notices import api as notice_api, pages as notice_pages
from app.routers.auth import api, auth_error_response, pages
from app.routers.auth_dependencies import AuthProblem, origin_of
from app.routers.hostel_records import api as records_api, pages as records_pages
from app.routers.rooms import api as room_api, pages as room_pages
from app.services.account_management import AccountManagement
from app.services.authentication import AuthenticationService
from app.repositories.notice_privacy import NoticePrivacy
from app.services.ai_assistance import AiAssistance
from app.services.ai_generation import AiGenerationService
from app.services.ai_receipts import DraftReceipts
from app.services.attendance import AttendanceService
from app.services.dashboard import DashboardService
from app.services.fees import FeeService
from app.services.notices import NoticeService
from app.services.complaints import ComplaintService
from app.services.hostel_operations import OperationProblem
from app.services.rooms import RoomProblem, RoomService
from app.services.visitors import VisitorService


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    production = settings.app_env == "production"
    origin = origin_of(settings.auth_public_origin, origin_only=True) if settings.auth_public_origin else None
    if (settings.auth_public_origin is not None and origin is None
            or production and (origin is None or origin[0] != "https")):
        raise ValueError("Configure AUTH_PUBLIC_ORIGIN as a valid HTTPS origin in production.")
    key = settings.jwt_secret.get_secret_value().encode("utf-8") if settings.jwt_secret else token_bytes(32)
    application.state.session_security = SessionSecurity(key)
    application.state.auth_origin = origin
    application.state.public_origin = settings.auth_public_origin.rstrip('/') if settings.auth_public_origin else None
    application.state.secure_session_cookie = production
    application.state.login_limiter = LoginRateLimiter()
    engine = build_engine(settings)
    try:
        application.state.engine = engine
        application.state.production = production
        application.state.session_factory = build_session_factory(engine, settings)
        application.state.hostels = settings.hostels
        application.state.departments = settings.departments
        application.state.accounts = AccountManagement(application.state.session_factory, settings.hostels, settings.departments)
        application.state.authentication = AuthenticationService(application.state.session_factory)
        application.state.rooms = RoomService(application.state.session_factory, key)
        application.state.complaints = ComplaintService(application.state.session_factory, key)
        application.state.visitors = VisitorService(application.state.session_factory, key)
        application.state.attendance = AttendanceService(application.state.session_factory, key)
        application.state.dashboard = DashboardService(application.state.session_factory, settings.hostels)
        application.state.fees = FeeService(application.state.session_factory, key)
        application.state.academic_year = AcademicYearService(application.state.session_factory, key, settings.hostels)
        application.state.payments = PaymentService(application.state.session_factory, key, application.state.public_origin)
        application.state.notices = NoticeService(application.state.session_factory, key)
        application.state.ai = AiAssistance(AiGenerationService(settings.groq_api_key, settings.groq_model),
                                            DraftReceipts(key), NoticePrivacy(application.state.session_factory))
        yield
    finally:
        engine.dispose()


async def handle_auth_problem(request: Request, problem: AuthProblem) -> JSONResponse:
    return auth_error_response(problem)


async def handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    return auth_error_response(AuthProblem(422, "INVALID_INPUT", "Invalid request fields."))


async def handle_room_problem(request: Request, problem: RoomProblem) -> JSONResponse:
    return auth_error_response(AuthProblem(problem.status, problem.code, problem.message))


async def handle_operation_problem(request: Request, problem: OperationProblem) -> JSONResponse:
    return auth_error_response(AuthProblem(problem.status, problem.code, problem.message))


def health(request: Request) -> PlainTextResponse:
    headers = {"Cache-Control": "no-store"}
    try:
        with request.app.state.engine.connect() as connection:
            connection.execute(select(1)).scalar_one()
            if request.app.state.production and connection.execute(
                select(literal_column('version_num')).select_from(table('alembic_version'))
            ).scalars().all() not in ([SCHEMA_REVISION], ["0006_hostel_operations"]):
                return PlainTextResponse("unavailable", status_code=503, headers=headers)
    except SQLAlchemyError:
        return PlainTextResponse("unavailable", status_code=503, headers=headers)
    return PlainTextResponse("ok", headers=headers)


def create_app() -> FastAPI:
    application = FastAPI(title="HostelSphere", lifespan=lifespan)
    application.add_exception_handler(AuthProblem, handle_auth_problem)
    application.add_exception_handler(RequestValidationError, handle_validation_error)
    application.add_exception_handler(RoomProblem, handle_room_problem)
    application.add_exception_handler(OperationProblem, handle_operation_problem)
    application.add_api_route("/healthz", health, methods=["GET"], include_in_schema=False)
    application.include_router(api)
    application.include_router(account_api)
    application.include_router(payment_api)
    application.include_router(academic_year_api)
    application.include_router(payment_pages)
    application.include_router(account_pages)
    application.include_router(room_api)
    application.include_router(room_pages)
    application.include_router(records_api)
    application.include_router(records_pages)
    application.include_router(attendance_api)
    application.include_router(attendance_pages)
    application.include_router(dashboard_api)
    application.include_router(fee_api)
    application.include_router(fee_pages)
    application.include_router(notice_api)
    application.include_router(notice_pages)
    application.include_router(ai_api)
    application.include_router(pages)
    application.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
    return application


app = create_app()
