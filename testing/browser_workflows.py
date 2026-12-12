"""Headless Playwright workflows on a throwaway SQLite database."""

import argparse
import json
from contextlib import ExitStack
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from secrets import token_urlsafe
import re
from time import monotonic
from traceback import extract_tb
from urllib.parse import urlsplit
from uuid import uuid4

from sqlalchemy import select

from app.models import Complaint, FeeLedger, HostelActivity
from testing.isolation import EVIDENCE, ROLES, isolated_server, write_report

API = "/api/v1"
SCREENSHOT_MASK = (
    "input, textarea, select, #password-output, #qr-manual, #attendance-qr, #attendance-camera, "
    "#fee-history, #fee-receipt, #fee-qr, #records-list, #attendance-roster, #student-results, "
    "#host-results, #allocation-feedback, #room-feedback, #records-feedback, [data-dashboard-private], "
    "#account-list, #selected-account, #attendance-success-details, #daily-groups, .pay-card dl, .pay-ref, #checkout-qr"
)


def safe_path(url):
    path = urlsplit(url).path
    return path if re.fullmatch(r"/[A-Za-z0-9/_-]*", path) else "unavailable"


def diagnose(error, workflow):
    frame = next((frame for frame in reversed(extract_tb(error.__traceback__))
                  if Path(frame.filename).name == "browser_workflows.py"), None)
    raw = str(error)
    operation = re.match(r"([A-Za-z]+\.[a-z_]+):", raw)
    duration = re.search(r"\b(?:Timeout|timeout) (\d+(?:\.\d+)?)ms", raw)
    details = {"type": type(error).__name__, "source": f"{frame.name}:{frame.lineno}" if frame else None}
    if operation:
        details["playwright_operation"] = operation.group(1)
    if duration:
        details["timeout_ms"] = float(duration.group(1))
    server_error = any(event.get("status", 0) >= 500 for event in workflow.browser_errors)
    return {"operation": workflow.operation if frame and frame.name == "login" else details["source"],
            "sanitized_exception": details, "page_path": safe_path(workflow.page.url) if workflow.page else None,
            "browser_errors": workflow.browser_errors,
            "classification": "application HTTP error observed" if server_error else "requires failure review"}


def require(value, message):
    if not value:
        raise AssertionError(message)


class Workflow:
    def __init__(self, browser, origin, fixture, exit_stack, expect):
        self.browser, self.origin, self.expect = browser, origin, expect
        self.password, self.user_ids, self.sessions, self.revision = fixture
        self.exit_stack = exit_stack
        self.page = None
        self.operation = None
        self.browser_errors = []
        self.browser_timings = []

    def login(self, actor, *, location=None, credentials=None):
        context = self.browser.new_context(viewport={"width": 1330, "height": 960})
        self.exit_stack.callback(context.close)
        if location:
            context.grant_permissions(["geolocation"], origin=self.origin)
            context.set_geolocation({"latitude": location[0], "longitude": location[1]})
        page = self.page = context.new_page()
        self.observe(page)
        page.set_default_timeout(6500)
        return self.sign_in(page, actor, credentials)

    def observe(self, page):
        def log_error(error):
            kind = re.match(r"([A-Za-z]+Error):", str(error))
            self.browser_errors.append({"event": "pageerror", "type": kind.group(1) if kind else "JavaScript error"})

        def log_request_error(request):
            code = re.search(r"\bERR_[A-Z_]+", request.failure or "")
            self.browser_errors.append({"event": "requestfailed", "path": safe_path(request.url),
                                        "code": code.group(0) if code else "request failed"})

        def log_response(response):
            if response.status >= 400:
                self.browser_errors.append({"event": "http", "status": response.status,
                                            "path": safe_path(response.url)})

        page.on("pageerror", log_error)
        page.on("requestfailed", log_request_error)
        page.on("response", log_response)
        page.on("requestfinished", self.record_request)

    def record_request(self, request):
        timing = request.timing
        path = re.sub(r"/[0-9a-f]{32}(?=/|$)", "/:reference", safe_path(request.url))
        if timing["responseEnd"] >= 0:
            self.browser_timings.append({"path": path, "kind": request.resource_type, "method": request.method,
                                         "ms": round(timing["responseEnd"], 1)})

    def sign_in(self, page, actor, credentials=None):
        self.operation = f"{actor}: open signed-out root and find sign-in form"
        page.goto(self.origin + "/")
        self.expect(page.get_by_role("heading", name="Sign in")).to_be_visible()
        kind, identifier, role, *_ = credentials or ROLES[actor]
        page.locator("#identifier-kind").select_option(kind)
        page.locator("#identifier").fill(identifier)
        page.locator("#password").fill(credentials[3] if credentials else self.password)
        self.operation = f"{actor}: submit credentials"
        page.get_by_role("button", name="Sign in").click()
        self.operation = f"{actor}: wait for authenticated /home"
        page.wait_for_url(self.origin + "/home")
        self.operation = f"{actor}: verify role-specific dashboard"
        self.expect(page.locator(f'#dashboard[data-role="{role}"]')).to_be_visible()
        self.expect(page.get_by_role("heading", name=re.compile(rf"^{role} (home|dashboard)$", re.IGNORECASE))).to_be_visible()
        return page

    def goto(self, page, path):
        self.page = page
        return page.goto(self.origin + path)

    def api(self, page, path, method="GET", data=None, *, csrf=True):
        # Negative/security checks without duplicating positive UI mutations.
        return page.evaluate("""async ({path, method, data, csrf}) => {
            const headers = {"Content-Type": "application/json"};
            if (csrf) {
                const node = document.querySelector("[data-csrf]");
                if (node) headers["X-CSRF-Token"] = node.dataset.csrf;
            }
            const response = await fetch(path, {method, headers, credentials: "same-origin",
                body: data === null ? undefined : JSON.stringify(data)});
            const json = response.status === 204 ? null : await response.json();
            return {status: response.status, code: json?.error?.code ?? null, data: json?.data ?? null};
        }""", {"path": API + path, "method": method, "data": data, "csrf": csrf})

    def room(self, page, name, capacity, bathroom):
        card = page.locator(f'[data-position="{name}"]')
        card.locator("[data-configure]").click()
        page.locator("#room-capacity").select_option(str(capacity))
        page.locator("#room-type").select_option(bathroom)
        page.locator("#room-form button[type=submit]").click()
        self.expect(page.locator("#room-feedback")).to_have_text(f"Room {name} saved.")
        self.expect(card.locator("[data-details]")).to_contain_text("Attached bathroom" if bathroom == "attached" else "Non-attached bathroom")

    def find_student(self, page, actor):
        page.locator("#student-usn").fill(ROLES[actor][1])
        page.locator("#find-student").click()
        self.expect(page.locator("#student-results")).to_contain_text(ROLES[actor][5])
        page.locator("#student-results input[name=student_id]").check()

    def allocate(self, page, actor, room, bathroom):
        self.find_student(page, actor)
        page.locator("#preference").select_option(bathroom)
        page.locator("#find-rooms").click()
        page.get_by_role("button", name="Confirm " + room, exact=True).click()
        self.expect(page.locator("#room-feedback")).to_contain_text(f"Room {room} allocated")


