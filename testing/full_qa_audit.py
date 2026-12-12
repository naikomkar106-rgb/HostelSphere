"""Targeted audit of gaps in the standard HostelSphere browser and regression suites."""
from argparse import ArgumentParser
from contextlib import ExitStack
from datetime import timedelta
from getpass import GetPassWarning, getpass
import json
import os
import re
from pathlib import Path
from time import monotonic
from traceback import extract_tb
from warnings import catch_warnings, simplefilter

import httpx
from playwright.sync_api import Error, expect, sync_playwright
from sqlalchemy import func, select

from app.core.institution import DEPARTMENTS, HOSTELS
from app.models import FeeLedger, HostelActivity, UserAccount
from app.models.base import utc_now
from testing import browser_workflows as base
from testing.isolation import isolated_server

HOST = "https://hostelsphere-wixt.onrender.com"
OUTPUT = Path(os.environ.get("HOSTELSPHERE_TEST_EVIDENCE", "testing_evidence/final_qa")).resolve()
PROFILES = {
    "admin": ("admin", "QA-ADMIN", "admin", None, None, "Synthetic QA Administrator"),
    "warden": ("staff_id", "QA-WARDEN-A", "warden", "ANUJ-BOYS", None, "Synthetic QA Anuj"),
    "other": ("staff_id", "QA-WARDEN-B", "warden", "SHARADA-GIRLS", None, "Synthetic QA Sharada"),
    "student": ("usn", "QA-STUD-A", "student", "ANUJ-BOYS", "CS-AI", "Synthetic Alpha"),
    "second": ("usn", "QA-STUD-S", "student", "SHARADA-GIRLS", "CS-AI", "Synthetic Sharada Student"),
    "third": ("usn", "QA-STUD-C", "student", "ANUJ-BOYS", "CSE", "Synthetic CSE Student"),
    "hod": ("staff_id", "QA-HOD-A", "hod", None, "CS-AI", "Synthetic AI HOD"),
    "cse": ("staff_id", "QA-HOD-C", "hod", None, "CSE", "Synthetic CSE HOD"),
    "principal": ("staff_id", "QA-PRINCIPAL", "principal", None, None, "Synthetic QA Principal"),
}
CHECKS = []


def register(test_id, role, module, title, *, issue=False):
    def add(function):
        CHECKS.append((test_id, role, module, title, function, issue))
        return function
    return add


def login(w, actor, *, email=False):
    kind, identifier, role, *_ = PROFILES[actor]
    return w.login(actor, credentials=(kind, actor + "@qa.example.test" if email else identifier, role, w.password))


def prepare(w):
    with w.sessions.begin() as db:
        for name, identity in w.user_ids.items():
            db.get(UserAccount, identity).email = name + "@qa.example.test"


for actor in ("admin", "warden", "student", "hod", "principal"):
    def account_case(w, actor=actor):
        prepare(w)
        page = login(w, actor, email=True)
        cookie = next(cookie for cookie in page.context.cookies() if cookie["name"] == "hostelsphere_session")
        base.require(cookie["httpOnly"] and cookie["expires"] > 0, "Expected a persistent HttpOnly session cookie.")
        page.reload()
        expect(page.locator("#dashboard")).to_be_visible()
        recreated = w.browser.new_context(storage_state=page.context.storage_state())
        w.exit_stack.callback(recreated.close)
        reopened = recreated.new_page()
        w.observe(reopened)
        w.goto(reopened, "/home")
        expect(reopened.locator(f'#dashboard[data-role="{actor}"]')).to_be_visible()
    register("EMAIL-" + actor.upper(), actor, "Authentication", "Email sign-in, refresh, session context recreation")(account_case)


