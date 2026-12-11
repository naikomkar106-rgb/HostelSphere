"""Publication audit behavior without running external tools in pytest."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from testing import security_review


def scan_result():
    return {"errors": [], "results": [], "metrics": {
        "app/main.py": {"loc": 42},
        "_totals": {"loc": 42, "nosec": 0, "skipped_tests": 0,
                    "SEVERITY.HIGH": 0, "SEVERITY.MEDIUM": 0, "SEVERITY.LOW": 0},
    }}


def test_bandit_reads_report_file_instead_of_console_output(tmp_path, monkeypatch):
    monkeypatch.setattr(security_review, "EVIDENCE", tmp_path)
    monkeypatch.setattr(security_review.importlib.util, "find_spec", lambda name: object())

    def run(command, **options):
        destination = Path(command[command.index("-o") + 1])
        destination.write_text(json.dumps(scan_result()), encoding="utf-8-sig")
        assert command[command.index("-r") + 1:command.index("-f")] == ["app", "migrations"]
        assert options["timeout"] > 0
        return SimpleNamespace(returncode=0, stdout=b"Console progress banner", stderr=b"")

    monkeypatch.setattr(security_review.subprocess, "run", run)
    summary = security_review.bandit_check()
    assert summary["state"] == "completed" and summary["lines_scanned"] == 42
    assert summary["severity_counts"] == {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("condition", ["skipped_file", "nosec", "skipped_test", "empty", "exit_mismatch"])
def test_bandit_cannot_accept_incomplete_or_suppressed_scans(condition):
    report = scan_result()
    exit_code = 0
    if condition == "skipped_file":
        report["errors"].append({"filename": "app/skipped.py", "reason": "unreadable"})
    elif condition == "nosec":
        report["metrics"]["_totals"]["nosec"] = 1
    elif condition == "skipped_test":
        report["metrics"]["_totals"]["skipped_tests"] = 1
    elif condition == "empty":
        report["metrics"]["_totals"]["loc"] = 0
    else:
        exit_code = 1
    assert security_review.summarize_bandit(report, exit_code)["state"] == "incomplete"


def test_bandit_keeps_findings_without_source_snippets():
    report = scan_result()
    report["results"].append({"test_id": "B000", "issue_severity": "HIGH", "issue_confidence": "HIGH",
                              "filename": "app/main.py", "line_number": 4, "code": "synthetic private snippet"})
    report["metrics"]["_totals"]["SEVERITY.HIGH"] = 1
    summary = security_review.summarize_bandit(report, 1)
    assert summary["state"] == "completed" and summary["severity_counts"]["HIGH"] == 1
    assert "synthetic private snippet" not in json.dumps(summary)