def authentication(w):
    student = None
    for actor in ("student", "warden", "principal", "hod"):
        page = w.login(actor)
        if actor == "student":
            student = page
        w.expect(page.get_by_role("link", name="Notices", exact=True)).to_be_visible()
        w.expect(page.get_by_role("link", name="Attendance", exact=True)).to_be_visible()
        w.expect(page.get_by_role("link", name="Manage hostel rooms")).to_have_count(int(actor == "warden"))
        w.expect(page.get_by_role("link", name="Hostel fees", exact=True)).to_have_count(int(actor in ("student", "warden")))
    page = w.page = student
    page.get_by_role("button", name="Sign out").click()
    page.wait_for_url("**/login")
    w.goto(page, "/home")
    page.wait_for_url("**/login")
    page.locator("#identifier").fill(ROLES["student"][1])
    page.locator("#password").fill("deliberately-wrong-password")
    page.get_by_role("button", name="Sign in").click()
    w.expect(page.locator("#auth-feedback")).to_have_text("Invalid login credentials.")


def rooms(w):
    page = w.login("warden")
    w.goto(page, "/warden/rooms")
    w.expect(page.locator("[data-position]")).to_have_count(72)
    w.room(page, "G1", 2, "attached")
    w.room(page, "G2", 1, "non_attached")
    w.room(page, "G3", 3, "attached")
    w.find_student(page, "student")
    page.locator("#preference").select_option("attached")
    page.locator("#find-rooms").click()
    w.expect(page.locator("#suggestion-list button").first).to_have_text("Confirm G3")
    page.get_by_role("button", name="Confirm G3").click()
    w.expect(page.locator("#room-feedback")).to_contain_text("Room G3 allocated")
    w.allocate(page, "student", "G1", "attached")
    w.expect(page.locator('[data-stat="capacity"]')).to_have_text("6")
    w.expect(page.locator('[data-stat="occupied"]')).to_have_text("1")
    w.expect(page.locator('[data-stat="available"]')).to_have_text("5")
    w.expect(page.locator('[data-position="G3"] [data-details]')).to_contain_text("0/3 occupied")


def rooms_name_search(w):
    page = w.login("warden")
    w.goto(page, "/warden/rooms")
    field = page.locator("#student-name, input[placeholder*='name' i], input[aria-label*='name' i]").first
    if field.count() == 0:
        field = page.locator("#student-usn")
    field.fill(ROLES["student"][5])
    page.locator("#find-student").click()
    w.expect(page.locator("#student-results input[name=student_id]"),
             "Room search should return a selectable student for the input name.").to_have_count(1)
    field.fill("sAmPlE rEsIdEnT")
    page.locator("#find-student").click()
    w.expect(page.locator("#student-results input[name=student_id]")).to_have_count(3)


def dashboards(w):
    for actor, section in (("student", "Room and allocation"), ("warden", "Hostel occupancy"),
                           ("principal", "Campus overview"), ("hod", "Department room allocations")):
        page = w.login(actor)
        w.expect(page.get_by_role("heading", name=section)).to_be_visible()
        page.locator("#dashboard-year").fill("2040")
        page.get_by_role("button", name="Refresh dashboard").click()
        w.expect(page.get_by_role("heading", name="Hostel fees · 2040–2041")).to_be_visible()
        w.expect(page.get_by_text("No fee assessments for this academic year.")).to_be_visible()
        page.set_viewport_size({"width": 390, "height": 844})
        require(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),
                "The mobile dashboard should not create horizontal page overflow.")


