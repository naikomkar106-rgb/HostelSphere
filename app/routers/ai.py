"""Two approved AI routes that return transient suggestions."""

from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import model_validator
from starlette.concurrency import run_in_threadpool

from app.routers.auth_dependencies import CurrentUser, scoped_session
from app.routers.hostel_records import Details, Payload, Title, Warden, response
from app.routers.rooms import PositiveInt, require_json
from app.services.ai_generation import Language, Tone
from app.services.hostel_operations import OperationProblem

api = APIRouter(prefix="/api/v1/ai", tags=["AI assistance"])


class ComplaintAssistance(Payload):
    mode: Literal["draft", "solution"]
    description: Details | None = None
    complaint_id: PositiveInt | None = None

    @model_validator(mode="after")
    def only_mode_fields(self):
        field = "description" if self.mode == "draft" else "complaint_id"
        if self.model_fields_set != {"mode", field} or getattr(self, field) is None:
            raise ValueError("Provide only the required fields for the selected mode.")
        return self


class NoticeAssistance(Payload):
    topic: Title | None = None
    instructions: Details | None = None
    language: Language
    tone: Tone = "professional"

    @model_validator(mode="after")
    def require_content(self):
        if self.topic is None and self.instructions is None:
            raise ValueError("Provide a notice topic or instructions.")
        return self


@api.post("/complaint-assistance", dependencies=[Depends(require_json)])
async def assist_complaint(payload: ComplaintAssistance, request: Request, session: CurrentUser):
    role = "student" if payload.mode == "draft" else "warden"
    actor = scoped_session(request, session, (role,)).identity
    if actor.role != role or not actor.hostel_code:
        raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")
    assistant = request.app.state.ai
    if payload.mode == "draft":
        suggestion = await assistant.complaint(actor, payload.description)
    else:
        source = await run_in_threadpool(request.app.state.complaints.solution_source, actor, payload.complaint_id)
        suggestion = await assistant.solution(actor, payload.complaint_id, source)
    return response({"data": suggestion})


@api.post("/notice-assistance", dependencies=[Depends(require_json)])
async def assist_notice(payload: NoticeAssistance, request: Request, session: Warden):
    actor = session.identity
    if not actor.hostel_code:
        raise OperationProblem(403, "ROLE_FORBIDDEN", "Access denied.")
    draft = await request.app.state.ai.notice(actor, payload.topic, payload.instructions, payload.language, payload.tone)
    return response({"data": draft})
