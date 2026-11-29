"""The baseline scenario: a small, fixed set of fabricated member companies."""
from __future__ import annotations

BASELINE_COMPANIES = [
    {
        "name": "示例徽记联合有限公司（虚构）",
        "credit_code": "91330100MA2A0001XA",
        "industry_direction": "数字内容",
        "membership_tier": "standard",
        "floor": 3,
    },
    {
        "name": "示例集成电路有限公司（虚构）",
        "credit_code": "91330100MA2A0002XB",
        "industry_direction": "智能制造",
        "membership_tier": "premium",
        "floor": 5,
    },
    {
        "name": "示例文旅创意有限公司（虚构）",
        "credit_code": "91330100MA2A0003XC",
        "industry_direction": "文旅创意",
        "membership_tier": "basic",
        "floor": 2,
    },
]

BASELINE_SIZE = len(BASELINE_COMPANIES)