def complaints(w):
    student = w.login("student")
    w.goto(student, "/complaints")
    student.locator("#complaint-title").fill("Sample leaking tap")
    student.locator("#complaint-description").fill("A tap is leaking in the common bathroom.")
    student.locator("#entry-category").select_option("plumbing")
    student.locator("#entry-priority").select_option("medium")
    student.get_by_role("button", name="Submit complaint").click()
    w.expect(student.locator("#records-list")).to_contain_text("Sample leaking tap")
    warden = w.login("warden")
    w.goto(warden, "/complaints")
    row = warden.locator("#records-list tr").filter(has_text="Sample leaking tap")
    w.expect(row).to_contain_text(ROLES["student"][5])
    w.expect(row).to_contain_text(ROLES["student"][1])
    for action in ("Acknowledge", "Start work", "Resolve"):
        row.get_by_role("button", name="View details").click()
        warden.get_by_role("dialog").get_by_role("button", name=action, exact=True).click()
        w.expect(warden.locator("#records-feedback")).to_have_text("Complaint updated.")
    student.reload()
    row_student = student.locator("#records-list tr").filter(has_text="Sample leaking tap")
    w.expect(row_student).to_contain_text("Resolved")
    row_student.get_by_role("button", name="View details").click()
    w.expect(student.get_by_role("dialog")).to_contain_text("A tap is leaking")
    w.expect(student.get_by_role("button", name="Request reopening")).to_have_count(0)
    data = w.api(student, "/complaints")["data"][0]
    retired = w.api(student, f"/complaints/{data['id']}/reopen-requests", "POST", {"reason": "New issue"})
    require(retired["status"] == 410, "Reopening remained available through the old route.")
    w.page = warden


def visitors(w):
    page = w.login("warden")
    w.goto(page, "/warden/visitors")
    page.locator("#host-usn").fill(ROLES["student"][1])
    page.get_by_role("button", name="Find student").click()
    page.locator("#host-results input[name=student_id]").check()
    page.locator("#visitor-name").fill("Synthetic Visitor")
    page.locator("#visitor-contact").fill("9999900000")
    page.locator("#visitor-purpose").fill("Campus visit")
    page.get_by_role("button", name="Record entry").click()
    card = page.locator("#records-list tr").filter(has_text="Synthetic Visitor")
    w.expect(card).to_contain_text("Active")
    card.get_by_role("button", name="View details").click()
    w.expect(page.get_by_role("dialog").get_by_role("button", name="Check out now")).to_be_visible()
    query = w.api(page, "/visits?state=open")
    record = next(entry for entry in query["data"] if entry["visitor_name"] == "Synthetic Visitor")
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("dialog").get_by_role("button", name="Check out now").click()
    w.expect(page.locator("#records-feedback")).to_have_text("Visitor checked out.")
    page.locator("#visit-state").select_option("closed")
    page.get_by_role("button", name="Find visits").click()
    w.expect(card).to_be_visible()
    w.expect(card).to_contain_text("Completed")
    repeat = w.api(page, f"/visits/{record['id']}/checkout", "PUT", {})
    require(repeat["status"] == 409, "Duplicate visitor checkout was accepted.")


def decode_qr(image):
    return image.evaluate("""async image => {
        await image.decode();
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = 600;
        const ctx = canvas.getContext('2d', {willReadFrequently: true});
        ctx.fillStyle = '#fff';
        ctx.fillRect(0, 0, 600, 600);
        ctx.drawImage(image, 0, 0, 600, 600);
        const pixels = ctx.getImageData(0, 0, 600, 600);
        return window.jsQR(pixels.data, 600, 600)?.data;
    }""")


