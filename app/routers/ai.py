"""Transient notice suggestions and the retired complaint-assistance route."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.routers.auth_dependencies import CurrentUser
from app.routers.hostel_records import Details, Payload, Warden, response
from app.routers.rooms import require_json
from app.services.hostel_operations import OperationProblem

api = APIRouter(prefix="/api/v1/ai", tags=["AI assistance"])


class NoticeAssistance(Payload):
    instruction: Details


@api.post("/complaint-assistance", deprecated=True)
def retired_complaint_assistance(session: CurrentUser):
    raise OperationProblem(410, "COMPLAINT_AI_RETIRED", "Complaints are handled manually.")


@api.post("/notice-assistance", dependencies=[Depends(require_json)])
async def assist_notice(payload: NoticeAssistance, request: Request, session: Warden,
                        variant: Annotated[int, Query(ge=0, le=99)] = 0):
    actor = session.identity
    if not actor.hostel_code:
        raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")
    draft = await request.app.state.ai.notice(actor, payload.instruction, variant)
    return response({"data": draft})
