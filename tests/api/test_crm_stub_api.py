"""Contract tests for the CRM stub, driven through HTTP only.

These pin the behaviour the browser case relies on, and they run in a couple of
seconds, so a regression is located at the API layer before anyone reads a
Playwright trace.
"""
from __future__ import annotations

from typing import Any

import httpx

from tests.fixtures.baseline import BASELINE_COMPANIES, BASELINE_SIZE
from tests.fixtures.settings import MEMBER_MANAGER
from tests.utils.api import ApiClient
from tests.utils.ids import company_name, contact_name, credit_code, phone


def payload(**overrides: Any) -> dict[str, Any]:
    data = {
        "name": company_name(),
        "credit_code": credit_code(),
        "industry_direction": "数字内容",
        "membership_tier": "standard",
        "floor": 6,
    }
    data.update(overrides)
    return data


def test_login_rejects_wrong_password(stub_server: dict[str, str]) -> None:
    client = ApiClient(stub_server["base_url"])
    try:
        with httpx.Client(base_url=stub_server["base_url"]) as raw:
            response = raw.post(
                "/api/auth/login",
                json={"employee_no": MEMBER_MANAGER.employee_no, "password": "wrong"},
            )
        assert response.status_code == 401
    finally:
        client.close()


def test_me_returns_fixture_identity(api: ApiClient) -> None:
    body = api.get("/api/auth/me").json()
    assert body["user_id"] == MEMBER_MANAGER.user_id
    assert body["role"] == "member_manager"


def test_unauthenticated_read_is_refused(stub_server: dict[str, str]) -> None:
    with httpx.Client(base_url=stub_server["base_url"]) as raw:
        assert raw.get("/api/crm/companies").status_code == 401
        assert raw.get("/api/crm/companies/does-not-matter").status_code == 401


def test_baseline_is_idempotent(api: ApiClient) -> None:
    first = api.baseline(BASELINE_COMPANIES)
    second = api.baseline(BASELINE_COMPANIES)
    assert second["created"] == 0
    assert second["total"] == first["total"]
    assert first["total"] >= BASELINE_SIZE


def test_create_company_records_created_by(api: ApiClient) -> None:
    body = payload()
    response = api.post("/api/crm/companies", body)
    assert response.status_code == 201
    created = response.json()
    try:
        fetched = api.company(created["id"])
        assert fetched["created_by"] == MEMBER_MANAGER.user_id
        assert fetched["created_by"] != ""
        assert fetched["name"] == body["name"]
        assert fetched["credit_code"] == body["credit_code"]
        assert fetched["industry_direction"] == body["industry_direction"]
        assert fetched["membership_tier"] == body["membership_tier"]
        assert fetched["floor"] == body["floor"]
        assert fetched["contact_count"] == 0
        assert fetched["decision_maker_count"] == 0
    finally:
        api.soft_delete(created["id"])


def test_missing_credit_code_is_rejected_and_total_is_stable(api: ApiClient) -> None:
    total_before = api.company_total()
    body = payload()
    body.pop("credit_code")
    response = api.post("/api/crm/companies", body)
    assert response.status_code == 422
    errors = response.json()["detail"]["errors"]
    assert [item["field"] for item in errors] == ["credit_code"]
    assert errors[0]["message"] == "请填写统一社会信用代码"
    assert api.company_total() == total_before


def test_blank_credit_code_counts_as_missing(api: ApiClient) -> None:
    total_before = api.company_total()
    response = api.post("/api/crm/companies", payload(credit_code="   "))
    assert response.status_code == 422
    assert api.company_total() == total_before


def test_credit_code_must_be_eighteen_characters(api: ApiClient) -> None:
    total_before = api.company_total()
    response = api.post("/api/crm/companies", payload(credit_code="9133"))
    assert response.status_code == 422
    assert api.company_total() == total_before