def attendance(w):
    warden = w.login("warden")
    w.goto(warden, "/attendance")
    warden.get_by_text("Geofence settings", exact=True).click()
    warden.locator("#latitude").fill("0")
    warden.locator("#longitude").fill("0")
    warden.get_by_role("button", name="Start Attendance").click()
    w.expect(warden.locator("#attendance-feedback")).to_have_text("Attendance started.")
    w.expect(warden.locator("#attendance-qr")).to_be_visible()
    warden.locator("#attendance-qr").evaluate("image => image.decode()")
    qr = decode_qr(warden.locator("#attendance-qr"))
    require(bool(qr), "Server did not supply the synthetic QR token.")
    # The real server token lifetime remains in force. Observe the next QR.
    original_source = warden.locator("#attendance-qr").get_attribute("src")
    w.expect(warden.locator("#attendance-qr")).not_to_have_attribute("src", original_source, timeout=70000)
    w.expect(warden.locator("#attendance-qr")).to_be_visible()
    qr = decode_qr(warden.locator("#attendance-qr"))
    require(bool(qr), "A refreshed QR token was not displayed.")
    sid = warden.locator("#session-select").input_value()
    browser_sessions = (("student", (0.0, 0.0)), ("second", (0.01, 0.0)))
    for actor, position in browser_sessions:
        student = w.login(actor, location=position)
        require(qr.startswith(w.origin + "/attendance#qr="), "Attendance QR should encode a local scanner link.")
        if actor == "student":
            student.set_viewport_size({"width": 390, "height": 844})
            w.goto(student, "/attendance")
            w.expect(student.locator("#session-select")).to_have_value(sid)
            student.evaluate("""() => {
                navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('Denied', 'NotAllowedError'); };
            }""")
            student.locator("#scan-qr").click()
            w.expect(student.locator("#attendance-feedback")).to_contain_text("Camera access was denied")
            student.evaluate("""source => {
                navigator.mediaDevices.getUserMedia = async () => {
                    const image = new Image();
                    image.src = source;
                    await image.decode();
                    const canvas = document.createElement('canvas');
                    canvas.width = canvas.height = 600;
                    const ctx = canvas.getContext('2d');
                    function paint() {
                        ctx.fillStyle = 'white';
                        ctx.fillRect(0, 0, 600, 600);
                        ctx.drawImage(image, 0, 0, 600, 600);
                    }
                    const stream = canvas.captureStream(10);
                    window.syntheticCamera = stream;
                    function feed() {
                        if (stream.getVideoTracks()[0].readyState === 'ended') return;
                        paint();
                        requestAnimationFrame(feed);
                    }
                    paint();
                    requestAnimationFrame(feed);
                    return stream;
                };
            }""", warden.locator("#attendance-qr").get_attribute("src"))
            student.locator("#scan-qr").click()
            w.expect(student.locator("#submit-location")).to_be_enabled()
            require(student.evaluate("syntheticCamera.getVideoTracks()[0].readyState === 'ended'"),
                    "Scanner did not stop the simulated camera after decoding.")
        else:
            w.goto(student, qr.removeprefix(w.origin))
            w.expect(student.locator("#session-select")).to_have_value(sid)
        student.locator("#submit-location").click()
        status = student.locator("#attendance-feedback")
        if actor == "student":
            w.expect(status).to_have_text("Attendance recorded.")
            w.expect(student.get_by_role("heading", name="Attendance Successful")).to_be_visible()
            student.get_by_role("button", name="View attendance history").click()
            student.goto("about:blank")
            w.goto(student, qr.removeprefix(w.origin))
            student.locator("#submit-location").click()
            w.expect(student.get_by_role("heading", name="Attendance Successful")).to_be_visible()
        else:
            w.expect(status).to_contain_text("outside the hostel geofence")
    warden.locator("#refresh-history").click()
    w.expect(warden.locator("#attendance-history")).to_contain_text("QR and GPS")
    w.expect(warden.get_by_role("button", name="Show session password")).to_have_count(0)
    w.expect(warden.get_by_role("button", name="Void attendance")).to_have_count(0)
    roster = warden.locator("#attendance-roster")
    warden.locator("#roster-search").fill(ROLES["second"][1])
    warden.locator("#roster-status").select_option("Pending")
    w.expect(roster).to_contain_text(ROLES["second"][1])
    w.expect(roster).not_to_contain_text(ROLES["student"][1])
    warden.locator("#roster-status").select_option("")
    with w.sessions() as session:
        rows = session.scalars(select(HostelActivity).where(HostelActivity.session_id == int(sid))).all()
        require(len(rows) == 1 and rows[0].method == "qr_gps", "The QR session should have exactly one record.")
        cid = rows[0].id
    correction = w.api(warden, f"/attendance/records/{cid}/corrections", "POST", {"effect": "void", "reason": "Retired"})
    require(correction["status"] == 410, "A Warden could still modify recorded attendance.")
    warden.once("dialog", lambda dialog: dialog.accept())
    warden.locator("#close-session").click()
    w.expect(warden.locator("#attendance-feedback")).to_have_text("Attendance session closed.")
    w.expect(roster).to_contain_text("Absent")
    w.page = warden


def fees(w):
    page = w.login("warden")
    # Configure an independent floor so this workflow does not depend on room-case state.
    w.goto(page, "/warden/rooms")
    page.get_by_role("tab", name="First").click()
    for actor, room, capacity, bathroom in (
        ("student", "F1", 1, "attached"), ("second", "F2", 2, "non_attached"),
        ("third", "F3", 3, "attached"),
    ):
        w.room(page, room, capacity, bathroom)
        w.allocate(page, actor, room, bathroom)
    w.goto(page, "/fees")
    page.locator("#fee-year").fill("2026")
    page.get_by_role("button", name="Search", exact=True).click()
    for actor, amount in (("student", "80,000"), ("second", "70,000"), ("third", "80,000")):
        card = page.locator("#fee-list article").filter(has_text=ROLES[actor][5])
        page.once("dialog", lambda dialog: dialog.accept())
        card.get_by_role("button", name="Post annual assessment").click()
        w.expect(card).to_contain_text(amount)
    w.expect(page.locator("#fee-assessed")).to_contain_text("2,30,000")
    student = w.login("student")
    w.goto(student, "/fees")
    student.get_by_role("button", name="Pay Hostel Fees").click()
    student.locator("#fee-amount").fill("80000.01")
    student.get_by_role("button", name="Pay using Demo UPI").click()
    w.expect(student.locator("#fee-feedback")).to_contain_text("within your outstanding balance")
    student.locator("#fee-amount").fill("1500.25")
    for full in (False, True):
        if full:
            student.get_by_role("button", name="Pay Hostel Fees").click()
            student.get_by_role("button", name="Use full balance").click()
        student.get_by_role("button", name="Pay using Demo UPI").click()
        student.get_by_role("button", name="Pay Now").click()
        student.get_by_role("button", name="Authorize Demo Payment").click()
        w.expect(student.get_by_role("heading", name="Payment Successful")).to_be_visible()
        student.get_by_role("link", name="Done", exact=True).click()
        w.expect(student.locator("#fee-list")).to_contain_text("₹78,499.75 outstanding" if not full else "₹0.00 outstanding")
    student.get_by_role("button", name="View history · Fully Paid").click()
    w.expect(student.get_by_role("link", name="Download receipt")).to_have_count(2)


