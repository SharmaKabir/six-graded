"""Rebuilds the derived evidence after run_swagger_scenarios.py has executed the scenarios.

1. Runs Pytest (-v) and stores the output plus a rendered screenshot in Pytest_Results/.
2. Builds Scenario_Verification_Sheet.md from scenario_results.json.
3. Copies logs/application.log to Logs/ and refreshes SourceCode/.
"""
import html
import json
import shutil
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
APP = OUT.parent


def pytest_evidence() -> None:
    results = OUT / "Pytest_Results"
    results.mkdir(exist_ok=True)
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-v"], cwd=APP, capture_output=True, text=True
    )
    text = proc.stdout + proc.stderr
    (results / "pytest_output.txt").write_text(text)
    page = (
        "<html><body style='background:#1e1e1e;color:#ddd;margin:0;padding:16px'>"
        f"<pre style='font:13px Menlo,monospace;white-space:pre-wrap'>{html.escape(text)}</pre></body></html>"
    )
    tmp = results / "_view.html"
    tmp.write_text(page)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        view = browser.new_page(viewport={"width": 1100, "height": 800})
        view.goto(tmp.as_uri())
        view.screenshot(path=str(results / "Pytest_Execution.png"), full_page=True)
        browser.close()
    tmp.unlink()
    print(text.strip().splitlines()[-1])


def scenario_sheet() -> None:
    rows = json.loads((OUT / "scenario_results.json").read_text())
    by_id = {r["id"]: r for r in rows if r["id"]}
    order = lambda i: ("PNE".index(i[0]), int(i[1:]))  # noqa: E731
    lines = [
        "| Scenario ID | Scenario | Executed (Yes/No) | HTTP (expected → actual) | Screenshot filename | Log verified (Yes/No) | Log entry |",
        "|---|---|---|---|---|---|---|",
    ]
    for sid in sorted(by_id, key=order):
        r = by_id[sid]
        entry = (r["log_entry"] or "").replace("|", "/")
        lines.append(
            f"| {sid} | {r['scenario']} | Yes | {r['expected']} → {r['status']} | {r['screenshot']} "
            f"| {'Yes' if r['log_ok'] else 'No'} | `{entry}` |"
        )
    (OUT / "Scenario_Verification_Sheet.md").write_text(
        "# Scenario Verification Sheet\n\n"
        "Scenario → Swagger screenshot → application.log entry "
        "(entries copied from the log lines the running app wrote during each request).\n\n"
        + "\n".join(lines) + "\n"
    )
    verified = sum(1 for r in by_id.values() if r["status_ok"] and r["log_ok"])
    print(f"{len(by_id)} scenarios, {verified} fully verified")


def copy_artifacts() -> None:
    (OUT / "Logs").mkdir(exist_ok=True)
    shutil.copy(APP / "logs" / "application.log", OUT / "Logs" / "application.log")
    source = OUT / "SourceCode"
    shutil.rmtree(source, ignore_errors=True)
    shutil.copytree(
        APP, source,
        ignore=shutil.ignore_patterns(
            ".git", "Submission", "__pycache__", ".pytest_cache", "*.db", "logs"
        ),
    )


if __name__ == "__main__":
    pytest_evidence()
    scenario_sheet()
    copy_artifacts()
