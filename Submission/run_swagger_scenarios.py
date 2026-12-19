"""Executes the mandatory scenarios (P01-P17, N01-N18, E01-E06) through the real Swagger UI.

For every scenario it opens http://127.0.0.1:8000/docs in a browser, fills the request, presses
Execute, screenshots the operation block (endpoint, request, response, status) and records which
lines the running application appended to logs/application.log while the request was processed.
Nothing is written to the log by this script.
"""
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
APP = OUT.parent
SHOTS = OUT / "Swagger_Screenshots"
LOG = APP / "logs" / "application.log"
DB = APP / "support_tickets.db"
PY = sys.executable
PORT = int(os.getenv("EVIDENCE_PORT", "8000"))
DOCS = f"http://127.0.0.1:{PORT}/docs"

ENV = {
    **os.environ,
    "SESSION_SECRET": secrets.token_urlsafe(32),
    "ADMIN_NAME": "Support Admin",
    "ADMIN_EMAIL": "admin@example.com",
    "ADMIN_PASSWORD": "Admin@12345",
}

TICKET = {
    "title": "Unable to access email",
    "description": "The email application displays an access error.",
    "category": "Technical",
    "priority": "Medium",
}
ASHA = {"name": "Asha Rao", "email": "asha@example.com", "password": "Support@123"}
RAVI = {"name": "Ravi Kumar", "email": "ravi@example.com", "password": "Support@456"}

results = []
server = None


def start_server(args, extra_env=None):
    global server
    stop_server()
    env = {**ENV, "LOG_FILE": str(LOG), "EVIDENCE_PORT": str(PORT), **(extra_env or {})}
    args = [str(PY), *args]
    if "uvicorn" in args:
        args.extend(["--port", str(PORT)])
    server = subprocess.Popen(
        args, cwd=APP, env=env,
        stdout=open(OUT / "server_stdout.txt", "a"), stderr=subprocess.STDOUT,
    )
    for _ in range(60):
        if server.poll() is not None:
            raise RuntimeError(
                f"server exited with code {server.returncode}; inspect {OUT / 'server_stdout.txt'}"
            )
        try:
            urllib.request.urlopen(DOCS, timeout=1)
            return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("server did not start")


def stop_server():
    global server
    if server:
        server.terminate()
        server.wait(timeout=10)
        server = None


def log_lines():
    return LOG.read_text().splitlines() if LOG.exists() else []


def op_block(page, method, path):
    return (
        page.locator(".opblock")
        .filter(has=page.locator(f'.opblock-summary-path[data-path="{path}"]'))
        .filter(has=page.locator(".opblock-summary-method", has_text=method))
        .first
    )


def execute(page, method, path, body=None, path_param=None, sid=None, folder=None, name=None,
            expect=None, log_pattern=None, scenario=""):
    page.goto(DOCS)
    page.wait_for_selector(".opblock")
    block = op_block(page, method, path)
    block.locator(".opblock-summary-control").click()
    block.locator(".try-out__btn").click()
    if path_param is not None:
        block.locator("input[placeholder='ticket_id']").fill(str(path_param))
    if body is not None:
        block.locator("textarea.body-param__text").fill(json.dumps(body, indent=2))
    before = len(log_lines())
    block.locator("button.execute").click()
    block.locator(".live-responses-table").wait_for(timeout=20000)
    time.sleep(0.8)
    status_text = block.locator(".live-responses-table tr.response .response-col_status").first.inner_text()
    status = int(re.search(r"\d{3}", status_text).group())
    resp_body = block.locator(".live-responses-table .response-col_description .microlight").first.inner_text()
    new_lines = log_lines()[before:]
    shot = None
    if folder and name:
        d = SHOTS / folder
        d.mkdir(parents=True, exist_ok=True)
        shot = f"{folder}/{name}.png"
        block.screenshot(path=str(d / f"{name}.png"))
    ok_status = expect is None or status == expect
    entry = None
    if log_pattern:
        entry = next((l for l in new_lines if re.search(log_pattern, l)), None)
    full_path = path.replace("{ticket_id}", str(path_param)) if path_param is not None else path
    row = {
        "id": sid, "scenario": scenario, "method": method, "path": full_path,
        "expected": expect, "status": status, "status_ok": ok_status, "screenshot": shot,
        "response": resp_body[:300], "log_entry": entry, "log_ok": (entry is not None) if log_pattern else None,
    }
    results.append(row)
    flag = "OK " if ok_status and (entry is not None or not log_pattern) else "BAD"
    print(f"[{flag}] {sid or '-':4} {method:6} {full_path:24} -> {status} (expected {expect})", flush=True)
    return status, resp_body