def notices(w):
    warden = w.login("warden")
    w.goto(warden, "/notices")
    warden.locator("#notice-title").fill("Sample hostel update")
    warden.locator("#notice-language").select_option("en")
    warden.locator("#notice-body").fill("First draft.")
    warden.get_by_role("button", name="Save draft", exact=True).click()
    card = warden.locator("#notice-list tr").filter(has_text="Sample hostel update")
    card.get_by_role("button", name="Edit draft").click()
    warden.locator("#notice-body").fill("Edited maintenance update.")
    warden.get_by_role("button", name="Save draft", exact=True).click()
    card.get_by_role("button", name="View notice").click()
    w.expect(warden.get_by_role("dialog")).to_contain_text("Edited maintenance update.")
    warden.get_by_role("button", name="Close preview").click()
    student = w.login("student")
    w.goto(student, "/notices")
    w.expect(student.locator("#notice-list")).to_contain_text("No notices")
    warden.once("dialog", lambda dialog: dialog.accept())
    card.get_by_role("button", name="Approve and publish").click()
    w.expect(card).to_contain_text("Published")
    student.locator("#notice-refresh").click()
    student.get_by_role("button", name="View notice").click()
    w.expect(student.get_by_role("dialog")).to_contain_text("Edited maintenance update.")
    student.get_by_role("button", name="Close preview").click()
    warden.once("dialog", lambda dialog: dialog.accept())
    card.get_by_role("button", name="Withdraw notice").click()
    w.expect(card).to_contain_text("Withdrawn")
    student.locator("#notice-refresh").click()
    w.expect(student.locator("#notice-list")).to_contain_text("No notices")


async def outage_provider(key, model, system, contents, schema):
    """Return a deterministic provider reply through the real application validator."""
    from testing.live_groq import OUTAGE_INSTRUCTION
    instruction = json.loads(contents)
    assert instruction["instruction"] == OUTAGE_INSTRUCTION
    assert instruction["language"] == "en" and schema["additionalProperties"] is False
    alternative = instruction["style"].startswith("Direct")
    title = "Scheduled internet outage" if alternative else "Internet service interruption"
    body = ("Internet will be unavailable on 13 December from 06:00 AM to 06:00 PM. "
            "Service will resume after 06:00 PM. We apologize for the inconvenience.")
    if alternative:
        body = ("On 13 December, internet service will be interrupted from 6:00 AM to 6:00 PM. "
                "Service will be restored after 6:00 PM. We apologize for the inconvenience.")
    return json.dumps({"title": title, "body": body, "language": "en"})


def notice_assistant(w):
    from testing.live_groq import OUTAGE_INSTRUCTION

    page = w.login("warden")
    w.goto(page, "/notices")
    page.locator("#notice-title").fill("Manual title")
    page.locator("#notice-body").fill("Manual content.")
    page.locator("#notice-instruction").fill(OUTAGE_INSTRUCTION)
    page.get_by_role("button", name="Generate Notice").click()
    preview = page.locator("#notice-ai-preview")
    w.expect(preview).to_contain_text("13 December from 06:00 AM to 06:00 PM")
    w.expect(preview).to_contain_text("resume after 06:00 PM")
    w.expect(preview).to_contain_text("apologize")
    w.expect(page.locator("#notice-title")).to_have_value("Manual title")
    page.get_by_role("button", name="Use Notice").click()
    w.expect(page.locator("#notice-title")).to_have_value("Manual title")
    page.get_by_role("button", name="Regenerate").click()
    w.expect(page.locator("#notice-ai-title")).to_have_text("Scheduled internet outage")
    w.expect(preview).to_contain_text("from 6:00 AM to 6:00 PM")
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="Use Notice").click()
    w.expect(page.locator("#notice-title")).to_have_value("Scheduled internet outage")
    w.expect(page.locator("#notice-body")).to_have_value(
        "On 13 December, internet service will be interrupted from 6:00 AM to 6:00 PM. "
        "Service will be restored after 6:00 PM. We apologize for the inconvenience.")
    require(not w.api(page, "/notices")["data"], "Using an AI draft must not publish or save it.")
    page.locator("#notice-title").fill("Internet outage on 13 December")
    page.get_by_role("button", name="Preview", exact=True).click()
    w.expect(page.get_by_role("dialog")).to_contain_text("Internet outage on 13 December")
    page.get_by_role("button", name="Close preview").click()

    page.get_by_role("button", name="Publish Notice", exact=True).click()
    require(not w.api(page, "/notices")["data"], "Dismissing publication must not save or publish the notice.")
    page.get_by_role("button", name="Save draft", exact=True).click()
    w.expect(page.locator("#notice-feedback")).to_have_text("Draft saved.")
    draft = w.api(page, "/notices")["data"][0]
    require(draft["ai_assisted"] and not draft["published_at"], "Saving an AI draft must not publish it.")
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="Approve and publish").click()
    w.expect(page.locator("#notice-feedback")).to_have_text("Notice published.")


def security(w):
    student = w.login("student")
    w.goto(student, "/complaints")
    draft = {"title": "Security fixture", "description": "Synthetic complaint.",
             "category": "other", "priority": "low"}
    denied = w.api(student, "/complaints", "POST", draft, csrf=False)
    require(denied["code"] == "CSRF_INVALID", "CSRF omission did not cause the expected rejection.")
    student.locator("#complaint-title").fill(draft["title"])
    student.locator("#complaint-description").fill(draft["description"])
    student.locator("#entry-category").select_option(draft["category"])
    student.locator("#entry-priority").select_option(draft["priority"])
    student.get_by_role("button", name="Submit complaint").click()
    w.expect(student.get_by_role("heading", name=draft["title"])).to_be_visible()
    owned = w.api(student, "/complaints")
    identity = next(record["id"] for record in owned["data"] if record["title"] == draft["title"])
    other = w.login("second")
    w.goto(other, "/complaints")
    require(w.api(other, f"/complaints/{identity}")["status"] == 404, "Another student could read the complaint.")
    foreign = w.login("other")
    w.goto(foreign, "/complaints")
    require(w.api(foreign, f"/complaints/{identity}")["status"] == 404, "A foreign warden could read the complaint.")
    require(w.api(foreign, f"/complaints/{identity}/status", "PATCH",
                  {"expected_status": "submitted", "status": "acknowledged"})["status"] == 404,
            "A foreign warden could update the complaint.")
    principal = w.login("principal")
    w.goto(principal, "/notices")
    denied = w.api(principal, "/notices", "POST", {"title": "Sample", "body": "Sample", "language": "en"})
    require(denied["status"] == 403 and denied["code"] == "ROLE_FORBIDDEN",
            "A read-only principal could create a notice.")


