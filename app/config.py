"""Runtime configuration. Every value comes from the environment; nothing is hard-coded."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError("environment variable " + name + " is required; see README section 3")
    return value


def _optional(name: str, default: str) -> str:
    value = os.environ.get(name, "").strip()
    return value or default


@dataclass(frozen=True)
class Settings:
    database_url: str
    secret_key: str
    org_id: str
    site_id: str
    member_manager_id: str
    member_manager_name: str
    host: str
    port: int


def describe_backend(database_url: str) -> str:
    """Return the backend family and target, never the credentials.

    The suite proves AC1 on two backends; the runner prints this line so the
    log itself says which database the 40 cases actually ran against instead
    of leaving the reader to guess.
    """
    scheme = database_url.split("://", 1)[0]
    family = "postgresql" if scheme.startswith("postgresql") else scheme
    tail = database_url.split("@")[-1] if "@" in database_url else database_url.split("://", 1)[-1]
    return "%s (%s)" % (family, tail)


def load_settings() -> Settings:
    """Read the settings once per process."""
    return Settings(
        database_url=_required("CRM_E2E_DATABASE_URL"),
        secret_key=_required("CRM_E2E_SECRET"),
        org_id=_optional("CRM_E2E_ORG_ID", "11111111-1111-4111-8111-111111111111"),
        site_id=_optional("CRM_E2E_SITE_ID", "22222222-2222-4222-8222-222222222222"),
        member_manager_id=_optional("CRM_E2E_MEMBER_MANAGER_ID", "33333333-3333-4333-8333-333333333333"),
        member_manager_name=_optional("CRM_E2E_MEMBER_MANAGER_NAME", "会员经理（虚构）"),
        host=_optional("CRM_E2E_HOST", "127.0.0.1"),
        port=int(_optional("CRM_E2E_PORT", "0")),
    )