def main():
    for f in (LOG, DB):
        if f.exists():
            f.unlink()
    (OUT / "server_stdout.txt").unlink(missing_ok=True)
    SHOTS.mkdir(parents=True, exist_ok=True)

    subprocess.run([str(PY), "seed_admin.py"], cwd=APP, env=ENV, check=True)
    start_server(["-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000"])

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1300, "height": 1100})
        page = ctx.new_page()

        def run(method, path, **kw):
            return execute(page, method, path, **kw)

        P, N = "Positive", "Negative"

        run("POST", "/register", body={**ASHA, "email": "asha.example.com"}, sid="N01", folder=N,
            name="invalid_email", expect=422, log_pattern=r"WARNING.*Invalid request data.*body\.email",
            scenario="Register with invalid email")
        run("POST", "/register", body={"email": ASHA["email"], "password": ASHA["password"]}, sid="N03",
            folder=N, name="missing_fields", expect=422, log_pattern=r"WARNING.*Invalid request data.*body\.name",
            scenario="Register without mandatory fields")
        run("POST", "/register", body={**ASHA, "role": "admin"}, sid="N18", folder=N,
            name="admin_role_rejected", expect=422, log_pattern=r"WARNING.*Invalid request data.*body\.role",
            scenario="Public registration attempts to assign admin role")
        run("POST", "/register", body=ASHA, sid="P01", folder=P, name="register_user", expect=201,
            log_pattern=r"INFO.*New user registered", scenario="Register a new normal user")
        run("POST", "/register", body=ASHA, sid="N02", folder=N, name="duplicate_email", expect=409,
            log_pattern=r"WARNING.*email already registered", scenario="Register with duplicate email")

        run("POST", "/login", body={"email": ASHA["email"], "password": "WrongPassword"}, sid="N04", folder=N,
            name="wrong_password", expect=401, log_pattern=r"WARNING.*Invalid login credentials",
            scenario="Login with incorrect password")
        run("POST", "/login", body={"email": "unknown@example.com", "password": "Support@123"}, sid="N05",
            folder=N, name="unknown_email", expect=401, log_pattern=r"WARNING.*Invalid login credentials",
            scenario="Login with unregistered email")
        run("GET", "/dashboard", sid="N06", folder=N, name="dashboard_without_login", expect=401,
            log_pattern=r"WARNING.*Unauthorized access attempt.*GET /dashboard",
            scenario="Access dashboard without login")

        run("POST", "/login", body={"email": ASHA["email"], "password": ASHA["password"]}, sid="P02", folder=P,
            name="login", expect=200, log_pattern=r"INFO.*User logged in successfully.*role=user",
            scenario="Login using valid credentials")
        run("GET", "/dashboard", sid="P03", folder=P, name="user_dashboard", expect=200,
            log_pattern=r"INFO.*User dashboard accessed", scenario="Access user dashboard")

        run("POST", "/tickets", body={k: v for k, v in TICKET.items() if k != "title"}, sid="N09", folder=N,
            name="missing_title", expect=422, log_pattern=r"WARNING.*Invalid request data.*body\.title",
            scenario="Create ticket with missing title")
        run("POST", "/tickets", body={**TICKET, "description": ""}, sid="N10", folder=N,
            name="empty_description", expect=422, log_pattern=r"WARNING.*Invalid request data.*body\.description",
            scenario="Create ticket with empty description")
        run("POST", "/tickets", body={**TICKET, "priority": "Urgent"}, sid="N11", folder=N,
            name="invalid_priority", expect=422, log_pattern=r"WARNING.*Invalid request data.*body\.priority",
            scenario="Create ticket with invalid priority")

        run("POST", "/tickets", body=TICKET, sid="P04", folder=P, name="create_ticket", expect=201,
            log_pattern=r"INFO.*Ticket created successfully", scenario="Create a support ticket")
        run("POST", "/tickets", body={**TICKET, "title": "Invoice question", "category": "Billing",
                                      "description": "Please explain the invoice.", "priority": "Low"},
            sid=None, expect=201, log_pattern=r"INFO.*Ticket created successfully",
            scenario="Second ticket (setup)")
        run("GET", "/tickets", sid="P05", folder=P, name="get_my_tickets", expect=200,
            log_pattern=r"INFO.*Tickets retrieved", scenario="Retrieve all personal tickets")
        run("GET", "/tickets", sid=None, expect=200, log_pattern=r"INFO.*Tickets retrieved \(cache hit\)",
            scenario="Second GET /tickets (cache hit)")
        run("GET", "/tickets/{ticket_id}", path_param=1, sid="P06", folder=P, name="get_ticket", expect=200,
            log_pattern=r"INFO.*Ticket retrieved", scenario="Retrieve individual ticket")
        run("PUT", "/tickets/{ticket_id}", path_param=1,
            body={**TICKET, "description": "The issue still occurs after restarting.", "priority": "High"},
            sid="P07", folder=P, name="put_update_ticket", expect=200,
            log_pattern=r"INFO.*Ticket updated successfully", scenario="Update ticket using PUT")
        run("PATCH", "/tickets/{ticket_id}", path_param=1, body={"priority": "Low"}, sid="P08", folder=P,
            name="patch_update_ticket", expect=200, log_pattern=r"INFO.*Ticket updated successfully",
            scenario="Partially update ticket using PATCH")
        run("PUT", "/tickets/{ticket_id}", path_param=1, body={**TICKET, "category": "Accounts"}, sid="N15",
            folder=N, name="invalid_category", expect=422,
            log_pattern=r"WARNING.*Invalid request data.*body\.category", scenario="Update ticket with invalid category")
        run("GET", "/tickets/{ticket_id}", path_param=9999, sid="N12", folder=N, name="get_missing_ticket",
            expect=404, log_pattern=r"WARNING.*Ticket not found.*GET /tickets/9999",
            scenario="Retrieve a non-existing ticket")
        run("PUT", "/tickets/{ticket_id}", path_param=9999, body=TICKET, sid="N13", folder=N,
            name="update_missing_ticket", expect=404, log_pattern=r"WARNING.*Ticket not found.*PUT /tickets/9999",
            scenario="Update a non-existing ticket")
        run("DELETE", "/tickets/{ticket_id}", path_param=9999, sid="N14", folder=N, name="delete_missing_ticket",
            expect=404, log_pattern=r"WARNING.*Ticket not found.*DELETE /tickets/9999",
            scenario="Delete a non-existing ticket")

        run("POST", "/logout", sid=None, expect=200,
            log_pattern=r"INFO.*User logged out", scenario="Logout asha (setup)")
        run("POST", "/register", body=RAVI, sid=None, expect=201, log_pattern=r"INFO.*New user registered",
            scenario="Register second user (setup)")
        run("POST", "/login", body={"email": RAVI["email"], "password": RAVI["password"]}, sid=None, expect=200,
            log_pattern=r"INFO.*User logged in successfully", scenario="Login second user (setup)")
        run("POST", "/tickets", body={**TICKET, "title": "VPN not connecting"}, sid=None, expect=201,
            log_pattern=r"INFO.*Ticket created successfully", scenario="Second user ticket (setup)")
        run("GET", "/tickets/{ticket_id}", path_param=2, sid="N08", folder=N, name="another_users_ticket",
            expect=403, log_pattern=r"WARNING.*Forbidden access.*GET /tickets/2",
            scenario="Access another user's ticket (403 policy)")
        run("GET", "/admin/dashboard", sid="N07", folder=N, name="admin_dashboard_as_user", expect=403,
            log_pattern=r"WARNING.*Forbidden access.*GET /admin/dashboard",
            scenario="Access admin dashboard as normal user")
        run("PATCH", "/admin/tickets/{ticket_id}", path_param=2, body={"status": "Closed"}, sid="N17", folder=N,
            name="admin_ticket_update_as_user", expect=403,
            log_pattern=r"WARNING.*Forbidden access.*PATCH /admin/tickets/2",
            scenario="Normal user attempts administrator ticket update")
        run("POST", "/logout", sid=None, expect=200, log_pattern=r"INFO.*User logged out",
            scenario="Logout second user (setup)")

        run("POST", "/login", body={"email": ASHA["email"], "password": ASHA["password"]}, sid=None, expect=200,
            log_pattern=r"INFO.*User logged in successfully", scenario="Login asha again (setup)")
        run("DELETE", "/tickets/{ticket_id}", path_param=1, sid="P09", folder=P, name="delete_own_ticket",
            expect=200, log_pattern=r"INFO.*Ticket deleted", scenario="Delete own ticket")
        run("POST", "/logout", sid="P10", folder=P, name="logout", expect=200,
            log_pattern=r"INFO.*User logged out", scenario="Logout")
        run("GET", "/tickets", sid="N16", folder=N, name="access_after_logout", expect=401,
            log_pattern=r"WARNING.*Unauthorized access attempt.*GET /tickets",
            scenario="Access protected endpoint after logout")

        run("POST", "/login", body={"email": "admin@example.com", "password": "Admin@12345"}, sid="P11",
            folder=P, name="admin_login", expect=200, log_pattern=r"INFO.*User logged in successfully.*role=admin",
            scenario="Administrator login")
        run("GET", "/admin/dashboard", sid="P12", folder=P, name="admin_dashboard", expect=200,
            log_pattern=r"INFO.*Admin dashboard accessed", scenario="Access admin dashboard")
        run("GET", "/admin/users", sid="P13", folder=P, name="admin_list_users", expect=200,
            log_pattern=r"INFO.*Admin retrieved users", scenario="Retrieve all registered users")
        run("GET", "/admin/tickets", sid="P14", folder=P, name="admin_list_tickets", expect=200,
            log_pattern=r"INFO.*Admin retrieved all tickets", scenario="Retrieve all tickets")
        run("PATCH", "/admin/tickets/{ticket_id}", path_param=2, body={"status": "In Progress"}, sid="P15",
            folder=P, name="admin_update_status", expect=200,
            log_pattern=r"INFO.*Administrator updated ticket.*status", scenario="Administrator updates ticket status")
        run("PATCH", "/admin/tickets/{ticket_id}", path_param=2, body={"priority": "High"}, sid="P16",
            folder=P, name="admin_update_priority", expect=200,
            log_pattern=r"INFO.*Administrator updated ticket.*priority", scenario="Administrator updates priority")
        run("DELETE", "/tickets/{ticket_id}", path_param=3, sid="P17", folder=P, name="admin_delete_ticket",
            expect=200, log_pattern=r"INFO.*Ticket deleted", scenario="Administrator deletes ticket")
        run("POST", "/logout", sid=None, expect=200,
            log_pattern=r"INFO.*User logged out", scenario="Admin logout (setup)")

        faults = [
            ("E01", "POST", "/tickets", None, TICKET, "database_failure",
             r"ERROR.*Database operation failed: POST /tickets", "Database operation fails during ticket creation"),
            ("E02", "GET", "/tickets", None, None, "retrieval_failure",
             r"ERROR.*Database operation failed: GET /tickets", "Database operation fails during ticket retrieval"),
            ("E03", "PUT", "/tickets/{ticket_id}", 2, TICKET, "update_exception",
             r"ERROR.*Unexpected application exception: PUT /tickets/2", "Unexpected exception during ticket update"),
            ("E04", "DELETE", "/tickets/{ticket_id}", 2, None, "delete_exception",
             r"ERROR.*Unexpected application exception: DELETE /tickets/2", "Unexpected exception during ticket deletion"),
            ("E05", "GET", "/tickets/{ticket_id}", 2, None, "mocked_dependency_exception",
             r"ERROR.*Unexpected application exception: GET /tickets/2", "Mocked dependency raises an exception"),
            ("E06", "GET", "/dashboard", None, None, "database_session_failure",
             r"ERROR.*Database operation failed: GET /dashboard", "Database session or dependency fails"),
        ]
        for sid, method, path, pp, body, name, pattern, desc in faults:
            start_server(["fault_injection_server.py"], {"FAULT": sid})
            run("POST", "/login", body={"email": ASHA["email"], "password": ASHA["password"]}, sid=None, expect=200,
                log_pattern=r"INFO.*User logged in successfully", scenario=f"Login before {sid} (setup)")
            run(method, path, path_param=pp, body=body, sid=sid, folder="Exceptions", name=name, expect=500,
                log_pattern=pattern, scenario=desc)

        browser.close()
    stop_server()

    (OUT / "scenario_results.json").write_text(json.dumps(results, indent=2))
    bad = [r for r in results if not r["status_ok"] or r["log_ok"] is False]
    print(f"\n{len(results)} requests executed, {len(bad)} problems")
    for r in bad:
        print("PROBLEM:", r["id"], r["status"], r["expected"], r["log_entry"])


if __name__ == "__main__":
    try:
        main()
    finally:
        stop_server()
