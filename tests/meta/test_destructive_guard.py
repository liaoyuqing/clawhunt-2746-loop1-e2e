"""Proof that the suite cannot destroy a database it was not meant to touch.

The reviewer objected that CRM_E2E_TEST_DATABASE_URL is an arbitrary
connection string and the suite used to drop tables on whatever it named. The
gate in tests/utils/safety.py is the fix; these cases are what keep the fix
from regressing quietly.

Every case here works on a throw-away SQLite file, because the point is the
gate, not the engine: the gate reads a URL, and a URL is all it needs.
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy import text as sa_text

from tests.utils.safety import (
    ALLOW_VARIABLE,
    DestructiveBlocked,
    check_destructive_allowed,
    database_name,
    drop_owned_tables,
    is_sqlite,
)


def _url(name: str) -> str:
    return "sqlite:///" + name


def _scratch(tmp_path, name: str) -> str:
    return _url(str(tmp_path / (name + ".db")).replace("\\", "/"))


def test_database_name_is_parsed_without_connecting() -> None:
    """The gate must work on the URL alone: no connection, no DDL."""
    assert database_name("postgresql+psycopg://user@host:55435/crm_e2e_test_abc123") == "crm_e2e_test_abc123"
    assert database_name("postgresql://user@host/db?sslmode=disable") == "db"
    assert database_name("sqlite:///tmp/x/e2e.db") == "e2e.db"


def test_reserved_namespace_and_override_are_the_only_ways_through(tmp_path) -> None:
    """Two doors: the reserved name, or an explicit operator override."""
    allowed = "postgresql+psycopg://user@host:55435/crm_e2e_test_abc123"
    assert check_destructive_allowed(allowed) == "namespace"
    assert check_destructive_allowed("postgresql://user@host/crm_e2e_evidence_xyz987") == "namespace"

    blocked = "postgresql://user@host:5432/production_crm"
    with pytest.raises(DestructiveBlocked) as raised:
        check_destructive_allowed(blocked)
    assert "production_crm" in str(raised.value)
    assert ALLOW_VARIABLE in str(raised.value), "the error must say how to proceed"


def test_a_realistic_shared_database_name_is_refused() -> None:
    """Names that look like somebody else's data must not slip through."""
    for name in ("postgres", "crm", "crm_e2e", "crm_e2e_test", "test", "crm_e2e_test_ab"):
        with pytest.raises(DestructiveBlocked):
            check_destructive_allowed("postgresql://user@host:5432/" + name)


def test_override_lets_a_deliberate_run_through(monkeypatch) -> None:
    """An operator can still say yes, and says it explicitly."""
    monkeypatch.setenv(ALLOW_VARIABLE, "1")
    assert check_destructive_allowed("postgresql://user@host:5432/postgres") == "override"


def test_override_value_must_be_exactly_one(monkeypatch) -> None:
    """Truthy is not good enough: only an unambiguous yes counts."""
    for value in ("", "0", "true", "yes please"):
        monkeypatch.setenv(ALLOW_VARIABLE, value)
        with pytest.raises(DestructiveBlocked):
            check_destructive_allowed("postgresql://user@host:5432/postgres")


def test_refused_database_is_left_completely_untouched(tmp_path) -> None:
    """The refusal happens before the first connection, not after a drop."""
    path = tmp_path / "shared.db"
    engine = create_engine(_url(str(path).replace("\\", "/")), future=True)
    with engine.begin() as connection:
        connection.execute(sa_text("CREATE TABLE unrelated (id INTEGER PRIMARY KEY, payload TEXT)"))
        connection.execute(sa_text("INSERT INTO unrelated (payload) VALUES ('keep me')"))
    engine.dispose()

    with pytest.raises(DestructiveBlocked):
        drop_owned_tables(_url(str(path).replace("\\", "/")))

    engine = create_engine(_url(str(path).replace("\\", "/")), future=True)
    with engine.connect() as connection:
        payload = connection.execute(sa_text("SELECT payload FROM unrelated")).scalar_one()
        tables = set(inspect(connection).get_table_names())
    engine.dispose()
    assert payload == "keep me"
    assert "unrelated" in tables


def test_only_owned_tables_are_dropped(monkeypatch, tmp_path) -> None:
    """With the gate open, an unrelated table still survives the run."""
    monkeypatch.setenv(ALLOW_VARIABLE, "1")
    path = str(tmp_path / "mixed.db").replace("\\", "/")
    engine = create_engine(_url(path), future=True)
    with engine.begin() as connection:
        connection.execute(sa_text("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)"))
        connection.execute(sa_text("CREATE TABLE crm_company (id TEXT PRIMARY KEY)"))
        connection.execute(sa_text("CREATE TABLE crm_contact (id TEXT PRIMARY KEY)"))
    engine.dispose()

    dropped = drop_owned_tables(_url(path))
    assert dropped == ["crm_contact", "crm_company"], "child table must go first, and only these"

    engine = create_engine(_url(path), future=True)
    with engine.connect() as connection:
        tables = set(inspect(connection).get_table_names())
    engine.dispose()
    assert "unrelated" in tables, "a table this project did not create must never be dropped"
    assert "crm_company" not in tables
    assert "crm_contact" not in tables


def test_sqlite_and_server_backends_are_told_apart() -> None:
    """The SQLite default must bypass the gate, server backends must not."""
    assert is_sqlite("sqlite:///tmp/e2e.db")
    assert not is_sqlite("postgresql+psycopg://user@host:55435/crm_e2e_test_abc123")


def test_gate_message_names_the_database_but_no_credentials() -> None:
    """A refusal ends up in CI logs, so it must not echo the password."""
    secret = "sup3r-s3cret-" + uuid.uuid4().hex[:8]
    url = "postgresql+psycopg://member:" + secret + "@db.internal:5432/orders"
    with pytest.raises(DestructiveBlocked) as raised:
        check_destructive_allowed(url)
    message = str(raised.value)
    assert "orders" in message
    assert secret not in message
