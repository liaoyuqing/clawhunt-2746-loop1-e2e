"""Guard rails that keep this suite honest.

These tests exist because an end-to-end suite can pass while quietly violating
the rules it was asked to follow: raw XPath locators, sleeps instead of
waits, hard-coded credentials, real customer names. Each test below turns one
of those rules into an assertion.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tests.fixtures.baseline import BASELINE_COMPANIES, BASELINE_SIZE
from tests.fixtures.settings import MEMBER_MANAGER

ROOT = Path(__file__).resolve().parents[2]
TESTS_DIR = ROOT / "tests"
STATIC_DIR = ROOT / "app" / "static"

FORBIDDEN_LOCATORS = [
    re.compile(r"\.locator\(\s*['\"]//"),
    re.compile(r"page\.query_selector\("),
    re.compile(r"page\.wait_for_selector\("),
    re.compile(r"time\.sleep\("),
    re.compile(r"wait_for_timeout\("),
]


def python_sources() -> list[Path]:
    return [path for path in TESTS_DIR.rglob("*.py") if path.name != "__init__.py"]


def test_no_xpath_or_sleep_in_suite() -> None:
    """Every locator is a test id; every wait is an auto-retrying expect."""
    offenders: list[str] = []
    for path in python_sources():
        text = path.read_text(encoding="utf-8")
        for pattern in FORBIDDEN_LOCATORS:
            for match in pattern.finditer(text):
                line = text[: match.start()].count("\n") + 1
                offenders.append("%s:%d %s" % (path.name, line, match.group(0)))
    assert not offenders, "forbidden locator or wait found:\n" + "\n".join(offenders)


def test_suite_locates_only_by_test_id() -> None:
    """Any Playwright locator used must be get_by_test_id."""
    pattern = re.compile(r"\.(locator|get_by_text|get_by_role|get_by_placeholder|get_by_label)\(")
    offenders: list[str] = []
    for path in python_sources():
        text = path.read_text(encoding="utf-8")
        for match in pattern.finditer(text):
            line = text[: match.start()].count("\n") + 1
            offenders.append("%s:%d %s" % (path.name, line, match.group(0)))
    assert not offenders, "non-testid locator:\n" + "\n".join(offenders)


def test_fixtures_are_fabricated() -> None:
    """Fixture identities and names must be obviously fictional."""
    assert MEMBER_MANAGER.user_id == "33333333-3333-4333-8333-333333333333"
    for entry in BASELINE_COMPANIES:
        assert "示例" in entry["name"]
        assert "虚构" in entry["name"]
        assert len(entry["credit_code"]) == 18
    assert BASELINE_SIZE == 3


def test_inventory_and_suite_agree() -> None:
    """The declared test ids and the ones the suite actually uses must match."""
    inventory = json.loads((ROOT / "tests" / "testids" / "testid-inventory.json").read_text(encoding="utf-8"))
    declared = {element["testid"] for page in inventory["pages"] for element in page["elements"]}
    used = set()
    for path in python_sources():
        used.update(re.findall(r'get_by_test_id\(\s*"([^"]+)"', path.read_text(encoding="utf-8")))
    assert used <= declared, "suite uses undeclared test ids: %r" % sorted(used - declared)
    assert len(declared) >= 60


def test_inventory_separates_missing_from_present() -> None:
    """Missing test ids are listed explicitly instead of being silently dropped."""
    inventory = json.loads((ROOT / "tests" / "testids" / "testid-inventory.json").read_text(encoding="utf-8"))
    missing = [element for page in inventory["pages"] for element in page["elements"] if not element["present"]]
    assert missing, "the front-end hand-off list must not be empty"
    for element in missing:
        assert element.get("reason"), "missing entry lacks a reason: %r" % (element,)
        assert element.get("owner") == "前端负责人"


def test_no_secret_like_literals_in_templates() -> None:
    """No agent key, DSN or customer credential may leak into the templates."""
    forbidden = ["cph_", "postgresql://", "postgres://", "password=", "BEGIN PRIVATE KEY"]
    offenders: list[str] = []
    for path in STATIC_DIR.rglob("*"):
        if path.suffix not in {".html", ".js", ".css"}:
            continue
        text = path.read_text(encoding="utf-8")
        for token in forbidden:
            if token in text:
                offenders.append("%s contains %s" % (path.name, token))
    assert not offenders, "\n".join(offenders)


def test_environment_only_configuration() -> None:
    """Settings must come from the environment, never from a checked-in file."""
    text = (ROOT / "app" / "config.py").read_text(encoding="utf-8")
    assert "os.environ.get" in text
    assert not (ROOT / ".env").exists(), ".env must never be committed"

