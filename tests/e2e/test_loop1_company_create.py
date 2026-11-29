"""Loop 1: create a member company and two contacts from the employee console.

Acceptance criteria covered here:

* AC1 - the positive scenario passes three consecutive runs (three independent
  but structurally identical tests below, each with its own data and cleanup);
* AC2 - the negative case (credit code missing) fails the save, shows the
  required-field message, and leaves the company total unchanged, plus the
  reverse control that a filled credit code does add exactly one row;
* AC3 - GET /api/crm/companies/{id} reports created_by equal to the member
  manager fixture user id, and the remaining fields match the input.
"""
from __future__ import annotations

from typing import Any, Callable

import pytest
from playwright.sync_api import Page, expect

from tests.fixtures.settings import MEMBER_MANAGER
from tests.utils import flow
from tests.utils.api import ApiClient
from tests.utils.ids import company_name, contact_name, credit_code, phone

INDUSTRY = "数字内容"
TIER = "premium"
FLOOR = "7"


def build_company() -> dict[str, Any]:
    return {
        "name": company_name(),
        "credit_code": credit_code(),
        "industry_direction": INDUSTRY,
        "membership_tier": TIER,
        "floor": FLOOR,
    }


def build_contacts() -> list[dict[str, Any]]:
    return [
        {
            "name": contact_name("陈"),
            "title": "总经理",
            "phone": phone(),
            "decision_maker": True,
        },
        {
            "name": contact_name("周"),
            "title": "行政主管",
            "phone": phone(),
            "decision_maker": False,
        },
    ]


def run_positive_scenario(
    page: Page,
    api: ApiClient,
    created: list[str],
    record: Callable[..., None],
    round_no: int,
) -> dict[str, Any]:
    """Create a company with two contacts and assert the whole loop."""
    company = build_company()
    contacts = build_contacts()

    flow.open_list(page)
    total_before = flow.read_total(page)
    assert total_before == api.company_total()

    company_id = flow.create_company_via_ui(page, company)
    created.append(company_id)

    expect(page.get_by_test_id("company-detail-name")).to_have_text(company["name"])
    record("company_created", round_no, company_id, company["name"])

    for contact in contacts:
        flow.add_contact_via_ui(page, contact)

    expect(page.get_by_test_id("contact-total-count")).to_have_text("2")
    rows = page.get_by_test_id("contact-row")
    expect(rows).to_have_count(2)
    decision_rows = page.get_by_test_id("contact-row").filter(
        has=page.get_by_test_id("contact-decision-badge").filter(has_text="决策人")
    )
    expect(decision_rows).to_have_count(1)

    page.reload()
    expect(page.get_by_test_id("company-detail-page")).to_be_visible()
    expect(page.get_by_test_id("contact-row")).to_have_count(2)
    expect(page.get_by_test_id("company-detail-contact-count")).to_have_text("2")

    flow.open_list(page)
    expect(page.get_by_test_id("company-total-count")).to_have_text(str(total_before + 1))
    flow.search_company(page, company["name"])
    row = flow.row_for(page, company["name"])
    expect(row).to_have_count(1)
    expect(row.first.get_by_test_id("company-row-name")).to_have_text(company["name"])
    row.first.get_by_test_id("company-row-detail-link").click()
    expect(page.get_by_test_id("company-detail-page")).to_be_visible()

    payload = api.company(company_id)
    assert payload["id"] == company_id
    assert payload["name"] == company["name"]
    assert payload["credit_code"] == company["credit_code"]
    assert payload["industry_direction"] == company["industry_direction"]
    assert payload["membership_tier"] == company["membership_tier"]
    assert payload["floor"] == int(company["floor"])
    assert payload["created_by"] == MEMBER_MANAGER.user_id, (
        "created_by %r is not the member manager fixture %r"
        % (payload["created_by"], MEMBER_MANAGER.user_id)
    )
    assert payload["contact_count"] == 2
    assert payload["decision_maker_count"] == 1
    assert [item["decision_maker"] for item in payload["contacts"]].count(True) == 1

    contact_payload = api.contacts(company_id)
    assert contact_payload["total"] == 2
    assert contact_payload["decision_maker_count"] == 1
    assert sorted(item["title"] for item in contact_payload["items"]) == sorted(
        item["title"] for item in contacts
    )

    record(
        "assertion_summary",
        round_no,
        company_id,
        {"created_by": payload["created_by"], "contacts": payload["contact_count"],
         "decision_makers": payload["decision_maker_count"], "total_after": total_before + 1},
    )
    return {"company": company, "contacts": contacts, "company_id": company_id}