@register("PUBLIC-LAYOUT", "shared", "Landing and login", "Keyboard focus and eight width bounds on public views", issue=True)
def public_layout(w):
    context = w.browser.new_context()
    w.exit_stack.callback(context.close)
    page = context.new_page()
    w.observe(page)
    w.goto(page, "/")
    expect(page.get_by_role("heading", name="Sign in")).to_be_visible()
    for width, height in ((320,568),(375,812),(390,844),(430,932),(768,1024),(1280,800),(1440,900),(1920,1080)):
        page.set_viewport_size({"width":width,"height":height})
        base.require(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Login page has horizontal overflow.")
    page.keyboard.press("Tab")
    focus = page.evaluate("document.activeElement.id")
    base.require(focus == "identifier-kind", "Role selector should receive first keyboard focus.")
    for name, width, height in (("login-mobile",320,568),("login-tablet",768,1024),("login-desktop",1440,900)):
        page.set_viewport_size({"width":width,"height":height})
        base.capture(w, name, "review", w.screenshots)


@register("HOSTEL-MATRIX", "warden", "Rooms and registration", "Canonical labels, eight departments, 144 independent room positions")
def hostels(w):
    for actor in ("warden", "other"):
        page = login(w, actor)
        code = PROFILES[actor][3]
        expect(page.locator("#dashboard")).to_contain_text(HOSTELS[code])
        w.goto(page, "/warden/rooms")
        expect(page.locator("[data-position]")).to_have_count(72)
        for prefix in ("G","F","S","T"):
            expect(page.locator(f'[data-position^="{prefix}"]')).to_have_count(18)
        w.room(page, "G1", 2, "attached")
        expect(page.locator('[data-stat="configured"]')).to_have_text("1")
        w.goto(page, "/warden/students/new")
        actual = page.locator("#create-department option").evaluate_all(
            "options => Object.fromEntries(options.filter(o => o.value).map(o => [o.value, o.textContent.trim()]))"
        )
        base.require(actual == DEPARTMENTS, "Registration options differ from the canonical department labels.")


@register("HOD-SCOPE", "hod", "Daily attendance", "CSE isolation, CS-AI across both hostels, and read-only APIs")
def hod(w):
    now = utc_now()
    with w.sessions.begin() as db:
        for warden, student in (("warden","student"),("other","second")):
            hostel = PROFILES[warden][3]
            session = HostelActivity(kind="session", hostel_code=hostel, actor_id=w.user_ids[warden],
                                     opened_at=now - timedelta(minutes=12), closes_at=now - timedelta(minutes=2),
                                     qr_expiry_seconds=60, geofence_radius_m=100)
            db.add(session)
            db.flush()
            db.add(HostelActivity(kind="attendance", student_id=w.user_ids[student], actor_id=w.user_ids[student],
                                  hostel_code=hostel, session_id=session.id, method="qr_gps",
                                  recorded_at=now - timedelta(minutes=5)))
    for actor, expected in (("hod", {"QA-STUD-A","QA-STUD-S"}), ("cse", {"QA-STUD-C"})):
        page = login(w, actor)
        w.goto(page, "/attendance")
        expect(page.locator("#daily-summary")).to_contain_text(PROFILES[actor][4])
        data = w.api(page, "/attendance/daily")["data"]
        base.require({row["usn"] for row in data["students"]} == expected and data["total"] == len(expected),
                     "Department roster leaked or miscounted records.")
        base.require(data["present"] == (2 if actor == "hod" else 0), "Consolidated present count is wrong.")
        assert_readonly(w, page)


def assert_readonly(w, page):
    for path, method, data in (
        ("/academic-year","PUT",{"academic_year_start":2027}),
        ("/rooms","POST",{"room_number":"G2","capacity":2,"room_type":"attached"}),
        ("/attendance/sessions","POST",{"duration_minutes":20,"latitude":0,"longitude":0}),
        ("/fee-assessments","POST",{"student_id":1,"academic_year_start":2027}),
        ("/notices","POST",{"title":"QA notice","body":"Synthetic","language":"en"}),
        ("/accounts","POST",{"role":"student","identifier":"QA-SPARE","full_name":"Sample","email":"spare@qa.example.test",
                             "password":"synthetic-test-only","confirmation":"synthetic-test-only"}),
    ):
        base.require(w.api(page, path, method, data)["status"] == 403, "Read-only write policy failed at " + path)


@register("PRINCIPAL-SCOPE", "principal", "Authorization", "Both hostels, campus aggregates and read-only APIs")
def principal(w):
    page = login(w, "principal")
    data = w.api(page, "/dashboard")["data"]
    base.require({row["hostel_code"] for row in data["occupancy"]} == set(HOSTELS), "Campus hostel scope is incomplete.")
    base.require(w.api(page, "/attendance/daily")["data"]["students"] == [], "Principal returned individual attendance data.")
    assert_readonly(w, page)


@register("ADMIN-SEARCH", "admin", "User management", "Instant matching, ranking, debounce, empty and network states")
def admin_search(w):
    prepare(w)
    page = login(w, "admin")
    w.goto(page, "/admin/users")
    expect(page.locator("#account-list tr")).to_have_count(len(PROFILES))
    requests = []
    page.on("request", lambda request: requests.append(request) if "/api/v1/accounts" in request.url else None)
    field = page.locator("#account-search")
    field.press_sequentially("qA-sTuD-a", delay=15)
    expect(page.locator("#account-list tr")).to_have_count(1)
    expect(page.locator("#account-list tr").first).to_contain_text("QA-STUD-A")
    base.require(len(requests) == 1, "Typing the query created multiple search requests.")
    for term, text in (("Alpha","QA-STUD-A"),("student@qa.example.test","QA-STUD-A"),("qa-hod-c","QA-HOD-C"),
                       ("Sharada Girls Hostel","QA-WARDEN-B"),("CS-AI","QA-HOD-A"),("principal","QA-PRINCIPAL")):
        field.fill(term)
        expect(page.locator("#account-list")).to_contain_text(text)
    field.fill("unmatched-qa-value")
    expect(page.locator("#listing-feedback")).to_contain_text("No accounts match")
    page.route("**/api/v1/accounts?*", lambda route: route.abort())
    field.fill("synthetic")
    expect(page.locator("#listing-feedback")).to_contain_text("Failed to fetch")
    page.unroute("**/api/v1/accounts?*")
    field.fill("Alpha")
    expect(page.locator("#account-list tr")).to_have_count(1)


@register("ADMIN-CANCEL", "admin", "User management", "Cancel discards unsaved profile edits when reopening", issue=True)
def admin_cancel(w):
    prepare(w)
    page = login(w, "admin")
    page.set_viewport_size({"width":390,"height":844})
    w.goto(page, "/admin/users")
    page.locator("#account-list button").filter(has_text="QA-STUD-A").click()
    dialog = page.locator("#edit-dialog")

    expected = {"#edit-name": "Synthetic Alpha", "#edit-identifier": "QA-STUD-A",
                "#edit-email": "student@qa.example.test", "#edit-role": "student",
                "#edit-hostel": "ANUJ-BOYS", "#edit-department": "CS-AI"}

    def open_edit():
        page.get_by_role("button", name="Edit Account", exact=True).click()
        expect(dialog).to_be_visible()

    open_edit()
    for action in ("Cancel", "Escape", "Close edit account"):
        for selector, value in (("#edit-name","Unsaved QA name"),("#edit-identifier","UNSAVED-ID"),
                                ("#edit-email","unsaved@qa.example.test")):
            page.locator(selector).fill(value)
        page.locator("#edit-department").select_option("MECHANICAL")
        page.locator("#edit-hostel").select_option("SHARADA-GIRLS")
        page.locator("#edit-role").select_option("warden")
        if action == "Escape":
            page.keyboard.press("Escape")
        else:
            dialog.get_by_role("button", name=action, exact=True).click()
        expect(dialog).not_to_be_visible()
        with w.sessions() as db:
            row = db.get(UserAccount, w.user_ids["student"])
            base.require((row.full_name,row.usn,row.email,row.role,row.hostel_code,row.department_code) ==
                         tuple(expected.values()), "Closing the edit dialog wrote unsaved data.")
        open_edit()
        for selector, value in expected.items():
            expect(page.locator(selector)).to_have_value(value)
    page.keyboard.press("Escape")
    with w.sessions.begin() as db:
        db.get(UserAccount,w.user_ids["student"]).full_name = "Persisted name from another session"
    open_edit()
    expect(page.locator("#edit-name")).to_have_value("Persisted name from another session")
    page.locator("#edit-name").fill("QA name saved explicitly")
    dialog.get_by_role("button", name="Save Changes", exact=True).click()
    expect(page.locator("#edit-feedback")).to_have_text("Account updated.")
    with w.sessions() as db:
        base.require(db.get(UserAccount,w.user_ids["student"]).full_name == "QA name saved explicitly", "Save was not persisted.")
    open_edit()
    expect(page.locator("#edit-name")).to_have_value("QA name saved explicitly")
    page.keyboard.press("Escape")
    page.locator("#account-list button").filter(has_text="QA-STUD-S").click()
    open_edit()
    expect(page.locator("#edit-name")).to_have_value("Synthetic Sharada Student")
    expect(page.locator("#edit-identifier")).to_have_value("QA-STUD-S")
    expect(page.locator("#edit-email")).to_have_value("second@qa.example.test")


@register("PAY-RECEIPT", "student", "Payment", "Receipt content, ledger invariance, ownership and Warden collection")
def receipt(w):
    with w.sessions.begin() as db:
        person = db.get(UserAccount, w.user_ids["student"])
        person.full_name = "परीक्षा विद्यार्थी"
        assessment = FeeLedger(entry_kind="assessment", student_id=person.id, hostel_code="ANUJ-BOYS",
                               amount_paise=8_000_000, academic_year_start=2026, assessed_room_type="attached")
        db.add(assessment)
        db.flush()
        assessment_id = assessment.id
    student = login(w, "student")
    path = f"/fee-assessments/{assessment_id}/orders"
    order = w.api(student, path, "POST", {"method":"qr","amount_paise":2_000_000})["data"]
    ref = order["reference"]
    other = login(w, "second")
    base.require(w.api(other, "/payment-orders/" + ref)["status"] == 404, "Another student opened the order.")
    action = "/payment-orders/" + ref + "/actions"
    base.require(w.api(student, action, "POST", {"action":"authorize"}, csrf=False)["status"] == 403,
                 "Authorization accepted without CSRF.")
    paid = w.api(student, action, "POST", {"action":"authorize"})["data"]
    replay = w.api(student, action, "POST", {"action":"authorize"})["data"]
    base.require(paid["payment_id"] == replay["payment_id"] and paid["balance_paise"] == 6_000_000, "Payment replay changed ledger.")
    download = w.origin + f"/api/v1/payment-receipts/{paid['payment_id']}"
    pdf = student.request.get(download)
    base.require(pdf.ok and pdf.headers["content-type"] == "application/pdf" and pdf.body().startswith(b"%PDF-"), "Receipt is not a PDF.")
    base.require(other.request.get(download).status == 404, "Another student could download the receipt.")
    base.require(student.request.get(download).body() == pdf.body(), "Repeated download changed receipt bytes.")
    marked = re.findall(rb"/ActualText <([0-9a-f]+)>", pdf.body())
    accessible = [bytes.fromhex(value.decode()).decode("utf-16") for value in marked]
    base.require(b"/NotoSansDevanagari-Regular" in pdf.body() and b"/FontFile2" in pdf.body()
                 and b"<0000> Tj" not in pdf.body(), "Receipt did not embed the shaped Devanagari glyphs.")
    for fragment in (ref, "QA-STUD-A", "Anuj Boys Hostel", "2026–2027", "20,000.00", "60,000.00", "SIMULATED PAYMENT"):
        base.require(any(fragment in line for line in accessible), "A required receipt field is missing.")
    base.require(any(re.search(r"[0-9]{2}:[0-9]{2} [AP]M", line) for line in accessible), "Receipt needs an AM/PM time.")
    warden = login(w, "warden")
    roster = warden.request.get(w.origin + "/api/v1/fee-assessments?roster=true&academic_year_start=2026").json()
    base.require(roster["summary"]["paid_paise"] == 2_000_000, "Warden collection did not reflect the payment.")
    with w.sessions() as db:
        count = db.scalar(select(func.count()).select_from(FeeLedger).where(FeeLedger.entry_kind == "payment"))
    base.require(count == 1, "Receipt or replay affected the ledger.")
    base.require(any("परीक्षा विद्यार्थी" in line for line in accessible), "Receipt lost the original Devanagari name.")
    w.extra = {"pdf_accessible_original": True, "embedded_devanagari": True}


@register("PAY-RECOVERY", "student", "Payment", "Failure, cancellation, expiry and polling after transient network loss")
def pay_recovery(w):
    with w.sessions.begin() as db:
        fee = FeeLedger(entry_kind="assessment", student_id=w.user_ids["student"], hostel_code="ANUJ-BOYS",
                        amount_paise=8_000_000, academic_year_start=2026, assessed_room_type="attached")
        db.add(fee)
        db.flush()
        fee_id = fee.id
    page = login(w, "student")
    endpoint = f"/fee-assessments/{fee_id}/orders"
    def order(method="demo_upi"):
        return w.api(page, endpoint, "POST", {"method":method,"amount_paise":100_000})["data"]
    first = order()
    w.goto(page, first["checkout_path"])
    page.get_by_role("button", name="Pay Now").click()
    page.get_by_text("Sandbox test controls", exact=True).click()
    page.get_by_role("button", name="Simulate a failed payment").click()
    expect(page.get_by_role("heading", name="Payment Failed")).to_be_visible()
    page.get_by_role("link", name="Retry Payment").click()
    second = order("qr")
    w.goto(page, second["qr_path"])
    expect(page.get_by_role("heading", name="Waiting for payment")).to_be_visible()
    page.context.set_offline(True)
    try:
        expect(page.locator("#pay-feedback")).to_contain_text("Checking again", timeout=6500)
    finally:
        page.context.set_offline(False)
    expect(page.locator("#pay-feedback")).to_have_text("", timeout=6500)
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="Cancel payment").click()
    expect(page.get_by_role("heading", name="Payment Cancelled")).to_be_visible()
    w.goto(page, "/fees")
    third = order()
    from app.models import PaymentOrder
    with w.sessions.begin() as db:
        expired = db.scalar(select(PaymentOrder).where(PaymentOrder.reference == third["reference"]))
        expired.created_at = utc_now() - timedelta(minutes=15)
        expired.expires_at = utc_now() - timedelta(seconds=1)
    w.goto(page, third["checkout_path"])
    expect(page.get_by_role("heading", name="Payment Expired")).to_be_visible()
    with w.sessions() as db:
        base.require(db.scalar(select(func.count()).select_from(FeeLedger).where(FeeLedger.entry_kind == "payment")) == 0,
                     "A failed, cancelled or expired order changed the ledger.")