def register_account(w, page, role, identifier, email, *, department=None, password=None):
    password = password or w.password
    if role is not None:
        page.locator("#create-role").select_option(role)
    page.locator("#create-name").fill("Fictional Resident" if role is None else "Fictional Staff Member")
    page.locator("#create-identifier").fill(identifier)
    page.locator("#create-email").fill(email)
    if department:
        page.locator("#create-department").select_option(department)
    page.locator("#create-password").fill(password)
    page.locator("#create-confirmation").fill(password)
    page.get_by_role("button", name="Register account").click()
    w.expect(page.locator("#registration-feedback")).to_have_text("Account registered.")


def admin_creates_staff(w):
    page = w.login("admin")
    w.expect(page.get_by_role("heading", name="User accounts")).to_be_visible()
    page.locator("#management-hostel").select_option("OTHER-HOSTEL")
    page.get_by_role("button", name="Manage rooms").click()
    w.expect(page.get_by_role("heading", name="Room management")).to_be_visible()
    w.room(page, "G1", 1, "attached")
    page.get_by_role("link", name="Change hostel").click()
    page.get_by_role("link", name="User Management").click()
    register_account(w, page, "principal", "UI-PRINCIPAL", "principal@example.test")
    page.locator("#account-search").fill("PRINCIPAL@EXAMPLE.TEST")
    page.get_by_role("button", name="Search", exact=True).click()
    w.expect(page.locator("#account-list tr")).to_have_count(1)
    w.expect(page.locator("#account-list")).to_contain_text("UI-PRINCIPAL")


def warden_registers_student(w):
    page = w.login("warden")
    page.get_by_role("link", name="Add Student").click()
    register_account(w, page, None, "UI-RESIDENT", "resident@example.test", department="DEMO-DEPT")
    w.expect(page.locator("#create-role")).to_have_count(0)
    w.expect(page.get_by_text("Hostel DEMO-HOSTEL")).to_be_visible()
    w.goto(page, "/warden/rooms")
    page.locator("#student-usn").fill("UI-RESIDENT")
    page.locator("#find-student").click()
    w.expect(page.locator("#student-results")).to_contain_text("Fictional Resident")


def registered_student_login(w):
    page = w.login("warden")
    page.get_by_role("link", name="Add Student").click()
    register_account(w, page, None, "UI-RESIDENT", "resident@example.test", department="DEMO-DEPT")
    page = w.login("student", credentials=("usn", "RESIDENT@EXAMPLE.TEST", "student", w.password))
    w.expect(page.locator("#dashboard")).to_contain_text("Fictional Resident")
    w.expect(page.locator("#dashboard")).to_contain_text("You have no allocated room.")


def admin_resets_password_and_status(w):
    admin = w.login("admin")
    staff = w.login("principal")
    w.goto(admin, "/admin/users")
    admin.locator("#account-search").fill(ROLES["principal"][1])
    admin.get_by_role("button", name="Search", exact=True).click()
    admin.get_by_role("button", name=re.compile(ROLES["principal"][1])).click()
    updated = token_urlsafe(24)
    admin.get_by_role("button", name="Reset User Password").click()
    admin.locator("#reset-admin").fill(w.password)
    admin.locator("#reset-password").fill(updated)
    admin.locator("#reset-confirmation").fill(updated)
    admin.get_by_role("button", name="Reset password").click()
    w.expect(admin.locator("#edit-feedback")).to_contain_text("Previous sessions have been revoked.")
    w.goto(staff, "/home")
    staff.wait_for_url("**/login")
    admin.once("dialog", lambda dialog: dialog.accept())
    admin.get_by_role("button", name="Deactivate Account").click()
    w.expect(admin.locator("#edit-feedback")).to_have_text("Account updated.")
    staff.locator("#identifier-kind").select_option("staff_id")
    staff.locator("#identifier").fill(ROLES["principal"][1])
    staff.locator("#password").fill(updated)
    staff.get_by_role("button", name="Sign in").click()
    w.expect(staff.locator("#auth-feedback")).to_have_text("Invalid login credentials.")
    admin.once("dialog", lambda dialog: dialog.accept())
    admin.get_by_role("button", name="Activate Account", exact=True).click()
    w.expect(admin.locator("#edit-feedback")).to_have_text("Account updated.")
    staff.locator("#password").fill(updated)
    staff.get_by_role("button", name="Sign in").click()
    staff.wait_for_url("**/home")
    w.expect(staff.locator('#dashboard[data-role="principal"]')).to_be_visible()
    w.page = admin