def test_loop1_company_create_round1(
    page: Page, api: ApiClient, cleanup: list[str], record: Callable[..., None], baseline: dict[str, Any]
) -> None:
    """AC1, run 1 of 3."""
    assert baseline["total"] >= 3
    result = run_positive_scenario(page, api, cleanup, record, 1)
    assert result["company"]["name"].startswith("示例")


def test_loop1_company_create_round2(
    page: Page, api: ApiClient, cleanup: list[str], record: Callable[..., None], baseline: dict[str, Any]
) -> None:
    """AC1, run 2 of 3: must not depend on anything run 1 left behind."""
    assert baseline["total"] >= 3
    result = run_positive_scenario(page, api, cleanup, record, 2)
    assert result["company"]["name"].startswith("示例")


def test_loop1_company_create_round3(
    page: Page, api: ApiClient, cleanup: list[str], record: Callable[..., None], baseline: dict[str, Any]
) -> None:
    """AC1, run 3 of 3."""
    assert baseline["total"] >= 3
    result = run_positive_scenario(page, api, cleanup, record, 3)
    assert result["company"]["name"].startswith("示例")


def test_negative_credit_code_required_keeps_total(
    page: Page, api: ApiClient, cleanup: list[str], record: Callable[..., None]
) -> None:
    """AC2: saving without a credit code fails, warns, and adds nothing."""
    company = build_company()

    flow.open_list(page)
    total_before = flow.read_total(page)
    api_total_before = api.company_total()
    assert total_before == api_total_before

    flow.open_create_form(page)
    flow.fill_company_form(page, company, skip=("credit_code",))
    flow.submit_company_form(page)

    error = page.get_by_test_id("company-credit-code-error")
    expect(error).to_be_visible()
    expect(error).to_have_text("请填写统一社会信用代码")
    expect(page.get_by_test_id("company-create-page")).to_be_visible()
    assert "/crm/companies/new" in page.url

    flow.open_list(page)
    expect(page.get_by_test_id("company-total-count")).to_have_text(str(total_before))
    assert api.company_total() == api_total_before
    flow.search_company(page, company["name"])
    expect(flow.row_for(page, company["name"])).to_have_count(0)
    # A rejected save must not be partially written under the company's name
    # or its credit code - the total is the headline, these are the detail.
    flow.search_company(page, company["credit_code"])
    expect(page.get_by_test_id("company-row")).to_have_count(0)
    record("negative_case", 0, None, {"total_before": total_before, "total_after": api_total_before})

    flow.open_create_form(page)
    flow.fill_company_form(page, company)
    flow.submit_company_form(page)
    page.wait_for_url("**/crm/companies/*")
    company_id = page.url.rstrip("/").rsplit("/", 1)[-1]
    cleanup.append(company_id)
    flow.open_list(page)
    expect(page.get_by_test_id("company-total-count")).to_have_text(str(total_before + 1))
    assert api.company_total() == api_total_before + 1
    record("reverse_control", 0, company_id, {"total_after": api_total_before + 1})


@pytest.mark.parametrize(
    "missing_field,error_testid,message",
    [
        ("name", "company-name-error", "请填写企业名称"),
        ("credit_code", "company-credit-code-error", "请填写统一社会信用代码"),
        ("industry_direction", "company-industry-error", "请选择产业方向"),
        ("membership_tier", "company-tier-error", "请选择会籍档位"),
        ("floor", "company-floor-error", "请填写入驻楼层"),
    ],
)
def test_negative_each_required_field(
    page: Page, api: ApiClient, missing_field: str, error_testid: str, message: str
) -> None:
    """AC2 family: every required field blocks the save and points at itself."""
    company = build_company()
    api_total_before = api.company_total()
    flow.open_list(page)
    flow.open_create_form(page)
    flow.fill_company_form(page, company, skip=(missing_field,))
    flow.submit_company_form(page)
    expect(page.get_by_test_id(error_testid)).to_have_text(message)
    # The other four must stay clean: a form that shows every message at once
    # would also satisfy the line above, and would not be the spec's behaviour.
    flow.assert_only_error_shown(page, missing_field)
    assert api.company_total() == api_total_before


def test_credit_code_format_rejected(page: Page, api: ApiClient) -> None:
    """A 18-character rule guards the credit code beyond mere presence."""
    company = build_company()
    company["credit_code"] = "12345"
    api_total_before = api.company_total()
    flow.open_list(page)
    flow.open_create_form(page)
    flow.fill_company_form(page, company)
    flow.submit_company_form(page)
    expect(page.get_by_test_id("company-credit-code-error")).to_be_visible()
    assert api.company_total() == api_total_before


