"""Audit data-testid coverage and regenerate the hand-off documents.

Three sets are compared:

* the inventory (tests/testids/testid-inventory.json) - what the suite needs;
* the templates (app/static) - what the console actually renders;
* the suite (tests/) - what the suite really locates by test id.

The script fails when the three disagree, so a missing test id can never be
quietly absorbed into a stale document.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "tests" / "testids" / "testid-inventory.json"
STATIC_DIR = ROOT / "app" / "static"
TESTS_DIR = ROOT / "tests"
OUT_DIR = ROOT / "tests" / "testids"

RENDERED_RE = re.compile(r'data-testid="([^"]+)"')
DYNAMIC_RE = re.compile(r'setAttribute\(\s*"data-testid"\s*,\s*"([^"]+)"\)')
LOCATED_RE = re.compile(r'get_by_test_id\(s*"([^"]+)"')


def rendered() -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for path in STATIC_DIR.rglob("*"):
        if path.suffix not in {".html", ".js", ".ts", ".tsx"}:
            continue
        text = path.read_text(encoding="utf-8")
        bucket = found.setdefault(path.relative_to(STATIC_DIR).as_posix(), set())
        bucket.update(RENDERED_RE.findall(text))
        bucket.update(DYNAMIC_RE.findall(text))
    return found


def located() -> set[str]:
    found: set[str] = set()
    for path in TESTS_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        found.update(LOCATED_RE.findall(text))
    return found


def load_inventory() -> dict:
    return json.loads(INVENTORY.read_text(encoding="utf-8"))


def flatten(inventory: dict) -> list[dict]:
    rows: list[dict] = []
    for page in inventory["pages"]:
        for element in page["elements"]:
            rows.append({**element, "page": page["page"]})
    return rows


def audit() -> tuple[list[str], dict]:
    inventory = load_inventory()
    rows = flatten(inventory)
    everything_rendered = set()
    for values in rendered().values():
        everything_rendered.update(values)
    everything_located = located()

    problems: list[str] = []
    for row in rows:
        testid = row["testid"]
        if row["present"] and testid not in everything_rendered:
            problems.append("declared present but not rendered: " + testid)
        if not row["present"] and testid in everything_rendered:
            problems.append("declared missing but rendered: " + testid)
    declared = {row["testid"] for row in rows}
    for testid in sorted(everything_located - declared):
        problems.append("located by the suite but absent from the inventory: " + testid)
    for testid in sorted(everything_rendered - declared):
        problems.append("rendered but absent from the inventory: " + testid)

    stats = {
        "declared": len(rows),
        "present": sum(1 for row in rows if row["present"]),
        "missing": sum(1 for row in rows if not row["present"]),
        "rendered": len(everything_rendered),
        "located": len(everything_located),
        "problems": problems,
    }
    return problems, stats


def write_missing(rows: list[dict]) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    target = OUT_DIR / "DATA_TESTID_MISSING.md"
    missing = [row for row in rows if not row["present"]]
    lines = [
        "# 缺失的 data-testid 清单（交前端负责人）",
        "",
        "本清单由 `scripts/audit_testids.py` 根据 `tests/testids/testid-inventory.json` 生成，",
        "与用例代码中的 `get_by_test_id(...)` 保持一致；数量变化会在测试中失败。",
        "",
        "共 **%d** 条尚未提供，需前端补齐后才能在真实工作台上运行本套用例。" % len(missing),
        "",
        "| # | 页面 | 缺失 testid | 元素 | 用途 | 补齐建议 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for index, row in enumerate(missing, start=1):
        lines.append(
            "| %d | %s | `%s` | %s | %s | %s |"
            % (index, row["page"], row["testid"], row["element"], row["purpose"], row.get("reason", ""))
        )
    lines += [
        "",
        "## 已提供的 testid",
        "",
        "其余 %d 条已在档模板中提供，完整对照见 `DATA_TESTID_INDEX.md`。"
        % (len(rows) - len(missing)),
        "",
    ]
    target.write_text("\n".join(lines), encoding="utf-8")
    return target


def write_index(rows: list[dict]) -> Path:
    target = OUT_DIR / "DATA_TESTID_INDEX.md"
    lines = [
        "# data-testid 对照表",
        "",
        "每一行对应用例中的一处定位；“已提供”表示档模板里存在该属性。",
        "",
        "| 页面 | testid | 元素 | 用途 | 已提供 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            "| %s | `%s` | %s | %s | %s |"
            % (row["page"], row["testid"], row["element"], row["purpose"], "是" if row["present"] else "否")
        )
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def write_contract_list(rows: list[dict]) -> Path:
    """Write the machine-checked test id contract (carrier <-> suite).

    tests/meta/test_testid_contract.py reads this file and fails if a listed id
    stopped being rendered by the carrier pages or stopped being used by the
    suite. That is what keeps "the carrier is not the real front end" honest:
    the risk becomes a table anybody can verify instead of a claim.
    """
    target = ROOT / "docs" / "data-testid-list.md"
    rendered_by = rendered()
    located_by: dict[str, list[str]] = {}
    for path in TESTS_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for testid in LOCATED_RE.findall(text):
            located_by.setdefault(testid, []).append(path.relative_to(ROOT).as_posix())
    present = [row for row in rows if row["present"]]
    lines = [
        "# data-testid 契约清单（载体页面 × 用例）",
        "",
        "本清单由 `scripts/audit_testids.py` 生成，由 `tests/meta/test_testid_contract.py` 逐条校验：",
        "每个 testid 必须在载体页面里真实渲染，且在用例里真实被 `get_by_test_id` 使用。",
        "",
        "共 **%d** 条。" % len(present),
        "",
        "| testid | 页面 | 渲染位置 | 使用位置 |",
        "| --- | --- | --- | --- |",
    ]
    for row in present:
        where = sorted(page for page, ids in rendered_by.items() if row["testid"] in ids)
        used = sorted(set(located_by.get(row["testid"], [])))
        lines.append(
            "| `%s` | %s | %s | %s |"
            % (row["testid"], row["page"],
               ", ".join("`%s`" % item for item in where) or "—",
               ", ".join("`%s`" % item for item in used) or "未被用例使用")
        )
    lines.append("")
    target.write_text("\n".join(lines), encoding="utf-8")
    return target


def main() -> int:
    problems, stats = audit()
    rows = flatten(load_inventory())
    missing_doc = write_missing(rows)
    index_doc = write_index(rows)
    contract_doc = write_contract_list(rows)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print("wrote", missing_doc.relative_to(ROOT).as_posix())
    print("wrote", index_doc.relative_to(ROOT).as_posix())
    print("wrote", contract_doc.relative_to(ROOT).as_posix())
    if problems:
        for problem in problems:
            print("PROBLEM", problem)
        return 1
    print("OK: inventory, templates and suite agree")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

