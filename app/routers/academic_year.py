"""Active academic year with native-warden-only writes."""
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import Field

from app.routers.auth_dependencies import CurrentUser
from app.routers.hostel_records import Payload, response
from app.routers.rooms import require_json

api = APIRouter(prefix="/api/v1", tags=["academic year"])


class YearChange(Payload):
    academic_year_start: Annotated[int, Field(strict=True, ge=1900, le=9998)]


@api.get("/academic-year")
def current(request: Request, session: CurrentUser):
    return response({"data": request.app.state.academic_year.read(session.identity)})


@api.put("/academic-year", dependencies=[Depends(require_json)])
def change(payload: YearChange, request: Request, session: CurrentUser):
    return response({"data": request.app.state.academic_year.change(session.identity, payload.academic_year_start)})