@register("ADMIN-INPUT", "admin", "Search and mobile user detail", "Exact-match ranking, literal query, escaped names, long inputs and rejected external redirect")
def admin_input(w):
    with w.sessions.begin() as db:
        alias = db.get(UserAccount, w.user_ids["third"])
        alias.full_name = "QA alias QA-STUD-A <b>synthetic</b> " + "LongName" * 9
        alias.email = ("x" * 60) + "@example.test"
    public = w.browser.new_context()
    w.exit_stack.callback(public.close)
    login_page = public.new_page()
    w.goto(login_page, "/login?next=https://example.test/qa")
    expect(login_page.locator("#login-form")).to_have_attribute("data-next", "/home")
    page = login(w, "admin")
    page.set_viewport_size({"width":320,"height":568})
    w.goto(page, "/admin/users")
    field = page.locator("#account-search")
    field.fill("qa-stud-a")
    expect(page.locator("#account-list tr")).to_have_count(2)
    expect(page.locator("#account-list tr").first).to_contain_text("Synthetic Alpha")
    alias_button = page.locator("#account-list button").filter(has_text="<b>synthetic</b>")
    expect(alias_button).to_have_count(1)
    expect(alias_button.locator("b")).to_have_count(0)
    alias_button.click()
    page.get_by_role("button", name="Edit Account", exact=True).click()
    rect = page.locator("#edit-dialog").bounding_box()
    base.require(rect and rect["x"] >= 0 and rect["x"] + rect["width"] <= 321, "Long values pushed the edit dialog beyond mobile viewport.")
    page.keyboard.press("Escape")
    field.fill("%_")
    expect(page.locator("#listing-feedback")).to_contain_text("No accounts match")