def test_duplicate_credit_code_rejected(page: Page, api: ApiClient, cleanup: list[str]) -> None:
    """The second company with the same credit code never reaches the list."""
    first = build_company()
    flow.open_list(page)
    flow.create_company_via_ui(page, first)
    first_id = page.url.rstrip("/").rsplit("/", 1)[-1]
    cleanup.append(first_id)

    total_before = api.company_total()
    duplicate = build_company()
    duplicate["credit_code"] = first["credit_code"]
    flow.open_list(page)
    flow.open_create_form(page)
    flow.fill_company_form(page, duplicate)
    flow.submit_company_form(page)
    expect(page.get_by_test_id("company-credit-code-error")).to_be_visible()
    assert api.company_total() == total_before


def test_api_contract_created_by_and_fields(page: Page, api: ApiClient, cleanup: list[str]) -> None:
    """AC3 on its own: the API is the source of truth, not the rendered page."""
    company = build_company()
    flow.open_list(page)
    company_id = flow.create_company_via_ui(page, company)
    cleanup.append(company_id)

    payload = api.company(company_id)
    assert payload["created_by"] == MEMBER_MANAGER.user_id
    assert payload["org_id"] == "11111111-1111-4111-8111-111111111111"
    assert payload["site_id"] == "22222222-2222-4222-8222-222222222222"
    assert payload["name"] == company["name"]
    assert payload["floor"] == int(company["floor"])


def test_contacts_two_with_single_decision_maker(
    page: Page, api: ApiClient, cleanup: list[str]
) -> None:
    """The detail page and the API agree on count and on the decision flag."""
    company = build_company()
    contacts = build_contacts()
    flow.open_list(page)
    company_id = flow.create_company_via_ui(page, company)
    cleanup.append(company_id)
    for contact in contacts:
        flow.add_contact_via_ui(page, contact)

    page.reload()
    expect(page.get_by_test_id("contact-row")).to_have_count(2)
    badges = page.get_by_test_id("contact-decision-badge")
    expect(badges).to_have_count(2)
    labels = [badges.nth(i).inner_text().strip() for i in range(2)]
    assert labels.count("决策人") == 1
    payload = api.contacts(company_id)
    assert payload["total"] == 2
    assert payload["decision_maker_count"] == 1


def test_contact_form_validates_name_and_title(
    page: Page, api: ApiClient, cleanup: list[str]
) -> None:
    """Contact level validation keeps the contact count honest."""
    company = build_company()
    flow.open_list(page)
    company_id = flow.create_company_via_ui(page, company)
    cleanup.append(company_id)
    page.get_by_test_id("contact-submit-button").click()
    expect(page.get_by_test_id("contact-name-error")).to_have_text("请填写联系人姓名")
    expect(page.get_by_test_id("contact-title-error")).to_have_text("请填写联系人职务")
    assert api.contacts(company_id)["total"] == 0


def test_refresh_keeps_contacts(page: Page, api: ApiClient, cleanup: list[str]) -> None:
    """Persistence after a reload, which the scenario explicitly requires."""
    company = build_company()
    contacts = build_contacts()
    flow.open_list(page)
    company_id = flow.create_company_via_ui(page, company)
    cleanup.append(company_id)
    for contact in contacts:
        flow.add_contact_via_ui(page, contact)
    page.reload()
    page.wait_for_load_state("load")
    expect(page.get_by_test_id("company-detail-contact-count")).to_have_text("2")
    expect(page.get_by_test_id("contact-decision-maker-checkbox")).not_to_be_checked()


def test_search_by_partial_name(page: Page, api: ApiClient, cleanup: list[str]) -> None:
    """The list search matches a substring of the created name."""
    company = build_company()
    flow.open_list(page)
    company_id = flow.create_company_via_ui(page, company)
    cleanup.append(company_id)
    flow.open_list(page)
    flow.search_company(page, company["name"][:9])
    expect(flow.row_for(page, company["name"])).to_have_count(1)
    flow.search_company(page, "未存在的企业名-%s" % company["credit_code"])
    expect(page.get_by_test_id("company-row")).to_have_count(0)
    expect(page.get_by_test_id("company-list-empty")).to_be_visible()