def test_duplicate_credit_code_is_rejected(api: ApiClient) -> None:
    first = payload()
    created = api.post("/api/crm/companies", first).json()
    total_before = api.company_total()
    try:
        second = payload(credit_code=first["credit_code"])
        response = api.post("/api/crm/companies", second)
        assert response.status_code == 422
        assert response.json()["detail"]["errors"][0]["field"] == "credit_code"
        assert api.company_total() == total_before
    finally:
        api.soft_delete(created["id"])


def test_two_contacts_one_decision_maker(api: ApiClient) -> None:
    created = api.post("/api/crm/companies", payload()).json()
    try:
        company_id = created["id"]
        first = api.post(
            "/api/crm/companies/%s/contacts" % company_id,
            {"name": contact_name("陈"), "title": "总经理", "phone": phone(), "decision_maker": True},
        )
        second = api.post(
            "/api/crm/companies/%s/contacts" % company_id,
            {"name": contact_name("周"), "title": "行政主管", "phone": phone(), "decision_maker": False},
        )
        assert first.status_code == 201 and second.status_code == 201
        contacts = api.contacts(company_id)
        assert contacts["total"] == 2
        assert contacts["decision_maker_count"] == 1
        detail = api.company(company_id)
        assert detail["contact_count"] == 2
        assert detail["decision_maker_count"] == 1
        flags = sorted(item["decision_maker"] for item in detail["contacts"])
        assert flags == [False, True]
    finally:
        api.soft_delete(created["id"])


def test_second_decision_maker_is_rejected(api: ApiClient) -> None:
    created = api.post("/api/crm/companies", payload()).json()
    try:
        company_id = created["id"]
        api.post(
            "/api/crm/companies/%s/contacts" % company_id,
            {"name": contact_name("陈"), "title": "总经理", "phone": phone(), "decision_maker": True},
        )
        total_before = api.contacts(company_id)["total"]
        response = api.post(
            "/api/crm/companies/%s/contacts" % company_id,
            {"name": contact_name("周"), "title": "副总", "phone": phone(), "decision_maker": True},
        )
        assert response.status_code == 422
        assert response.json()["detail"]["errors"][0]["field"] == "decision_maker"
        assert api.contacts(company_id)["total"] == total_before
    finally:
        api.soft_delete(created["id"])


def test_contact_requires_name_and_title(api: ApiClient) -> None:
    created = api.post("/api/crm/companies", payload()).json()
    try:
        response = api.post("/api/crm/companies/%s/contacts" % created["id"], {})
        assert response.status_code == 422
        fields = [item["field"] for item in response.json()["detail"]["errors"]]
        assert fields == ["name", "title"]
        assert api.contacts(created["id"])["total"] == 0
    finally:
        api.soft_delete(created["id"])


def test_soft_delete_hides_company_from_list_and_total(api: ApiClient) -> None:
    created = api.post("/api/crm/companies", payload()).json()
    total_before = api.company_total()
    api.soft_delete(created["id"])
    assert api.company_total() == total_before - 1
    listed = api.get("/api/crm/companies", q=created["name"], page=1, page_size=50).json()
    assert listed["total"] == 0
    assert api.get("/api/crm/companies/%s" % created["id"]).status_code == 404


def test_search_matches_substring(api: ApiClient) -> None:
    body = payload()
    created = api.post("/api/crm/companies", body).json()
    try:
        found = api.get("/api/crm/companies", q=body["name"][2:12], page=1, page_size=50).json()
        names = [item["name"] for item in found["items"]]
        assert body["name"] in names
        missing = api.get("/api/crm/companies", q="不存在的名称-" + body["credit_code"]).json()
        assert missing["total"] == 0
    finally:
        api.soft_delete(created["id"])


def test_unknown_company_is_404(api: ApiClient) -> None:
    response = api.get("/api/crm/companies/00000000-0000-4000-8000-000000000000")
    assert response.status_code == 404