@register("PRIORITY-VISUAL", "shared", "Responsive operator forms", "Mobile Warden forms and personal password, with mobile and tablet snapshots")
def priority_visual(w):
    warden = login(w, "warden")
    for name, path, heading, width, height in (
        ("warden-notice-mobile", "/notices", "Notices", 390, 844),
        ("warden-attendance-tablet", "/attendance", "Attendance", 768, 1024),
        ("warden-fees-mobile", "/fees", "Hostel fees", 390, 844),
    ):
        warden.set_viewport_size({"width":width,"height":height})
        w.goto(warden,path)
        expect(warden.get_by_role("heading", name=heading, exact=True)).to_be_visible()
        base.require(warden.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),
                     "Operational form overflows the viewport.")
        base.capture(w,name,"review",w.screenshots)
    student = login(w,"student")
    student.set_viewport_size({"width":390,"height":844})
    w.goto(student,"/account/password")
    expect(student.get_by_role("heading", name="Change password")).to_be_visible()
    for selector in ("#current-password","#self-password","#self-confirmation"):
        field = student.locator(selector)
        expect(field).to_be_visible()
        base.require(field.bounding_box()["height"] >= 44,"Password control is shorter than the intended touch target.")
    base.capture(w,"personal-password-mobile","review",w.screenshots)


