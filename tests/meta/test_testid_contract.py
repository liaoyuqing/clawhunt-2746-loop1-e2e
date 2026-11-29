"""The test id contract: carrier pages <-> suite.

The end-to-end console in app/static is a carrier, not the S2-CRM front end.
This file makes the difference checkable instead of arguable: every test id in
docs/data-testid-list.md must still be rendered by the carrier *and* still be
used by a case. Regenerate the list with scripts/audit_testids.py after any
change; a stale list fails here, so it cannot rot quietly.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "docs" / "data-testid-list.md"
TESTS_DIR = ROOT / "tests"
STATIC_DIR = ROOT / "app" / "static"

ROW = re.compile(r"^\| `([^`]+)` \|")
RENDERED = re.compile(r'data-testid="([^"]+)"')
DYNAMIC = re.compile(r'setAttribute\(\s*"data-testid"\s*,\s*"([^"]+)"\)')
LOCATED = re.compile(r'get_by_test_id\(\s*"([^"]+)"')


def contract_ids() -> list[str]:
    ids: list[str] = []
    for line in CONTRACT.read_text(encoding="utf-8").splitlines():
        match = ROW.match(line)
        if match:
            ids.append(match.group(1))
    return ids


def rendered_ids() -> set[str]:
    found: set[str] = set()
    for path in STATIC_DIR.rglob("*"):
        if path.suffix not in {".html", ".js", ".css"}:
            continue
        text = path.read_text(encoding="utf-8")
        found.update(RENDERED.findall(text))
        found.update(DYNAMIC.findall(text))
    return found


def used_ids() -> set[str]:
    found: set[str] = set()
    for path in TESTS_DIR.rglob("*.py"):
        found.update(LOCATED.findall(path.read_text(encoding="utf-8")))
    return found


def test_contract_is_not_empty() -> None:
    """A contract that lists nothing would pass vacuously."""
    ids = contract_ids()
    assert len(ids) >= 50, "contract list looks truncated: %d ids" % len(ids)


def test_every_contract_id_is_rendered() -> None:
    """The carrier must actually render what the contract promises."""
    rendered = rendered_ids()
    missing = [testid for testid in contract_ids() if testid not in rendered]
    assert not missing, "declared in the contract but not rendered: %r" % missing


def test_every_contract_id_is_used_by_a_case() -> None:
    """The suite must really locate each id, not merely know its name."""
    used = used_ids()
    unused = [testid for testid in contract_ids() if testid not in used]
    assert not unused, "declared in the contract but never used: %r" % unused


def test_contract_has_no_duplicates() -> None:
    ids = contract_ids()
    duplicates = sorted({testid for testid in ids if ids.count(testid) > 1})
    assert not duplicates, "duplicate rows: %r" % duplicates
