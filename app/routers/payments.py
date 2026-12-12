"""Sandbox payment orders, checkout views and scoped PDF receipts."""
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Path, Request
from fastapi.responses import RedirectResponse, Response

from app.core.qr import qr_image
from app.routers.auth import PAGE_HEADERS, PRIVATE, templates
from app.routers.auth_dependencies import AuthProblem, authenticate_request
from app.routers.fees import CreateIntent, Reader
from app.routers.hostel_records import Payload, Student, response
from app.routers.rooms import ResourceId, require_json
from app.services.payments import receipt_pdf

api = APIRouter(prefix="/api/v1", tags=["sandbox checkout"])
pages = APIRouter(include_in_schema=False)
Reference = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")]


class OrderInput(CreateIntent):
    method: Literal["demo_upi", "qr"]


class OrderAction(Payload):
    action: Literal["authorize", "cancel", "expire", "simulate_decline"]


def public_origin(request):
    if request.app.state.public_origin:
        return request.app.state.public_origin
    # The only implicit origin is local browser testing or development.
    if request.url.hostname not in {"localhost", "127.0.0.1", "::1", "testserver"}:
        raise AuthProblem(503, "CHECKOUT_ORIGIN_REQUIRED", "The public checkout origin is not configured.")
    return str(request.base_url).rstrip("/")


@api.post("/fee-assessments/{assessment_id}/orders", status_code=201, dependencies=[Depends(require_json)])
def create_order(assessment_id: ResourceId, payload: OrderInput, request: Request, session: Student):
    return response({"data": request.app.state.payments.create_order(
        session.identity, assessment_id, payload.amount_paise, payload.method, public_origin(request),
    )}, 201)


@api.get("/payment-orders/{reference}")
def order_status(reference: Reference, request: Request, session: Student):
    return response({"data": request.app.state.payments.status(session.identity, reference)})


@api.post("/payment-orders/{reference}/actions", dependencies=[Depends(require_json)])
def order_action(reference: Reference, payload: OrderAction, request: Request, session: Student):
    return response({"data": request.app.state.payments.authorize(session.identity, reference, payload.action)})


@api.get("/payment-receipts/{payment_id}")
def read_receipt(payment_id: ResourceId, request: Request, session: Reader):
    report = request.app.state.payments.receipt(session.identity, payment_id)
    return Response(receipt_pdf(report), media_type="application/pdf", headers={
        **PRIVATE, "Content-Disposition": f'attachment; filename="HostelSphere-{report["number"]}.pdf"',
        "X-Content-Type-Options": "nosniff",
    })


@pages.get("/pay/{mode}/{reference}")
def checkout(mode: Literal["checkout", "qr"], reference: Reference, request: Request):
    session = authenticate_request(request)
    if session is None:
        return RedirectResponse("/login?" + urlencode({"next": "/pay/checkout/" + reference}),
                                status_code=303, headers=PRIVATE)
    if session.identity.role != "student":
        raise AuthProblem(403, "ROLE_FORBIDDEN", "Only the student who placed this order can open it.")
    order = request.app.state.payments.status(session.identity, reference)
    image = qr_image(public_origin(request) + order["checkout_path"]) if mode == "qr" and order["status"] == "pending" else None
    return templates.TemplateResponse(request, "payment_checkout.html", context={
        "order": order, "mode": mode, "qr": image,
        "csrf_token": request.app.state.session_security.csrf_token(session.claims),
    }, headers={**PAGE_HEADERS, "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": PAGE_HEADERS["Content-Security-Policy"] + "; img-src 'self' data:"})