@register("WARDEN-QUICK-ACTIONS", "warden", "Responsive", "Equal action heights and touch targets at six widths")
def quick_actions(w):
    page = login(w, "warden")
    nav = page.get_by_role("navigation", name="Quick actions")
    expect(nav.get_by_role("link")).to_have_count(7)
    for width, height in ((320,568),(375,812),(390,844),(430,932),(768,1024),(1440,900)):
        page.set_viewport_size({"width":width,"height":height})
        result = nav.evaluate("""node => ({
            viewport: document.documentElement.clientWidth,
            overflow: document.documentElement.scrollWidth,
            links: [...node.querySelectorAll('a')].map(link => {
                const r = link.getBoundingClientRect();
                const icon = link.querySelector('svg')?.getBoundingClientRect();
                return {height:r.height,width:r.width,left:r.left,right:r.right,
                    iconAligned: !icon || Math.abs((icon.top+icon.bottom-r.top-r.bottom)/2) <= 1};
            })
        })""")
        heights = [link["height"] for link in result["links"]]
        base.require(max(heights) - min(heights) <= 1, f"Action heights vary at {width} px.")
        base.require(result["overflow"] <= result["viewport"] + 1, f"Page overflows at {width} px.")
        base.require(all(link["height"] >= 44 and link["width"] >= 44 and link["left"] >= 0
                         and link["right"] <= result["viewport"] + 1 and link["iconAligned"]
                         for link in result["links"]), f"Touch targets or layout fail at {width} px.")
        if width in {320, 1440}:
            nav.scroll_into_view_if_needed()
            base.capture(w,"quick-actions-" + str(width),"verified",w.screenshots)


