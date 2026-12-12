"""Render paired portal screenshots from disposable Chromium test data."""

from contextlib import ExitStack
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from app.models import FeeLedger
from testing.browser_workflows import Workflow
from testing.isolation import EVIDENCE, ROLES, isolated_server, write_report

VIEWPORTS = ((320, 568), (375, 812), (390, 844), (430, 932), (768, 1024),
             (1280, 800), (1440, 900), (1920, 1080))
PAGES = {
    "admin": {"dashboard": "/home", "accounts": "/admin/users", "password": "/account/password"},
    "warden": {"dashboard": "/home", "registration": "/warden/students/new", "rooms": "/warden/rooms",
               "attendance": "/attendance", "fees": "/fees", "complaints": "/complaints",
               "notices": "/notices", "visitors": "/warden/visitors"},
    "student": {"dashboard": "/home", "attendance": "/attendance", "fees": "/fees",
                "complaints": "/complaints", "notices": "/notices"},
    "hod": {"dashboard": "/home", "attendance": "/attendance", "notices": "/notices"},
    "principal": {"dashboard": "/home", "attendance": "/attendance", "notices": "/notices"},
}


def measure(page):
    return page.evaluate("""() => {
        const viewport = document.documentElement.clientWidth;
        const clipped = [...document.querySelectorAll('main button, main input, main select, main textarea')].some(node => {
            if (node.closest('.table-scroll') || getComputedStyle(node).visibility === 'hidden') return false;
            const box = node.getBoundingClientRect();
            return box.width && (box.left < -1 || box.right > viewport + 1);
        });
        return {overflow: document.documentElement.scrollWidth > viewport + 1, clipped};
    }""")


def record(workflow, page, label, folder):
    workflow.page = page
    measurements = []
    shots = []
    for width, height in VIEWPORTS:
        page.set_viewport_size({"width": width, "height": height})
        measurements.append({"width": width, "height": height, **measure(page)})
        if width in (390, 768, 1440):
            screenshot = folder / f"{label}-{width}-visual.png"
            page.screenshot(path=screenshot, animations="disabled")
            shots.append(screenshot.relative_to(EVIDENCE).as_posix())
    return {"measurements": measurements, "screenshots": shots}


def main():
    results = {}
    folder = Path(EVIDENCE) / "visual"
    folder.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        hostels = {"DEMO-HOSTEL": "ANUJ-BOYS", "OTHER-HOSTEL": "SHARADA-GIRLS"}
        profiles = {key: (kind, code, role, hostels.get(hostel), "CSE" if dept else None, person)
                    for key, (kind, code, role, hostel, dept, person) in ROLES.items()}
        origin, fixture = stack.enter_context(isolated_server(
            profiles=profiles, scope_codes=("ANUJ-BOYS,SHARADA-GIRLS", "CSE,CS-AI,CHEMICAL,MECHANICAL,CIVIL,EC,EE,BIOMEDICAL")))
        with fixture[2].begin() as db:
            db.add(FeeLedger(entry_kind="assessment", student_id=fixture[1]["student"], hostel_code="ANUJ-BOYS",
                             amount_paise=8_000_000, academic_year_start=2026, assessed_room_type="attached"))
        driver = stack.enter_context(sync_playwright())
        browser = driver.chromium.launch(headless=True)
        stack.callback(browser.close)
        workflow = Workflow(browser, origin, fixture, stack, expect)
        guest = browser.new_page()
        stack.callback(guest.close)
        workflow.observe(guest)
        guest.goto(origin + "/")
        expect(guest.get_by_role("heading", name="Sign in")).to_be_visible()
        results["sign-in"] = record(workflow, guest, "sign-in", folder)
        for role, pages in PAGES.items():
            page = workflow.login(role)
            if role == "student":
                student = page
            for label, path in pages.items():
                response = workflow.goto(page, path)
                assert response.ok, (role, label, response.status)
                expect(page.locator("main h1").first).to_be_visible()
                page.wait_for_load_state("networkidle", timeout=7000)
                key = f"{role}-{label}"
                results[key] = record(workflow, page, key, folder)
        workflow.goto(student, "/fees")
        student.get_by_role("button", name="Pay Hostel Fees").click()
        student.locator("#fee-amount").fill("20000")
        student.get_by_role("button", name="Pay using Demo UPI").click()
        expect(student.get_by_role("heading", name="Demo checkout")).to_be_visible()
        results["payment-checkout"] = record(workflow, student, "payment-checkout", folder)
        student.get_by_role("button", name="Pay Now").click()
        student.get_by_role("button", name="Authorize Demo Payment").click()
        expect(student.get_by_role("heading", name="Payment Successful")).to_be_visible()
        results["payment-confirmation"] = record(workflow, student, "payment-confirmation", folder)
        substantive_errors = [error for error in workflow.browser_errors
                              if error.get("event") in {"pageerror", "http"} or error.get("code") != "ERR_ABORTED"]
        write_report("portal-visual.json", {"pages": results, "browser_errors": substantive_errors,
                     "temporary_db_revision": fixture[-1]})
    issues = sum(size["overflow"] or size["clipped"] for item in results.values() for size in item["measurements"])
    print(f"{len(results)} pages, {len(results) * len(VIEWPORTS)} measurements, {issues} layout flags, "
          f"{len(substantive_errors)} browser errors")
    return int(bool(issues or substantive_errors))


if __name__ == "__main__":
    raise SystemExit(main())
