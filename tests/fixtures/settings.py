"""Fixture settings shared by the whole suite.

Every value here is fabricated. The member manager is the fixture identity
whose user id AC3 compares against: it is fixed (not random) so the assertion
is an exact equality rather than a non-empty check.
"""
from __future__ import annotations

from dataclasses import dataclass

FIXTURE_ORG_ID = "11111111-1111-4111-8111-111111111111"
FIXTURE_SITE_ID = "22222222-2222-4222-8222-222222222222"


@dataclass(frozen=True)
class MemberManager:
    user_id: str = "33333333-3333-4333-8333-333333333333"
    employee_no: str = "MM-0001"
    password: str = "crm-demo-pass"
    display_name: str = "会员经理（虚构）"


MEMBER_MANAGER = MemberManager()

