"""Optional Chromium login-page smoke check while Playwright is unavailable."""

import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic

from testing.isolation import EVIDENCE, isolated_server, write_report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", choices=("chrome", "msedge"), default="chrome")
    channel = parser.parse_args().channel
    started = monotonic()
    report = {"scope": "Native Chromium rendering smoke only", "channel": channel, "state": "blocked"}
    candidates = {
        "chrome": Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
        "msedge": Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
    }
    browser = candidates[channel]
    try:
        if not browser.is_file():
            report["reason"] = "No installed Chromium browser found."
            return 1
        with isolated_server() as (origin, fixture):
            report["temporary_db_revision"] = fixture[-1]
            EVIDENCE.mkdir(exist_ok=True)
            with TemporaryDirectory(dir=EVIDENCE, prefix=".isolated-chromium-") as profile:
                flags = [
                    str(browser), "--headless=new", "--disable-gpu", "--disable-background-networking",
                    "--disable-component-update", "--no-first-run", "--no-default-browser-check",
                    "--user-data-dir=" + profile, "--window-size=1200,850",
                ]
                dom = subprocess.run(flags + ["--dump-dom", origin + "/"], capture_output=True,
                                     text=True, encoding="utf-8", errors="replace", timeout=15)
                if dom.returncode or '<form id="login-form"' not in dom.stdout:
                    report["reason"] = "Chromium did not return the expected signed-out login document."
                    report["process_exit_code"] = dom.returncode
                    return 1
                report["state"] = "passed"
                screenshots = EVIDENCE / "screenshots"
                screenshots.mkdir(exist_ok=True)
                path = screenshots / f"login-native-{channel}-smoke.png"
                screenshot = subprocess.run(flags + ["--screenshot=" + str(path), origin + "/login"],
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
                if screenshot.returncode == 0 and path.is_file():
                    report["screenshot"] = path.relative_to(EVIDENCE).as_posix()
                return 0
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        report["reason"] = type(error).__name__
        return 1
    finally:
        report["duration_seconds"] = round(monotonic() - started, 2)
        write_report(f"chromium-{channel}-smoke.json", report)
        print("Chromium smoke:", report["state"])


if __name__ == "__main__":
    raise SystemExit(main())