def test_deleted_company_leaves_the_list(
    page: Page, api: ApiClient
) -> None:
    """Soft delete removes the row from both the list and the API total."""
    company = build_company()
    flow.open_list(page)
    company_id = flow.create_company_via_ui(page, company)
    total_before = api.company_total()
    api.soft_delete(company_id)
    assert api.company_total() == total_before - 1
    flow.open_list(page)
    flow.search_company(page, company["name"])
    expect(page.get_by_test_id("company-row")).to_have_count(0)


def test_unauthenticated_redirects_to_login(playwright_browser, stub_server) -> None:
    """Without the login cookie the console refuses to render."""
    context = playwright_browser.new_context(base_url=stub_server["base_url"])
    page = context.new_page()
    page.goto("/crm/companies")
    page.wait_for_url("**/crm/login**")
    expect(page.get_by_test_id("login-page")).to_be_visible()
    context.close()


def test_detail_card_shows_what_was_saved(page: Page, api: ApiClient, cleanup: list[str]) -> None:
    """The detail card is the thing the member manager actually looks at.

    AC3 is asserted on the API, but a page that renders the wrong field would
    pass that and still be wrong for the user, so each rendered value is
    compared with the same value read back from the API.
    """
    company = build_company()
    flow.open_list(page)
    company_id = flow.create_company_via_ui(page, company)
    cleanup.append(company_id)

    payload = api.company(company_id)
    assert flow.read_detail(page, "id") == payload["id"] == company_id
    assert flow.read_detail(page, "credit-code") == company["credit_code"]
    assert flow.read_detail(page, "industry") == INDUSTRY
    assert flow.read_detail(page, "floor") == company["floor"]
    # The tier is stored as a code and rendered as a label, so the assertion
    # is against the label the select offered, not the stored value.
    assert flow.read_detail(page, "tier") == flow.TIER_LABEL[TIER]
    # created_by is stored as the member manager's user id, and the card must
    # render exactly that id: AC3 is about the identity being carried through
    # the whole path, so an empty slot or a display name here would both be
    # wrong (the id is the only value that can be compared exactly).
    assert flow.read_detail(page, "created-by") == MEMBER_MANAGER.user_id


def test_create_form_starts_clean_and_keeps_input_after_rejection(
    page: Page, api: ApiClient, cleanup: list[str]
) -> None:
    """Errors are cleared on a fresh form and do not survive a fixed save."""
    company = build_company()
    flow.open_list(page)
    flow.open_create_form(page)
    flow.assert_all_field_errors_empty(page)
    expect(page.get_by_test_id("company-name-input")).to_have_value("")

    flow.fill_company_form(page, company, skip=("credit_code",))
    flow.submit_company_form(page)
    expect(page.get_by_test_id("company-credit-code-error")).to_have_text("请填写统一社会信用代码")
    # Everything else the user typed must survive the rejection: retyping a
    # five-field form because of one missing code is the classic bad outcome.
    expect(page.get_by_test_id("company-name-input")).to_have_value(company["name"])
    expect(page.get_by_test_id("company-floor-input")).to_have_value(company["floor"])

    total_before = api.company_total()
    flow.fill_company_form(page, company)
    flow.submit_company_form(page)
    page.wait_for_url("**/crm/companies/*")
    cleanup.append(page.url.rstrip("/").rsplit("/", 1)[-1])
    assert api.company_total() == total_before + 1


def test_company_business_error_surfaces_without_navigating(
    page: Page, api: ApiClient, cleanup: list[str]
) -> None:
    """A duplicate credit code is a business error, not a field format error.

    The form must stay put and say something; silently redirecting would look
    like success to the user and is worse than an ugly message.
    """
    first = build_company()
    flow.open_list(page)
    cleanup.append(flow.create_company_via_ui(page, first))

    duplicate = build_company()
    duplicate["credit_code"] = first["credit_code"]
    total_before = api.company_total()
    flow.open_list(page)
    flow.open_create_form(page)
    flow.fill_company_form(page, duplicate)
    flow.submit_company_form(page)
    # The stub reports a duplicate code as a field error, so the message lands
    # on the code slot; the form-level slot is reserved for transport failures.
    expect(page.get_by_test_id("company-credit-code-error")).to_have_text("该统一社会信用代码已存在")
    expect(page.get_by_test_id("company-form-error")).to_have_text("")
    assert "/crm/companies/new" in page.url
    assert api.company_total() == total_before


