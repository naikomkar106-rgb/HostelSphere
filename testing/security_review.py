"""Run local dependency, secret exposure and optional Bandit checks safely."""

import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from dotenv import dotenv_values
from packaging.requirements import Requirement
from importlib.metadata import PackageNotFoundError, version

from testing.isolation import EVIDENCE, ROOT, dotenv_ignore_verified, write_report

SECRET_NAMES = ("GROQ_API_KEY", "GEMINI_API_KEY", "JWT_SECRET", "DATABASE_URL")
TOKEN_PATTERN = re.compile(r"(?<![A-Za-z0-9_])(?:gsk_[A-Za-z0-9]{30,}|AIza[A-Za-z0-9_-]{35})(?![A-Za-z0-9_-])")
SUFFIXES = {".py", ".md", ".ini", ".html", ".css", ".js", ".yaml", ".yml", ".txt", ".json", ".mako"}


def source_paths():
    for folder in ("app", "migrations", "testing", "tests", "engineering_log", "docs", "testing_evidence"):
        for path in (ROOT / folder).rglob("*"):
            if (path.is_file() and not path.is_symlink() and path.suffix in SUFFIXES
                    and "__pycache__" not in path.parts and not any(p.startswith(".") for p in path.relative_to(ROOT).parts)):
                yield path
    for name in ("README.md", "AGENTS.md", "PROJECT_SPEC.md", "render.yaml", ".env.example"):
        path = ROOT / name
        if path.is_file():
            yield path


def secret_check(paths=None, *, read=None):
    config = dotenv_values(ROOT / ".env", interpolate=False)
    values = {}
    for name in SECRET_NAMES:
        for candidate in (config.get(name), os.environ.get(name)):
            if not candidate or len(candidate) < 12:
                continue
            if name == "DATABASE_URL" and not re.search(r"//[^/@:]+:[^/@]+@", candidate):
                continue
            values[candidate] = name
    results = []
    searched = 0
    for path in source_paths() if paths is None else paths:
        # Regression output may be written by Windows PowerShell with a UTF-16 BOM.
        raw = path.read_bytes() if read is None else read(path)
        encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8"
        for number, line in enumerate(raw.decode(encoding, errors="replace").splitlines(), 1):
            for candidate, name in values.items():
                if candidate in line:
                    results.append({"path": path.relative_to(ROOT).as_posix(), "line": number, "rule": f"configured {name}"})
            if TOKEN_PATTERN.search(line):
                results.append({"path": path.relative_to(ROOT).as_posix(), "line": number, "rule": "provider token shape"})
        searched += 1
    return {"files_scanned": searched, "findings": results,
            "dotenv_and_example_ignore_rules_verified": dotenv_ignore_verified()}


def dependency_check():
    result = subprocess.run([sys.executable, "-m", "pip", "check"], cwd=ROOT, capture_output=True, text=True)
    mismatches = []
    for line in (ROOT / "requirements.txt").read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        req = Requirement(line)
        try:
            if version(req.name) not in req.specifier:
                mismatches.append({"package": req.name, "reason": "version outside declared range"})
        except PackageNotFoundError:
            mismatches.append({"package": req.name, "reason": "not installed"})
    return {"pip_check_exit_code": result.returncode, "declared_dependency_mismatches": mismatches}


def summarize_bandit(report, exit_code):
    errors, results = report["errors"], report["results"]
    metrics = report["metrics"]
    if not isinstance(errors, list) or not isinstance(results, list) or not isinstance(metrics, dict):
        raise ValueError("Invalid Bandit report structure.")
    totals = metrics["_totals"]
    counters = ("loc", "nosec", "skipped_tests", "SEVERITY.HIGH", "SEVERITY.MEDIUM", "SEVERITY.LOW")
    if any(type(totals[key]) is not int or totals[key] < 0 for key in counters):
        raise ValueError("Invalid Bandit metrics.")
    findings = [{"rule": row["test_id"], "severity": row["issue_severity"], "confidence": row["issue_confidence"],
                 "path": Path(row["filename"]).as_posix(), "line": row["line_number"]} for row in results]
    counts = {severity: sum(row["severity"] == severity for row in findings) for severity in ("HIGH", "MEDIUM", "LOW")}
    consistent = (sum(counts.values()) == len(findings)
                  and all(count == totals["SEVERITY." + severity] for severity, count in counts.items()))
    complete = (exit_code == int(bool(findings)) and not errors and consistent and totals["loc"] > 0
                and len(metrics) > 1 and not (totals["nosec"] or totals["skipped_tests"]))
    return {"state": "completed" if complete else "incomplete", "exit_code": exit_code,
            "files_scanned": len(metrics) - 1, "lines_scanned": totals["loc"], "error_count": len(errors),
            "nosec_exclusions": totals["nosec"], "skipped_tests": totals["skipped_tests"],
            "severity_counts": counts, "findings": findings}


def bandit_check():
    if importlib.util.find_spec("bandit") is None:
        return {"state": "blocked", "reason": "Bandit is not installed."}
    EVIDENCE.mkdir(exist_ok=True)
    exit_code = None
    try:
        with TemporaryDirectory(dir=EVIDENCE, prefix=".audit-bandit-") as scratch:
            output = Path(scratch) / "report.json"
            # Bandit can emit a console preamble even with a JSON formatter.
            # Keep plugin-discovery cache writes within the temporary workspace.
            cache_env = os.environ | {"LOCALAPPDATA": scratch} if os.name == "nt" else os.environ | {
                "XDG_CACHE_HOME": scratch,
            }
            result = subprocess.run([sys.executable, "-m", "bandit", "-r", "app", "migrations",
                                     "-f", "json", "-o", str(output)], cwd=ROOT, capture_output=True,
                                    env=cache_env, timeout=60)
            exit_code = result.returncode
            report = json.loads(output.read_text(encoding="utf-8-sig"))
            return summarize_bandit(report, exit_code)
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError, AttributeError):
        return {"state": "incomplete", "exit_code": exit_code,
                "reason": "Bandit did not produce a readable, complete JSON report."}


def main():
    report = {"dependencies": dependency_check(), "secret_scan": secret_check(), "bandit": bandit_check()}
    write_report("security-audit.json", report)
    print(json.dumps(report, indent=2))
    return int(
        bool(report["dependencies"]["pip_check_exit_code"]
             or report["dependencies"]["declared_dependency_mismatches"]
             or report["secret_scan"]["findings"] or not report["secret_scan"]["dotenv_and_example_ignore_rules_verified"]
             or report["bandit"]["state"] != "completed"
             or any(row["severity"] == "HIGH" for row in report["bandit"].get("findings", [])))
    )


if __name__ == "__main__":
    raise SystemExit(main())