def cross_device_payment(w):
    with w.sessions.begin() as db:
        db.add(FeeLedger(entry_kind="assessment", student_id=w.user_ids["student"], hostel_code="DEMO-HOSTEL",
                         amount_paise=8_000_000, academic_year_start=2026, assessed_room_type="attached"))
    laptop = w.login("student")
    w.goto(laptop, "/fees")
    laptop.get_by_role("button", name="Pay Hostel Fees").click()
    laptop.locator("#fee-amount").fill("20000")
    laptop.get_by_role("button", name="QR Scan & Pay").click()
    w.expect(laptop.locator("#checkout-qr")).to_be_visible()
    if getattr(w, "screenshots", None):
        capture(w, "payment-laptop-waiting", "passed", w.screenshots)
    target = decode_qr(laptop.locator("#checkout-qr"))
    require(bool(target and target.startswith(w.origin + "/pay/checkout/")), "QR did not decode to the local checkout.")
    laptop.reload()
    w.expect(laptop.get_by_role("heading", name="Waiting for payment")).to_be_visible()
    mobile_context = w.browser.new_context(viewport={"width": 320, "height": 568}, is_mobile=True, has_touch=True)
    w.exit_stack.callback(mobile_context.close)
    mobile = mobile_context.new_page()
    w.observe(mobile)
    w.page = mobile
    mobile.goto(target)
    w.expect(mobile.get_by_role("heading", name="Sign in")).to_be_visible()
    mobile.locator("#identifier").fill(ROLES["student"][1])
    mobile.locator("#password").fill(w.password)
    mobile.get_by_role("button", name="Sign in").click()
    mobile.wait_for_url(target)
    mobile.get_by_role("button", name="Pay Now").click()
    mobile.get_by_role("button", name="Authorize Demo Payment").click()
    reference = target.rsplit("/", 1)[-1]
    for page in (mobile, laptop):
        w.expect(page.get_by_role("heading", name="Payment Successful")).to_be_visible()
        w.expect(page.locator("#pay-result")).to_contain_text("₹60,000.00")
        w.expect(page.locator("#pay-result")).to_contain_text(reference)
    with mobile.expect_download() as download:
        mobile.get_by_role("link", name="Download Receipt").click()
    require(download.value.suggested_filename.endswith(".pdf"), "Receipt download is not a PDF.")
    mobile.reload()
    w.expect(mobile.get_by_role("heading", name="Payment Successful")).to_be_visible()
    with w.sessions() as db:
        paid = db.scalars(select(FeeLedger).where(FeeLedger.entry_kind == "payment")).one()
        require(paid.amount_paise == 2_000_000 and paid.simulation_ref == reference,
                "QR completion did not record exactly one ₹20,000 payment with the same reference.")
    warden = w.login("warden")
    w.goto(warden, "/fees")
    warden.locator("#fee-year").fill("2026")
    warden.get_by_role("button", name="Search", exact=True).click()
    w.expect(warden.locator("#fee-paid")).to_have_text("₹20,000.00")
    if getattr(w, "screenshots", None):
        w.page = mobile
        capture(w, "payment-mobile-success", "passed", w.screenshots)
    w.page = laptop


def responsive_shell(w):
    dimensions = ((320, 568), (375, 812), (390, 844), (430, 932), (768, 1024),
                  (1280, 800), (1440, 900), (1920, 1080))
    subpages = {"student": ("/attendance", "/fees", "/complaints", "/notices", "/account/password"),
                "warden": ("/warden/rooms", "/attendance", "/fees", "/complaints", "/notices", "/warden/visitors", "/warden/students/new"),
                "admin": ("/admin/users",), "hod": ("/attendance", "/notices"), "principal": ("/attendance", "/notices")}

    def check_layout(page, width, path):
        measured = page.evaluate("""() => ({
            width: document.documentElement.scrollWidth,
            viewport: document.documentElement.clientWidth,
            clipped: [...document.querySelectorAll('main button, main input, main select')].some(node => {
                const box = node.getBoundingClientRect();
                return box.width && !node.closest('.table-scroll') && getComputedStyle(node).visibility !== 'hidden'
                    && (box.left < -1 || box.right > document.documentElement.clientWidth + 1);
            }),
        })""")
        require(measured["width"] <= measured["viewport"] + 1, f"Horizontal overflow at {width} on {path}.")
        require(not measured["clipped"], f"Clipped form control at {width} on {path}.")

    for role in ("student", "warden", "hod", "principal", "admin"):
        page = w.login(role)
        for width, height in dimensions:
            page.set_viewport_size({"width": width, "height": height})
            check_layout(page, width, "/home")
            if width == 320 and getattr(w, "screenshots", None):
                capture(w, role + "-mobile-home", "passed", w.screenshots)
            if width <= 430:
                menu = page.get_by_role("button", name="Menu", exact=True)
                menu.click()
                w.expect(page.get_by_role("link", name="Dashboard", exact=True)).to_be_visible()
                menu.click()
        for path in subpages[role]:
            w.goto(page, path)
            for width, height in dimensions:
                page.set_viewport_size({"width": width, "height": height})
                check_layout(page, width, path)


CASES = {
    "authentication": authentication, "rooms": rooms, "room-name-search": rooms_name_search,
    "complaints": complaints, "visitors": visitors, "attendance": attendance,
    "fees": fees, "notices": notices, "notice-assistant": notice_assistant, "security": security, "dashboards": dashboards,
    "admin-creates-staff": admin_creates_staff, "warden-registers-student": warden_registers_student,
    "registered-student-login": registered_student_login, "admin-reset-and-status": admin_resets_password_and_status,
    "cross-device-payment": cross_device_payment, "responsive-shell": responsive_shell,
}


