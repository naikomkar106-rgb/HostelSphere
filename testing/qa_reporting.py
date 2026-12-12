"""Assemble the QA evidence index and machine-readable release summary."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from xml.etree import ElementTree

from testing.full_qa_audit import OUTPUT

FIELDS = ("Test ID", "Role", "Module", "Test Case", "Environment", "Viewport",
          "Expected Result", "Actual Result", "Status", "Severity", "Evidence")
STATUSES = ("PASS", "FAIL", "UI ISSUE", "PARTIAL", "BLOCKED", "NOT TESTED")
SHARED = "Cross-role / shared"
ROLE_NAMES = {"admin":"Administrator", "warden":"Warden", "student":"Student", "hod":"HOD",
              "principal":"Principal", "shared":SHARED}
MODULES = {
    "authentication": (SHARED, "Authentication"), "rooms": ("Warden","Rooms"),
    "room-name-search": ("Warden","Rooms"), "complaints": (SHARED,"Complaints"),
    "visitors": ("Warden","Visitors"), "attendance": (SHARED,"Attendance"),
    "fees": (SHARED,"Fees"), "notices": (SHARED,"Notices"), "security": (SHARED,"Authorization"),
    "dashboards": (SHARED,"Dashboards"), "admin-creates-staff": ("Administrator","User management"),
    "warden-registers-student": ("Warden","Registration"), "registered-student-login": ("Student","Authentication"),
    "admin-reset-and-status": ("Administrator","User management"), "cross-device-payment": ("Student","Payment"),
    "responsive-shell": (SHARED,"Responsive layout"),
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def assemble(folder=OUTPUT):
    work = []
    def row(key, role, module, title, environment, expected, actual, status, evidence,
            *, viewport="", severity=""):
        work.append(dict(zip(FIELDS,(key,role,module,title,environment,viewport,expected,actual,status,severity,evidence))))

    regression_xml = ElementTree.parse(folder / "regression.xml")
    for index, case in enumerate(regression_xml.iter("testcase"), start=1):
        failed = case.find("failure") is not None or case.find("error") is not None
        status = "FAIL" if failed else "NOT TESTED" if case.find("skipped") is not None else "PASS"
        module = case.get("classname","").rsplit(".",1)[-1]
        row(f"REG-{index:03}",SHARED,module,case.get("name",""),"Isolated pytest/SQLite",
            "All assertions hold",status,status,"regression.xml")
    regression = Counter(item["Status"] for item in work)

    baseline = read(folder/"browser-results.json")
    cross = read(folder/"cross-confirm/browser-results.json")
    all_browser = list(baseline["cases"].values()) + list(cross["cases"].values())
    for prefix, report, root in (("WEB",baseline,""),("RECHECK",cross,"cross-confirm/")):
        for name, case in report["cases"].items():
            status = {"passed":"PASS","failed":"FAIL","skipped":"NOT TESTED"}[case["state"]]
            role, module = MODULES[name]
            row(prefix+"-"+name.upper(),role,module,name.replace("-"," "),"Local Chromium / isolated SQLite",
                "Browser workflow completes with its assertions",case.get("operation") or status,status,
                root+(case.get("screenshot") or "browser-results.json"),
                viewport="Eight requested viewports" if name=="responsive-shell" else
                "Laptop + 320 × 568" if name=="cross-device-payment" else "")
    targeted = []
    for file in (folder/"targeted.json", *sorted(folder.glob("targeted-*.json"))):
        for check in read(file):
            targeted.append(check)
            size = check.get("viewport")
            extra = check.get("extra", {})
            detail = ("Edited name remained on reopen" if check["id"]=="ADMIN-CANCEL" and check["status"]=="UI ISSUE"
                      else check.get("source") or check["status"])
            row(check["id"],ROLE_NAMES[check["role"]],check["module"],check["case"],"Local Chromium / canonical fixture",
                "Workflow meets the stated case",detail,check["status"],check.get("screenshot") or file.name,
                viewport=f"{size['width']} × {size['height']}" if size else "",
                severity="P2" if check["id"]=="ADMIN-CANCEL" and check["status"]=="UI ISSUE" else "")
            if check["id"]=="PAY-RECEIPT" and extra.get("pdf_visual_replacement"):
                row("QA-002","Student","Receipt rendering","Visible non-Latin name","Isolated PDF content inspection",
                    "Stored spelling is visible","Question marks in visual operators; spelling in accessible text",
                    "UI ISSUE",file.name,severity="P2")

    row("QA-003","Warden","Dashboard UI","Mobile quick-action alignment","Local screenshot inspection",
        "Adjacent actions align","One wraps and the other is bottom-aligned","UI ISSUE",
        f"screenshots/{baseline['run_id']}/warden-mobile-home-passed.png",viewport="320 × 568",severity="P3")

    audit = read(folder/"security-audit.json")
    bandit = audit["bandit"]
    checks = [
        ("BANDIT","Bandit", bandit["state"]=="completed" and not bandit.get("findings"),
         f"{bandit.get('files_scanned')} files, {bandit.get('lines_scanned')} lines, {len(bandit.get('findings',[]))} findings"),
        ("DEPS","Dependency integrity", audit["dependencies"]["pip_check_exit_code"]==0
         and not audit["dependencies"]["declared_dependency_mismatches"],"pip check and declared ranges"),
        ("SECRETS","Secret scan",not audit["secret_scan"]["findings"]
         and audit["secret_scan"]["dotenv_and_example_ignore_rules_verified"],f"{audit['secret_scan']['files_scanned']} files; ignore rules checked"),
    ]
    for key,title,passed,actual in checks:
        row(key,SHARED,"Security",title,"Local workspace","No relevant findings or mismatch",actual,
            "PASS" if passed else "FAIL","security-audit.json")
    groq = read(folder/"live-groq.json")
    for name, case in groq["checks"].items():
        status = {"passed":"PASS","failed":"FAIL","blocked":"BLOCKED","skipped":"NOT TESTED"}[case["state"]]
        row("AI-"+name.upper(),SHARED,"Groq",name.replace("_"," "),"Local fallback or attempted provider",
            "Provider or manual path completes",case.get("detail") or case.get("code") or case.get("mode") or status,
            status,"live-groq.json")

    for key,title,actual in (
        ("REMOTE","Final release on remote main","Latest remote commit is compatibility-only 06151fd"),
        ("RENDER","Public Render health and current OpenAPI","HTTPS connection failed in this environment"),
        ("DATABASE","Production revision, table count and scope map","No explicitly authorized private production QA URL"),
        ("LATENCY","Hosted warm and cold-start comparison","No response to measure"),
    ):
        row("DEP-"+key,SHARED,"Deployment",title,"Hosted","Ready and independently verified",actual,"BLOCKED","preflight.json")
    for role in ROLE_NAMES.values():
        if role != SHARED:
            row("HOST-"+role.upper(),role,"Hosted role UAT","Authorized read-only account workflow","Hosted",
                "Final release and approved synthetic account","Release prerequisite unavailable","BLOCKED","preflight.json")
    gaps = [
        ("PHYSICAL-QR","Student","Attendance","Physical phone camera and real GPS"),
        ("PG-CONTENTION",SHARED,"Database","Concurrent payments on a disposable PostgreSQL database"),
        ("SCREEN-READER",SHARED,"Accessibility","Assistive technology and formal contrast review"),
        ("ROTATION",SHARED,"Security","Evidence that previously exposed hosted secrets were rotated"),
        ("HOSTED-WRITES",SHARED,"Hosted UAT","Synthetic hosted write workflow with separate approval"),
    ]
    for key,role,module,title in gaps:
        row(key,role,module,title,"Separate environment","Explicit evidence","Outside the verified run",
            "NOT TESTED","FINAL_QA_REPORT.md")
    row("LOCAL-PERF",SHARED,"Performance","Representative measurements","Local loopback",
        "Representative timing evidence","Captured request times; no production or load benchmark",
        "PARTIAL","browser-results.json")

    with (folder/"TEST_RESULTS.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(work)
    by_role = defaultdict(Counter)
    for entry in work:
        by_role[entry["Role"]][entry["Status"]] += 1
    cases = all_browser + targeted
    browser_events = Counter(e["event"] for case in cases for e in case.get("browser_errors",[]))
    timing_rows = [t for case in cases for t in case.get("timings",case.get("browser_timings",[]))]
    timing_paths = ("/","/login","/home","/api/v1/dashboard","/api/v1/accounts","/attendance","/fees",
                    "/pay/checkout/:reference","/api/v1/payment-orders/:reference")
    timing = {}
    for path in timing_paths:
        times = [t["ms"] for t in timing_rows if t["path"]==path and t["method"]=="GET"]
        if times:
            timing[path] = {"n":len(times),"median_ms":round(median(times),1),"min_ms":min(times),"max_ms":max(times)}
    statuses = Counter(entry["Status"] for entry in work)
    result = {
        "readiness":"NOT READY",
        "release_blockers":["Compatibility-only remote main", "Hosted candidate and PostgreSQL revision or mapping unverified"],
        "enumerated_checks":len(work),
        "executed_checks":sum(statuses[k] for k in ("PASS","FAIL","UI ISSUE","PARTIAL")),
        "counts":{key:statuses[key] for key in STATUSES},
        "role_counts":{role:{"total":sum(by_role[role].values()),
                             **{key:by_role[role][key] for key in STATUSES}} for role in ROLE_NAMES.values()},
        "defects_by_severity": {"P0":0,"P1":0,**Counter(entry["Severity"] for entry in work if entry["Severity"])},
        "pytest":dict(regression),"standard_browser":baseline["counts"],
        "targeted_browser":dict(Counter(case["status"] for case in targeted)),
        "cross_device_recheck":cross["counts"],"browser_events":dict(browser_events),
        "browser_http_5xx":sum(e.get("status",0)>=500 for case in cases for e in case.get("browser_errors",[])),
        "local_request_timing":timing,"groq":groq["counts"],"security":audit,
        "deployment":read(folder/"preflight.json"),
    }
    (folder/"SUMMARY.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    return result


if __name__ == "__main__":
    result = assemble()
    print("Role | Total | Passed | Failed | UI Issues | Blocked | Not Tested")
    for role, counts in result["role_counts"].items():
        print(role, *(counts[key] for key in ("total","PASS","FAIL","UI ISSUE","BLOCKED","NOT TESTED")),sep=" | ")
    print(result["readiness"], result["counts"])
