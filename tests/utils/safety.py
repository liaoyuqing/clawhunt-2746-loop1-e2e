"""Guard rails around the only destructive thing this suite does.

The suite needs an empty database before each run. Dropping tables is safe on
a throw-away file, but CRM_E2E_TEST_DATABASE_URL is an arbitrary connection
string: if somebody points it at a shared or production instance, an
unconditional DROP would destroy data that has nothing to do with this suite.

So every destructive step goes through two gates:

1. **Identity.** The database name must match the reserved test namespace
   (``crm_e2e_test_*`` / ``crm_e2e_evidence_*``), or the operator must set
   CRM_E2E_ALLOW_DESTRUCTIVE=1 to say "yes, this one, I mean it". Otherwise the
   suite refuses to start instead of guessing.
2. **Scope.** Only the two tables this project creates are dropped, child
   before parent, with no CASCADE. A table the suite never created is never
   touched, so an unrelated table in the same database survives the run.
"""
from __future__ import annotations

import os
import re
from typing import Iterable

SAFE_DATABASE = re.compile(r"^crm_e2e_(test|evidence)_[a-z0-9]{6,}$")
ALLOW_VARIABLE = "CRM_E2E_ALLOW_DESTRUCTIVE"

#: Created by this project only. Order matters: the child table goes first so
#: the drop works without CASCADE on databases that enforce the foreign key.
OWNED_TABLES = ("crm_contact", "crm_company")


class DestructiveBlocked(RuntimeError):
    """Raised instead of dropping anything on an unverified database."""


def database_name(url: str) -> str:
    """Return the database name from a SQLAlchemy URL without connecting."""
    tail = url.split("://", 1)[-1]
    tail = tail.split("?", 1)[0].rstrip("/")
    return tail.rsplit("/", 1)[-1] if "/" in tail else ""


def is_sqlite(url: str) -> bool:
    return url.startswith("sqlite")


def check_destructive_allowed(url: str) -> str:
    """Return "namespace" or "override", or raise DestructiveBlocked.

    The message spells out both ways forward, because an operator who hits this
    in CI needs to know whether to rename the database or set the flag - and
    needs to be told, not silently unblocked.
    """
    name = database_name(url)
    if SAFE_DATABASE.match(name):
        return "namespace"
    if os.environ.get(ALLOW_VARIABLE, "").strip() == "1":
        return "override"
    raise DestructiveBlocked(
        "refusing to touch database %r: its name is outside the reserved test namespace "
        "%r. Rename the database (for example crm_e2e_test_abcdef), or set %s=1 to "
        "confirm this really is a disposable instance." % (name, SAFE_DATABASE.pattern, ALLOW_VARIABLE)
    )


def drop_owned_tables(url: str, tables: Iterable[str] = OWNED_TABLES) -> list[str]:
    """Drop only the tables this project owns, after the identity check above."""
    from sqlalchemy import create_engine
    from sqlalchemy import text as sa_text

    mode = check_destructive_allowed(url)
    engine = create_engine(url, future=True)
    dropped: list[str] = []
    try:
        with engine.begin() as connection:
            for table in tables:
                connection.execute(sa_text('DROP TABLE IF EXISTS "' + table + '"'))
                dropped.append(table)
    finally:
        engine.dispose()
    return dropped


def describe(url: str) -> str:
    """Human-readable, credential-free description of the target."""
    dialect = url.split("://", 1)[0]
    name = database_name(url)
    if is_sqlite(url):
        return "sqlite file"
    return "%s database %r" % (dialect, name)