def capture(workflow, name, state, screenshots):
    if workflow.page is None:
        return None
    path = screenshots / f"{name}-{state}.png"
    page = workflow.page
    page.screenshot(path=path, mask=[page.locator(SCREENSHOT_MASK)], mask_color="#d6d1d6",
                    animations="disabled", timeout=5000)
    return path.relative_to(EVIDENCE).as_posix()


def update_report(report):
    counts = report["counts"]
    rows = ["# HostelSphere verification report", "",
            f"Latest automated browser run `{report['run_id']}` took {report['duration_seconds']:.2f}s. "
            f"Passed {counts['passed']}, failed {counts['failed']}, skipped {counts['skipped']}.", "",
            "| Case | Result | Failed operation | Evidence |", "| --- | --- | --- | --- |"]
    for name, item in report["cases"].items():
        image = item.get("screenshot")
        evidence = f"[Screenshot]({image})" if image else "—"
        rows.append(f"| {name} | {item['state']} | {item.get('operation') or '—'} | {evidence} |")
    if report.get("blocker"):
        rows.extend(["", f"Runner blocker `{report['blocker']}`."])
    regression = next((EVIDENCE / filename for filename in ("regression-uat.txt", "regression-admin.txt", "regression.txt")
                       if (EVIDENCE / filename).is_file()), EVIDENCE / "regression.txt")
    if regression.is_file():
        raw = regression.read_bytes()
        encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8"
        lines = raw.decode(encoding, errors="replace").splitlines()
        if lines and re.fullmatch(r"\d+ passed in \d+(?:\.\d+)?s(?: \([\d:]+\))?", lines[-1].strip()):
            rows.extend(["", f"Latest regression result from the linked output: `{lines[-1].strip()}`."])
    rows.extend(["", "The developer’s earlier run reported 9 TimeoutErrors in 78.84s. All screenshots showed signed-in dashboards. The shared helper expected `/home/{role}` although login opened `/home`.", "",
                 "The first corrected run confirmed authentication, then stopped on a Windows sharing violation during fixture cleanup. The harness now closes the Uvicorn server and its database pool before deleting the temporary database.", "",
                 "Attendance evidence covers QR rendering, rotation, simulated camera permission and synthetic camera scanning, and simulated geolocation. Physical camera scanning and device location accuracy remain unverified. Live AI verification is tracked separately.", "",
                 "- [Latest browser diagnostics](browser-results.json)",
                 "- [Developer timeout run and original screenshots](browser-results-developer-9-timeouts.json)",
                 "- [First corrected run and cleanup interruption](browser-results-cleanup-failure.json)",
                 "- [Earlier verification evidence](REPORT-previous-verification.md)",
                 f"- [Latest regression output]({regression.name})",
                 "- [Current Groq verification](live-groq.json)",
                 "- [Historical Gemini evidence](live-gemini.json)", ""])
    (EVIDENCE / "REPORT.md").write_text("\n".join(rows), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", choices=CASES)
    parser.add_argument("--channel", choices=("chrome", "msedge", "chromium"))
    config = parser.parse_args()
    cases = {key: {"state": "skipped"} for key in (config.case or CASES)}
    report = {"engine": "Chromium headless via Python Playwright", "cases": cases,
              "run_id": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:6],
              "location_method": "Playwright geolocation and a synthetic camera stream showing the real generated QR"}
    began = monotonic()
    try:
        from playwright.sync_api import Error, expect, sync_playwright

        report["playwright_version"] = version("playwright")
        screenshots = EVIDENCE / "screenshots" / report["run_id"]
        screenshots.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as driver:
            browser = driver.chromium.launch(headless=True, channel=config.channel)
            try:
                for key, result in cases.items():
                    start = monotonic()
                    with ExitStack() as stack:
                        options = {}
                        if key == "notice-assistant":
                            from functools import partial
                            from unittest.mock import patch

                            from app.services.ai_generation import AiGenerationService

                            stack.enter_context(patch("app.main.AiGenerationService",
                                                      partial(AiGenerationService, transport=outage_provider)))
                            options["key"] = "synthetic-browser-provider"
                        origin, fixture = stack.enter_context(isolated_server(**options))
                        report["temporary_db_revision"] = fixture[-1]
                        workflow = Workflow(browser, origin, fixture, stack, expect)
                        workflow.screenshots = screenshots
                        try:
                            CASES[key](workflow)
                            result["state"] = "passed"
                        except (AssertionError, Error) as error:
                            result.update({"state": "failed"} | diagnose(error, workflow))
                        finally:
                            result["duration_seconds"] = round(monotonic() - start, 2)
                            result["browser_errors"] = workflow.browser_errors
                            result["browser_timings"] = workflow.browser_timings
                            try:
                                result["screenshot"] = capture(workflow, key, result["state"], screenshots)
                            except Error:
                                result["screenshot"] = None
            finally:
                browser.close()
    except ImportError:
        report["blocker"] = "Python Playwright is not installed."
    except OSError as error:
        report["blocker"] = {"class": "environment", "error": type(error).__name__,
                             "winerror": getattr(error, "winerror", None)}
    except Exception as error:
        report["blocker"] = {"class": "runner setup", "error": type(error).__name__}
    finally:
        report["duration_seconds"] = round(monotonic() - began, 2)
        report["counts"] = {state: sum(item["state"] == state for item in cases.values())
                            for state in ("passed", "failed", "skipped")}
        write_report("browser-results.json", report)
        update_report(report)
        print("Browser report written. Check counts:", report["counts"])
    return 0 if all(item["state"] == "passed" for item in cases.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
