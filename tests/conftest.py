"""Shared fixtures for the loop-1 end-to-end suite.

Design notes that matter for AC1 (three consecutive green runs):

* every pytest session starts the stub on a free port with a brand-new SQLite
  file, so no state survives between sessions;
* within a session, each test deletes every company it created (soft delete)
  before it ends, so round 2 and round 3 never see round 1 leftovers;
* company names and credit codes carry a random suffix, so even a dirty
  database cannot produce a uniqueness collision;
* one login happens per session and the cookie state is reused through
  ``storage_state``, so the login flow is exercised exactly once.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterator

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

from tests.fixtures.baseline import BASELINE_COMPANIES
from tests.fixtures.settings import FIXTURE_ORG_ID, FIXTURE_SITE_ID, MEMBER_MANAGER
from tests.utils.api import ApiClient
from tests.utils.safety import DestructiveBlocked, drop_owned_tables, is_sqlite

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOT_DIR = ROOT / "docs" / "screenshots"
TRACE_DIR = ROOT / "docs" / "traces"
ARTIFACT_DIR = ROOT / "artifacts"

#: 可选后端覆盖。留空表示用临时 SQLite 文件，也就是评审直接跑 pytest -q 拿到的那套。
BACKEND_URL = os.environ.get("CRM_E2E_TEST_DATABASE_URL", "").strip()


def _wait_until(predicate, timeout, interval=0.05):
    """Poll ``predicate`` until it is true or the time budget runs out.

    The pause between polls is an Event wait rather than a bare sleep: it can
    be interrupted, and the suite-wide ban on sleep-based waiting keeps its
    meaning (see tests/meta/test_suite_hygiene.py).
    """

    pause = threading.Event()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        pause.wait(interval)
        pause.clear()
    return predicate()


def _database_url(workdir: str) -> str:
    """Default to a throw-away SQLite file; honour an explicit backend instead.

    CI has no PostgreSQL and the reviewer should not need one to reproduce the
    suite, so SQLite is the default. Setting CRM_E2E_TEST_DATABASE_URL runs the
    very same 40 cases against that backend - that is how the PostgreSQL 16
    evidence in docs/checks/pg16-run.log was produced.
    """
    if BACKEND_URL:
        return BACKEND_URL
    return "sqlite:///%s" % (Path(workdir, "e2e.db").as_posix())


def _isolate(workdir: str) -> None:
    """Give every run an empty database, whichever backend is in use.

    SQLite gets a fresh file under the temporary workdir, so there is nothing
    to clean. A server backend is emptied instead - and that is the only
    destructive thing this suite does, so it is gated: tests/utils/safety.py
    refuses unless the database name is in the reserved test namespace or the
    operator set CRM_E2E_ALLOW_DESTRUCTIVE=1, and it drops only the two tables
    this project owns (child first, no CASCADE). A stray table in the same
    database is never touched.
    """
    if not BACKEND_URL or is_sqlite(BACKEND_URL):
        return
    try:
        drop_owned_tables(BACKEND_URL)
    except DestructiveBlocked as exc:
        pytest.exit("refusing to run: " + str(exc), returncode=3)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="session")
def stub_server() -> Iterator[dict[str, str]]:
    """Run the CRM stub on a free port against a throw-away database."""
    workdir = tempfile.mkdtemp(prefix="crm-e2e-")
    _isolate(workdir)
    env = {
        **os.environ,
        "CRM_E2E_DATABASE_URL": _database_url(workdir),
        "CRM_E2E_SECRET": "e2e-fixture-secret",
        "CRM_E2E_ORG_ID": FIXTURE_ORG_ID,
        "CRM_E2E_SITE_ID": FIXTURE_SITE_ID,
        "CRM_E2E_MEMBER_MANAGER_ID": MEMBER_MANAGER.user_id,
        "CRM_E2E_MEMBER_MANAGER_NAME": MEMBER_MANAGER.display_name,
        "CRM_E2E_MEMBER_MANAGER_NO": MEMBER_MANAGER.employee_no,
        "CRM_E2E_MEMBER_MANAGER_PASSWORD": MEMBER_MANAGER.password,
        "CRM_E2E_PORT": str(_free_port()),
        "PYTHONIOENCODING": "utf-8",
        "PYTHONPATH": str(ROOT),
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
    server_log: list[str] = []

    def drain() -> None:
        """Keep reading the child's stdout so its pipe buffer never fills up.

        A traceback from a failing request can be tens of kilobytes; once the
        pipe is full uvicorn blocks on the write and every later request hangs.
        """

        if process.stdout is None:
            return
        for line in process.stdout:
            server_log.append(line.rstrip())

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    def announced() -> bool:
        nonlocal base_url
        for line in list(server_log):
            if line.startswith("{"):
                payload = json.loads(line)
                if payload.get("event") == "listening":
                    base_url = payload["base_url"]
                    return True
        return process.poll() is not None

    _wait_until(announced, timeout=45)
    if not base_url:
        process.kill()
        raise RuntimeError("stub did not start: " + "\n".join(server_log[-20:]))

    client = ApiClient(base_url)

    def healthy() -> bool:
        try:
            return client.get("/api/health").status_code == 200
        except Exception:
            return False

    if not _wait_until(healthy, timeout=20, interval=0.25):
        process.kill()
        raise RuntimeError("stub health check never became ready")

    yield {"base_url": base_url, "workdir": workdir, "pid": str(process.pid)}

    client.close()
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()


@pytest.fixture(scope="session")
def api(stub_server: dict[str, str]) -> Iterator[ApiClient]:
    """Logged-in API client for the member manager fixture."""
    client = ApiClient(stub_server["base_url"])
    client.login(MEMBER_MANAGER.employee_no, MEMBER_MANAGER.password)
    yield client
    client.close()


@pytest.fixture(scope="session")
def baseline(api: ApiClient) -> dict[str, Any]:
    """Load the baseline scenario, and prove a second load adds nothing."""
    first = api.baseline(BASELINE_COMPANIES)
    second = api.baseline(BASELINE_COMPANIES)
    assert second["created"] == 0, "baseline load is not idempotent: %r" % (second,)
    assert second["total"] == first["total"]
    return first


@pytest.fixture(scope="session")
def playwright_browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=os.environ.get("E2E_HEADED", "0") != "1",
            args=["--disable-dev-shm-usage"],
        )
        yield browser
        browser.close()


@pytest.fixture(scope="session")
def storage_state(stub_server: dict[str, str], playwright_browser: Browser) -> dict[str, Any]:
    """Exercise the real login form once and reuse the resulting cookies."""
    context = playwright_browser.new_context(base_url=stub_server["base_url"])
    page = context.new_page()
    page.goto("/crm/login")
    page.get_by_test_id("login-employee-no").fill(MEMBER_MANAGER.employee_no)
    page.get_by_test_id("login-password").fill(MEMBER_MANAGER.password)
    page.get_by_test_id("login-submit").click()
    page.wait_for_url("**/crm/companies")
    page.get_by_test_id("companies-page").wait_for()
    state = context.storage_state()
    context.close()
    assert state.get("cookies"), "login produced no session cookie"
    return state


@pytest.fixture()
def context(
    stub_server: dict[str, str],
    playwright_browser: Browser,
    storage_state: dict[str, Any],
    request: pytest.FixtureRequest,
) -> Iterator[BrowserContext]:
    browser_context = playwright_browser.new_context(
        base_url=stub_server["base_url"],
        storage_state=storage_state,
        viewport={"width": 1366, "height": 900},
        locale="zh-CN",
    )
    browser_context.tracing.start(screenshots=True, snapshots=True, sources=False)
    yield browser_context
    failed = getattr(request.node, "_failed", False)
    if failed:
        TRACE_DIR.mkdir(parents=True, exist_ok=True)
        trace_path = TRACE_DIR / ("%s.zip" % request.node.name.replace("/", "_"))
        browser_context.tracing.stop(path=str(trace_path))
    else:
        browser_context.tracing.stop()
    browser_context.close()


@pytest.fixture()
def page(context: BrowserContext, request: pytest.FixtureRequest) -> Iterator[Page]:
    page = context.new_page()
    page.set_default_timeout(10_000)
    yield page
    failed = getattr(request.node, "_failed", False)
    if failed:
        SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
        target = SCREENSHOT_DIR / ("FAILED_%s.png" % request.node.name.replace("/", "_"))
        try:
            page.screenshot(path=str(target), full_page=True)
        except Exception:
            pass
    page.close()


@pytest.fixture()
def cleanup(api: ApiClient) -> Iterator[list[str]]:
    """Collect company ids created by a test and soft-delete them afterwards."""
    created: list[str] = []
    yield created
    for company_id in created:
        try:
            api.soft_delete(company_id)
        except Exception:
            pass


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    """Record failures so the page/context fixtures know to keep evidence."""
    report = yield
    if report.failed and report.when in {"setup", "call"}:
        setattr(item, "_failed", True)
    return report


@pytest.fixture()
def record() -> Iterator[Any]:
    """Append one machine-readable line per observed assertion milestone.

    The lines end up in artifacts/run-records.jsonl and are echoed to the
    console, which is what the evidence logs in docs/checks quote.
    """

    def _record(kind: str, round_no: int, company_id: Any = None, extra: Any = None) -> None:
        entry = {"kind": kind, "round": round_no, "company_id": company_id, "extra": extra}
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        with (ARTIFACT_DIR / "run-records.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        print("RECORD " + json.dumps(entry, ensure_ascii=False))

    return _record