def local(selected=None):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    base.EVIDENCE = OUTPUT
    results = []
    with sync_playwright() as driver:
        browser = driver.chromium.launch(headless=True)
        for test_id, role, module, title, check, issue in CHECKS:
            if selected and test_id not in selected:
                continue
            started = monotonic()
            result = {"id":test_id,"role":role,"module":module,"case":title,"status":"PASS"}
            with ExitStack() as stack:
                origin, fixture = stack.enter_context(isolated_server(
                    profiles=PROFILES,scope_codes=(",".join(HOSTELS),",".join(DEPARTMENTS)),
                ))
                workflow = base.Workflow(browser, origin, fixture, stack, expect)
                workflow.screenshots = OUTPUT / "screenshots" / "targeted"
                workflow.screenshots.mkdir(parents=True, exist_ok=True)
                try:
                    check(workflow)
                except (AssertionError, Error, KeyError, TypeError) as error:
                    result.update(status="UI ISSUE" if issue and isinstance(error, AssertionError) else "FAIL",
                                  diagnostic=base.diagnose(error, workflow))
                    frame = next((frame for frame in reversed(extract_tb(error.__traceback__))
                                  if Path(frame.filename).name == Path(__file__).name), None)
                    if frame:
                        result["source"] = f"{frame.name}:{frame.lineno}"
                    if workflow.page:
                        result["viewport"] = workflow.page.viewport_size
                        try:
                            result["screenshot"] = base.capture(workflow,test_id.lower(),"observed",workflow.screenshots)
                        except Error:
                            pass
                result["extra"] = getattr(workflow, "extra", {})
                result["browser_errors"] = workflow.browser_errors
                result["timings"] = workflow.browser_timings
            result["seconds"] = round(monotonic() - started, 2)
            results.append(result)
        browser.close()
    destination = OUTPUT / ("targeted-" + "-".join(selected).lower() + ".json" if selected else "targeted.json")
    destination.write_text(json.dumps(results,indent=2),encoding="utf-8")
    for result in results:
        print(result["id"],result["status"])
    return int(any(item["status"] == "FAIL" for item in results))


