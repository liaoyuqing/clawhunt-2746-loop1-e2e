"""Capture the visual evidence: one scripted loop plus screenshots and a trace.

The screenshots land in docs/screenshots and the Playwright trace zip in
docs/traces, so a reviewer can follow the loop without running anything.
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.fixtures.baseline import BASELINE_COMPANIES  # noqa: E402
from tests.fixtures.settings import FIXTURE_ORG_ID, FIXTURE_SITE_ID, MEMBER_MANAGER  # noqa: E402
from tests.utils import flow  # noqa: E402
from tests.utils.api import ApiClient  # noqa: E402
from tests.utils.ids import company_name, contact_name, credit_code, phone  # noqa: E402

SHOTS = ROOT / "docs" / "screenshots"
TRACES = ROOT / "docs" / "traces"


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def start_stub() -> tuple[subprocess.Popen, str]:
    workdir = tempfile.mkdtemp(prefix="crm-evidence-")
    env = {
        **os.environ,
        "CRM_E2E_DATABASE_URL": "sqlite:///%s" % (Path(workdir, "evidence.db").as_posix()),
        "CRM_E2E_SECRET": "evidence-fixture-secret",
        "CRM_E2E_ORG_ID": FIXTURE_ORG_ID,
        "CRM_E2E_SITE_ID": FIXTURE_SITE_ID,
        "CRM_E2E_MEMBER_MANAGER_ID": MEMBER_MANAGER.user_id,
        "CRM_E2E_MEMBER_MANAGER_NAME": MEMBER_MANAGER.display_name,
        "CRM_E2E_PORT": str(free_port()),
        "PYTHONIOENCODING": "utf-8",
    }
    process = subprocess.Popen(
        [sys.executable, str(ROOT / "scripts" / "run_stub.py")],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )
    base_url = ""
    deadline = time.time() + 40
    while time.time() < deadline:
        line = process.stdout.readline() if process.stdout else ""
        if line.startswith("{"):
            base_url = json.loads(line)["base_url"]
            break
    if not base_url:
        process.kill()
        raise RuntimeError("stub failed to start")
    client = ApiClient(base_url)
    for _ in range(60):
        if client.get("/api/health").status_code == 200:
            break
        time.sleep(0.2)
    client.close()
    return process, base_url


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    TRACES.mkdir(parents=True, exist_ok=True)
    process, base_url = start_stub()
    api = ApiClient(base_url)
    api.login(MEMBER_MANAGER.employee_no, MEMBER_MANAGER.password)
    api.baseline(BASELINE_COMPANIES)

    company = {
        "name": company_name(),
        "credit_code": credit_code(),
        "industry_direction": "数字内容",
        "membership_tier": "premium",
        "floor": "7",
    }
    contacts = [
        {"name": contact_name("陈"), "title": "总经理", "phone": phone(), "decision_maker": True},
        {"name": contact_name("周"), "title": "行政主管", "phone": phone(), "decision_maker": False},
    ]

    recorded: dict[str, object] = {"base_url": base_url, "company": company}
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            context = browser.new_context(
                base_url=base_url, viewport={"width": 1366, "height": 900}, locale="zh-CN"
            )
            context.tracing.start(screenshots=True, snapshots=True, sources=False)
            page = context.new_page()
            page.set_default_timeout(10_000)

            page.goto("/crm/login")
            page.get_by_test_id("login-employee-no").fill(MEMBER_MANAGER.employee_no)
            page.get_by_test_id("login-password").fill(MEMBER_MANAGER.password)
            page.screenshot(path=str(SHOTS / "01-login.png"), full_page=True)
            page.get_by_test_id("login-submit").click()
            page.wait_for_url("**/crm/companies")
            page.get_by_test_id("companies-page").wait_for()
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "02-company-list.png"), full_page=True)

            page.get_by_test_id("company-create-button").click()
            page.get_by_test_id("company-form").wait_for()
            flow.fill_company_form(page, company)
            page.screenshot(path=str(SHOTS / "03-create-form-filled.png"), full_page=True)
            page.get_by_test_id("company-submit-button").click()
            page.wait_for_url("**/crm/companies/*")
            page.get_by_test_id("company-detail-page").wait_for()
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "04-detail-empty-contacts.png"), full_page=True)

            for index, contact in enumerate(contacts, start=1):
                page.get_by_test_id("contact-name-input").fill(contact["name"])
                page.get_by_test_id("contact-title-input").fill(contact["title"])
                page.get_by_test_id("contact-phone-input").fill(contact["phone"])
                box = page.get_by_test_id("contact-decision-maker-checkbox")
                box.check() if contact["decision_maker"] else box.uncheck()
                page.get_by_test_id("contact-submit-button").click()
                page.get_by_test_id("contact-row").nth(index - 1).wait_for()
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "05-two-contacts.png"), full_page=True)

            page.reload()
            page.get_by_test_id("company-detail-page").wait_for()
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "06-detail-after-reload.png"), full_page=True)

            company_id = page.url.rstrip("/").rsplit("/", 1)[-1]
            recorded["company_id"] = company_id
            recorded["api_company"] = api.company(company_id)
            recorded["api_contacts"] = api.contacts(company_id)

            flow.open_list(page)
            flow.search_company(page, company["name"])
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS / "07-search-result.png"), full_page=True)

            flow.open_create_form(page)
            flow.fill_company_form(page, company, skip=("credit_code",))
            flow.submit_company_form(page)
            page.get_by_test_id("company-credit-code-error").wait_for()
            page.screenshot(path=str(SHOTS / "08-required-credit-code.png"), full_page=True)
            recorded["total_before_negative"] = api.company_total()
            page.wait_for_timeout(400)
            recorded["total_after_negative"] = api.company_total()

            trace_path = TRACES / "loop1-company-create.zip"
            context.tracing.stop(path=str(trace_path))
            recorded["trace_bytes"] = trace_path.stat().st_size
            context.close()
            browser.close()
    finally:
        api.close()
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()

    print(json.dumps(recorded, ensure_ascii=False, indent=2))
    (ROOT / "docs" / "checks").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs" / "checks" / "evidence-summary.json").write_text(
        json.dumps(recorded, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

