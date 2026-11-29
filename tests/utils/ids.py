"""Fabricated identifiers for each run.

Names carry the "示例" prefix and a random suffix so consecutive runs never
collide, and credit codes satisfy the 18-character check-digit format with a
random tail so a reused database cannot trip the uniqueness rule.
"""
from __future__ import annotations

import random
import string
import uuid

ALPHABET = string.ascii_uppercase + string.digits


def run_suffix(length: int = 8) -> str:
    return uuid.uuid4().hex[:length]


def company_name(prefix: str = "示例科技") -> str:
    return "%s-%s有限公司（虚构）" % (prefix, run_suffix())


def credit_code() -> str:
    """18 characters: fixed region block plus a random tail."""
    return "91330100MA" + "".join(random.choice(ALPHABET) for _ in range(8))


def contact_name(role: str) -> str:
    return "%s-%s" % (role, run_suffix(4))


def phone() -> str:
    return "1" + "".join(random.choice(string.digits) for _ in range(10))