def hosted(synthetic=False):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {"origin":HOST,"public":[]}
    with httpx.Client(base_url=HOST, timeout=12, follow_redirects=False, trust_env=False) as client:
        for path in ("/healthz","/","/login","/openapi.json"):
            started = monotonic()
            try:
                response = client.get(path)
                item = {"path":path,"status":response.status_code,"ms":round(1000*(monotonic()-started))}
                if path == "/openapi.json" and response.status_code == 200:
                    paths = response.json()["paths"]
                    item["operations"] = sum(len(operations) for operations in paths.values())
                    item["uat_routes"] = "/api/v1/payment-orders/{reference}" in paths and "/api/v1/attendance/daily" in paths
                report["public"].append(item)
            except (httpx.HTTPError, ValueError, KeyError) as error:
                report["public"].append({"path":path,"blocked":type(error).__name__})
                if isinstance(error, httpx.TransportError):
                    break
        if synthetic and any(item.get("uat_routes") and item.get("operations")==51 for item in report["public"]):
            with catch_warnings():
                simplefilter("error",GetPassWarning)
                confirmation = input("Type APPROVED SYNTHETIC READ ONLY to continue: ")
                if confirmation != "APPROVED SYNTHETIC READ ONLY":
                    return 1
                kind = input("Account type (admin/staff_id/usn): ")
                identifier = getpass("Synthetic sign-in identifier: ")
                password = getpass("Synthetic password: ")
            outcome = client.post("/api/v1/auth/token",headers={"Origin":HOST},
                                  json={"identifier_kind":kind,"identifier":identifier,"password":password})
            report["synthetic"] = {"sign_in":outcome.status_code}
            if outcome.status_code == 200:
                secure_cookies = [cookie for cookie in client.cookies.jar if cookie.name == "hostelsphere_session"]
                report["synthetic"].update(
                    secure_cookie=bool(secure_cookies and secure_cookies[0].secure),
                    http_only="httponly" in outcome.headers.get("set-cookie","").lower(),
                    dashboard=client.get("/api/v1/dashboard").status_code,
                )
    (OUTPUT / "hosted-public.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("Hosted read-only result saved.")
    return int(any("blocked" in item for item in report["public"]))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--hosted",action="store_true")
    parser.add_argument("--synthetic-readonly",action="store_true")
    parser.add_argument("--case", action="append", choices=[entry[0] for entry in CHECKS])
    args = parser.parse_args()
    raise SystemExit(hosted(args.synthetic_readonly) if args.hosted else local(args.case))
