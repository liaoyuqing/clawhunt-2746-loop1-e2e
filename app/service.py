"""Business rules for the S2-CRM slice.

The real S2-CRM ticket owns these rules; this module reproduces only what the
loop-1 end-to-end case exercises, so the case can run before S2-CRM lands.
The swap-over point is documented in README section 6.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .db import Company, Contact, new_id

CREDIT_CODE_RE = re.compile(r"^[0-9A-Z]{18}$")
TIERS = ("basic", "standard", "premium", "platinum")


class ValidationFailed(Exception):
    """Raised when a submitted field breaks a server-side rule."""

    def __init__(self, errors: list[dict[str, str]]) -> None:
        super().__init__("validation failed")
        self.errors = errors


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _contacts_of(company: Company) -> list:
    """Relationships are declared lazy="selectin"; a just-flushed instance may
    still hold None, so every read goes through this helper."""
    return list(company.contacts or [])


def iso(value: Optional[datetime]) -> Optional[str]:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def validate_company_payload(payload: dict[str, Any]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    name = str(payload.get("name") or "").strip()
    if not name:
        errors.append({"field": "name", "message": "请填写企业名称"})
    elif len(name) > 128:
        errors.append({"field": "name", "message": "企业名称不得超过 128 个字符"})
    credit = str(payload.get("credit_code") or "").strip().upper()
    if not credit:
        errors.append({"field": "credit_code", "message": "请填写统一社会信用代码"})
    elif not CREDIT_CODE_RE.match(credit):
        errors.append({"field": "credit_code", "message": "统一社会信用代码应为 18 位大写字母或数字"})
    industry = str(payload.get("industry_direction") or "").strip()
    if not industry:
        errors.append({"field": "industry_direction", "message": "请选择产业方向"})
    tier = str(payload.get("membership_tier") or "").strip()
    if not tier:
        errors.append({"field": "membership_tier", "message": "请选择会籍档位"})
    elif tier not in TIERS:
        errors.append({"field": "membership_tier", "message": "会籍档位不在允许范围内"})
    floor_raw = payload.get("floor")
    if floor_raw is None or str(floor_raw).strip() == "":
        errors.append({"field": "floor", "message": "请填写入驻楼层"})
    else:
        try:
            floor = int(str(floor_raw).strip())
            if floor < 1 or floor > 60:
                errors.append({"field": "floor", "message": "入驻楼层应在 1–60 之间"})
        except ValueError:
            errors.append({"field": "floor", "message": "入驻楼层应为整数"})
    return errors


def company_to_dict(company: Company, with_contacts: bool = True) -> dict[str, Any]:
    contacts = [contact_to_dict(item) for item in _contacts_of(company) if item.deleted_at is None]
    payload: dict[str, Any] = {
        "id": company.id,
        "org_id": company.org_id,
        "site_id": company.site_id,
        "name": company.name,
        "credit_code": company.credit_code,
        "industry_direction": company.industry_direction,
        "membership_tier": company.membership_tier,
        "floor": company.floor,
        "created_at": iso(company.created_at),
        "created_by": company.created_by,
        "updated_at": iso(company.updated_at),
        "contact_count": len(contacts),
        "decision_maker_count": sum(1 for item in contacts if item["decision_maker"]),
    }
    if with_contacts:
        payload["contacts"] = contacts
    return payload


def contact_to_dict(contact: Contact) -> dict[str, Any]:
    return {
        "id": contact.id,
        "company_id": contact.company_id,
        "name": contact.name,
        "title": contact.title,
        "phone": contact.phone,
        "decision_maker": bool(contact.decision_maker),
        "created_at": iso(contact.created_at),
        "created_by": contact.created_by,
    }


def count_companies(session: Session, org_id: str) -> int:
    stmt = select(func.count()).select_from(Company).where(
        Company.org_id == org_id, Company.deleted_at.is_(None)
    )
    return int(session.execute(stmt).scalar_one())


def find_active_company(session: Session, org_id: str, company_id: str) -> Optional[Company]:
    stmt = select(Company).where(
        Company.id == company_id,
        Company.org_id == org_id,
        Company.deleted_at.is_(None),
    )
    return session.execute(stmt).scalars().first()


def find_by_credit_code(session: Session, org_id: str, credit_code: str) -> Optional[Company]:
    stmt = select(Company).where(
        Company.org_id == org_id,
        Company.credit_code == credit_code,
        Company.deleted_at.is_(None),
    )
    return session.execute(stmt).scalars().first()


def create_company(session: Session, payload: dict[str, Any], ctx: dict[str, str]) -> dict[str, Any]:
    errors = validate_company_payload(payload)
    if errors:
        raise ValidationFailed(errors)
    credit = str(payload["credit_code"]).strip().upper()
    if find_by_credit_code(session, ctx["org_id"], credit) is not None:
        raise ValidationFailed(
            [{"field": "credit_code", "message": "该统一社会信用代码已存在"}]
        )
    company = Company(
        id=new_id(),
        org_id=ctx["org_id"],
        site_id=ctx["site_id"],
        name=str(payload["name"]).strip(),
        credit_code=credit,
        industry_direction=str(payload["industry_direction"]).strip(),
        membership_tier=str(payload["membership_tier"]).strip(),
        floor=int(str(payload["floor"]).strip()),
        created_by=ctx["user_id"],
        updated_at=_now(),
    )
    session.add(company)
    session.commit()
    session.refresh(company)
    return company_to_dict(company)


def search_companies(session: Session, org_id: str, query: str, page: int, page_size: int) -> dict[str, Any]:
    base = select(Company).where(Company.org_id == org_id, Company.deleted_at.is_(None))
    if query.strip():
        base = base.where(Company.name.contains(query.strip()))
    total = int(session.execute(select(func.count()).select_from(base.subquery())).scalar_one())
    rows = session.execute(
        base.order_by(Company.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).scalars().all()
    return {
        "items": [company_to_dict(row, with_contacts=False) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def create_contact(session: Session, company: Company, payload: dict[str, Any], ctx: dict[str, str]) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    name = str(payload.get("name") or "").strip()
    if not name:
        errors.append({"field": "name", "message": "请填写联系人姓名"})
    title = str(payload.get("title") or "").strip()
    if not title:
        errors.append({"field": "title", "message": "请填写联系人职务"})
    phone = str(payload.get("phone") or "").strip()
    if phone and not re.match(r"^1[0-9]{10}$", phone):
        errors.append({"field": "phone", "message": "联系电话应为 11 位手机号"})
    if errors:
        raise ValidationFailed(errors)
    wants_decision = bool(payload.get("decision_maker"))
    if wants_decision:
        existing = [
            item for item in _contacts_of(company)
            if item.deleted_at is None and item.decision_maker
        ]
        if existing:
            raise ValidationFailed([{"field": "decision_maker", "message": "该企业已有决策人，请先取消原决策人标记"}])
    contact = Contact(
        id=new_id(),
        org_id=ctx["org_id"],
        site_id=ctx["site_id"],
        company_id=company.id,
        name=name,
        title=title,
        phone=phone,
        decision_maker=wants_decision,
        created_by=ctx["user_id"],
        updated_at=_now(),
    )
    session.add(contact)
    company.updated_at = _now()
    session.commit()
    session.refresh(company)
    return contact_to_dict(contact)


def ensure_baseline(session: Session, ctx: dict[str, str], fixtures: list[dict[str, Any]]) -> dict[str, Any]:
    """Load the baseline scenario idempotently; a second call adds nothing."""
    created = 0
    for fixture in fixtures:
        if find_by_credit_code(session, ctx["org_id"], fixture["credit_code"]) is None:
            session.add(
                Company(
                    id=new_id(),
                    org_id=ctx["org_id"],
                    site_id=ctx["site_id"],
                    name=fixture["name"],
                    credit_code=fixture["credit_code"],
                    industry_direction=fixture["industry_direction"],
                    membership_tier=fixture["membership_tier"],
                    floor=fixture["floor"],
                    created_by=ctx["user_id"],
                    updated_at=_now(),
                )
            )
            created += 1
    session.commit()
    return {"created": created, "total": count_companies(session, ctx["org_id"])}


def soft_delete_company(session: Session, company: Company, ctx: dict[str, str]) -> None:
    stamp = _now()
    company.deleted_at = stamp
    company.updated_at = stamp
    for contact in _contacts_of(company):
        if contact.deleted_at is None:
            contact.deleted_at = stamp
    session.commit()