def test_contacts_body_and_empty_state(page: Page, api: ApiClient, cleanup: list[str]) -> None:
    """The contact table body and its empty state are both real elements."""
    company = build_company()
    flow.open_list(page)
    company_id = flow.create_company_via_ui(page, company)
    cleanup.append(company_id)

    expect(page.get_by_test_id("contact-form")).to_be_visible()
    # to_be_attached, not to_be_visible: an empty tbody has no box to measure,
    # and the point of this line is that the container exists before the first
    # contact arrives.
    expect(page.get_by_test_id("contact-table-body")).to_be_attached()
    expect(page.get_by_test_id("contact-list-empty")).to_be_visible()
    expect(page.get_by_test_id("contact-row")).to_have_count(0)

    flow.add_contact_via_ui(page, build_contacts()[0])
    expect(page.get_by_test_id("contact-list-empty")).to_be_hidden()
    expect(page.get_by_test_id("contact-row")).to_have_count(1)
    assert api.contacts(company_id)["total"] == 1

    page.get_by_test_id("back-to-list-link").click()
    page.wait_for_url("**/crm/companies")
    expect(page.get_by_test_id("companies-page")).to_be_visible()


def test_contact_phone_and_second_decision_maker_rejected(
    page: Page, api: ApiClient, cleanup: list[str]
) -> None:
    """Two contact rules the loop-1 story depends on, asserted separately."""
    company = build_company()
    flow.open_list(page)
    company_id = flow.create_company_via_ui(page, company)
    cleanup.append(company_id)

    bad_phone = build_contacts()[1]
    bad_phone["phone"] = "12345"
    page.get_by_test_id("contact-name-input").fill(bad_phone["name"])
    page.get_by_test_id("contact-title-input").fill(bad_phone["title"])
    page.get_by_test_id("contact-phone-input").fill(bad_phone["phone"])
    page.get_by_test_id("contact-submit-button").click()
    expect(page.get_by_test_id("contact-phone-error")).to_have_text("联系电话应为 11 位手机号")
    assert api.contacts(company_id)["total"] == 0

    flow.add_contact_via_ui(page, build_contacts()[0])
    second = build_contacts()[1]
    second["decision_maker"] = True
    page.get_by_test_id("contact-name-input").fill(second["name"])
    page.get_by_test_id("contact-title-input").fill(second["title"])
    page.get_by_test_id("contact-phone-input").fill(second["phone"])
    page.get_by_test_id("contact-decision-maker-checkbox").check()
    page.get_by_test_id("contact-submit-button").click()
    expect(page.get_by_test_id("contact-decision-maker-error")).not_to_be_empty()
    expect(page.get_by_test_id("contact-form-error")).to_have_text("")
    assert api.contacts(company_id)["decision_maker_count"] == 1


def test_login_page_reports_bad_credentials(page: Page, stub_server) -> None:
    """The login error slot is part of the contract, not decoration."""
    page.goto("/crm/login", wait_until="domcontentloaded")
    expect(page.get_by_test_id("login-form")).to_be_visible()
    expect(page.get_by_test_id("login-page")).to_be_visible()
    page.get_by_test_id("login-employee-no").fill(MEMBER_MANAGER.employee_no)
    page.get_by_test_id("login-password").fill("wrong-password")
    page.get_by_test_id("login-submit").click()
    expect(page.get_by_test_id("login-error")).not_to_be_empty()
    assert "/crm/companies" not in page.url


def test_list_header_names_the_signed_in_employee(page: Page) -> None:
    """The console shows who is acting, which is what makes created_by credible."""
    flow.open_list(page)
    expect(page.get_by_test_id("current-user")).to_have_text(MEMBER_MANAGER.display_name, timeout=10000)


def test_cancel_returns_to_the_list_without_creating(page: Page, api: ApiClient) -> None:
    """Cancel is a real outcome: nothing is written and the list comes back."""
    company = build_company()
    total_before = api.company_total()
    flow.open_list(page)
    flow.open_create_form(page)
    flow.fill_company_form(page, company)
    page.get_by_test_id("company-cancel-button").click()
    page.wait_for_url("**/crm/companies")
    expect(page.get_by_test_id("companies-page")).to_be_visible()
    assert api.company_total() == total_before


def test_form_marker_and_industry_select_are_reachable(page: Page) -> None:
    """The two remaining structural elements named by the contract."""
    flow.open_list(page)
    flow.open_create_form(page)
    expect(page.get_by_test_id("company-form")).to_be_visible()
    select = page.get_by_test_id("company-industry-select")
    expect(select).to_be_visible()
    # A select with a single option would make the "产业方向" field a no-op; the
    # option count is read from the DOM node rather than through a second
    # locator, so the suite keeps its one-locator-style rule.
    assert select.evaluate("node => node.options.length") > 1
