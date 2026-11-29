"""Produce docs/checks/pg16-run.log: proof that the suite runs on PostgreSQL 16.

The safety review asked whether the stub really honours the project-wide
PostgreSQL 16 convention or merely pretends to behind SQLite. This script
answers with evidence instead of prose. It

  1. connects to CRM_E2E_TEST_DATABASE_URL and prints the server version,
  2. creates the real schema and proves the partial unique index is enforced by
     the server (a second live row with the same org + credit code must be
     rejected), then proves a soft-deleted row does not block the same code,
  3. runs the whole suite against that same database with pytest,
  4. writes everything to docs/checks/pg16-run.log and ends with RESULT=PASS
     or RESULT=FAIL.

Usage::

    set CRM_E2E_TEST_DATABASE_URL=postgresql+psycopg://<user>@<host>:<port>/<db>
    python scripts/pg16_evidence.py
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "docs" / "checks" / "pg16-run.log"
sys.path.insert(0, str(ROOT))


def main() -> int:
    url = os.environ.get("CRM_E2E_TEST_DATABASE_URL", "").strip()
    if not url or url.startswith("sqlite"):
        print("CRM_E2E_TEST_DATABASE_URL must point at the PostgreSQL backend")
        return 2

    from sqlalchemy import text as sa_text
    from sqlalchemy.exc import IntegrityError

    from app.db import Company, build_engine, build_session_factory, create_schema, drop_schema
    from tests.utils.safety import DestructiveBlocked, check_destructive_allowed

    # Same gate as the suite: this script wipes tables in whatever database the
    # operator pointed it at, so the identity check comes before any connection.
    try:
        gate = check_destructive_allowed(url)
    except DestructiveBlocked as exc:
        print("refusing to run: " + str(exc))
        return 3

    engine = build_engine(url)
    factory = build_session_factory(engine)
    drop_schema(engine)
    create_schema(engine)

    lines: list[str] = []
    with engine.connect() as connection:
        version = connection.execute(sa_text("select version()")).scalar_one()
    lines.append("BACKEND=" + url.split("://", 1)[0])
    lines.append("DATABASE_GUARD=" + gate)
    lines.append("SERVER=" + str(version))

    org, site, user = "org-constraint-check", "site-constraint-check", "user-constraint-check"
    session = factory()
    session.add(Company(org_id=org, site_id=site, name="示例约束校验有限公司（虚构）",
                       credit_code="91000000AAAAAAAAAA", industry_direction="智能制造",
                       membership_tier="金牌", floor=7, created_by=user))
    session.commit()
    session.close()

    duplicate_blocked = False
    session = factory()
    try:
        session.add(Company(org_id=org, site_id=site, name="示例重复信用代码有限公司（虚构）",
                            credit_code="91000000AAAAAAAAAA", industry_direction="智能制造",
                            membership_tier="金牌", floor=8, created_by=user))
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        duplicate_blocked = True
        lines.append("UNIQUE_INDEX_ENFORCED=" + str(exc.orig.__class__.__name__))
    finally:
        session.close()

    if not duplicate_blocked:
        lines.append("UNIQUE_INDEX_ENFORCED=NO")
        LOG.write_text("\n".join(lines + ["RESULT=FAIL"]) + "\n", encoding="utf-8")
        print("the partial unique index was not enforced by the server")
        return 1

    # A soft-deleted row must not reserve the code; that is what the
    # "WHERE deleted_at IS NULL" predicate buys us, and SQLite-only reasoning
    # cannot tell you whether the server agrees.
    session = factory()
    row = session.query(Company).filter_by(org_id=org, credit_code="91000000AAAAAAAAAA").one()
    row.deleted_at = row.created_at
    session.commit()
    session.add(Company(org_id=org, site_id=site, name="示例复用信用代码有限公司（虚构）",
                        credit_code="91000000AAAAAAAAAA", industry_direction="智能制造",
                        membership_tier="金牌", floor=9, created_by=user))
    session.commit()
    live = session.query(Company).filter_by(org_id=org).filter(Company.deleted_at.is_(None)).count()
    session.close()
    lines.append("SOFT_DELETE_FREES_CODE=" + str(live == 1))
    drop_schema(engine)
    engine.dispose()

    env = dict(os.environ, CRM_E2E_TEST_DATABASE_URL=url)
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=short"],
        cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    lines.append("PYTEST_EXIT=" + str(completed.returncode))
    lines.extend(output.rstrip().splitlines())
    lines.append("RESULT=" + ("PASS" if completed.returncode == 0 else "FAIL"))
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:4]))
    print(lines[-1])
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
