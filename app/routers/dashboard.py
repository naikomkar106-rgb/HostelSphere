"""The existing role-scoped dashboard JSON endpoint."""

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.routers.auth_dependencies import CurrentUser
from app.routers.hostel_records import response

api = APIRouter(prefix="/api/v1", tags=["dashboard"])


@api.get("/dashboard")
def read_dashboard(request: Request, session: CurrentUser,
                   academic_year_start: Annotated[int | None, Query(ge=1, le=9999)] = None):
    return response({"data": request.app.state.dashboard.read(session.identity, academic_year_start)})
