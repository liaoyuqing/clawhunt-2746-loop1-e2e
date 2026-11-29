"""Reusable UI steps for the loop-1 scenario.

The stability case (AC1) drives the same steps three times, so the steps live
here instead of inside a single test. Every locator is a data-testid, spelled
out literally: scripts/audit_testids.py reads these literals to build the test
id contract, so a test id behind a variable would silently escape the audit.
"""
from __future__ import annotations

import re
from typing import Any

from playwright.sync_api import Page, expect

TOTAL_PATTERN = re.compile(r"^\d+$")

TIER_LABEL = {
    "basic": "基础会籍",
    "standard": "标准会籍",
    "premium": "高级会籍",
    "platinum": "铂金会籍",
}


def open_list(page: Page) -> None:
    """Navigate to the list page, tolerating one aborted navigation.

    Chromium occasionally reports ERR_ABORTED when a navigation races a pending
    one from the previous step; retrying once is deterministic and keeps the
    three-run stability case honest instead of papering over it with a sleep.
    """
    last_error: Exception | None = None
    for _ in range(3):
        try:
            page.goto("/crm/companies", wait_until="domcontentloaded")
            # Waiting for the page marker inside the retry, not after it, is the
            # point: a navigation can report success while the document that
            # actually renders is still the previous detail page (Chromium
            # races the two), and asserting after the loop would turn that
            # race into an intermittent red instead of a retried step.
            page.get_by_test_id("companies-page").wait_for(state="visible", timeout=3000)
            last_error = None
            break
        except Exception as exc:  # noqa: BLE001 - retried below
            last_error = exc
            try:
                page.wait_for_load_state("domcontentloaded")
            except Exception:  # noqa: BLE001 - the retry decides the outcome
                pass
    if last_error is not None:
        raise last_error
    expect(page.get_by_test_id("companies-page")).to_be_visible()
    expect(page.get_by_test_id("company-total-count")).to_have_text(TOTAL_PATTERN)
    expect(page.get_by_test_id("company-table-body")).to_be_visible()


def read_total(page: Page) -> int:
    return int(page.get_by_test_id("company-total-count").inner_text().strip())


def open_create_form(page: Page) -> None:
    page.get_by_test_id("company-create-button").click()
    expect(page.get_by_test_id("company-create-page")).to_be_visible()
    expect(page.get_by_test_id("company-form")).to_be_visible()


def fill_company_form(page: Page, data: dict[str, Any], *, skip: tuple[str, ...] = ()) -> None:
    if "name" not in skip:
        page.get_by_test_id("company-name-input").fill(str(data["name"]))
    if "credit_code" not in skip:
        page.get_by_test_id("company-credit-code-input").fill(str(data["credit_code"]))
    if "industry_direction" not in skip:
        page.get_by_test_id("company-industry-select").select_option(data["industry_direction"])
    if "membership_tier" not in skip:
        page.get_by_test_id("company-tier-select").select_option(data["membership_tier"])
    if "floor" not in skip:
        page.get_by_test_id("company-floor-input").fill(str(data["floor"]))


def submit_company_form(page: Page) -> None:
    page.get_by_test_id("company-submit-button").click()


def create_company_via_ui(page: Page, data: dict[str, Any]) -> str:
    """Fill the form, save, and return the new company id from the detail URL."""
    open_create_form(page)
    fill_company_form(page, data)
    submit_company_form(page)
    page.wait_for_url("**/crm/companies/*")
    expect(page.get_by_test_id("company-detail-page")).to_be_visible()
    return page.url.rstrip("/").rsplit("/", 1)[-1]


def add_contact_via_ui(page: Page, contact: dict[str, Any]) -> None:
    expect(page.get_by_test_id("contact-form")).to_be_visible()
    before = int(page.get_by_test_id("contact-total-count").inner_text().strip())
    page.get_by_test_id("contact-name-input").fill(contact["name"])
    page.get_by_test_id("contact-title-input").fill(contact["title"])
    page.get_by_test_id("contact-phone-input").fill(contact["phone"])
    checkbox = page.get_by_test_id("contact-decision-maker-checkbox")
    if contact.get("decision_maker"):
        checkbox.check()
    else:
        checkbox.uncheck()
    page.get_by_test_id("contact-submit-button").click()
    expect(page.get_by_test_id("contact-total-count")).to_have_text(str(before + 1))


def search_company(page: Page, keyword: str) -> None:
    page.get_by_test_id("company-search-input").fill(keyword)
    page.get_by_test_id("company-search-submit").click()
    expect(page.get_by_test_id("company-search-input")).to_have_value(keyword)


def row_for(page: Page, name: str):
    return page.get_by_test_id("company-row").filter(has_text=name)


def assert_only_error_shown(page: Page, field: str) -> None:
    """Assert the blamed field has a message and every other field is clean.

    Checking the positive case alone would pass even if the form blamed all
    five fields at once, which is what a naive "show every message" handler
    does. The other four must be empty.
    """
    if field == "name":
        expect(page.get_by_test_id("company-name-error")).not_to_be_empty()
    if field == "credit_code":
        expect(page.get_by_test_id("company-credit-code-error")).not_to_be_empty()
    if field == "industry_direction":
        expect(page.get_by_test_id("company-industry-error")).not_to_be_empty()
    if field == "membership_tier":
        expect(page.get_by_test_id("company-tier-error")).not_to_be_empty()
    if field == "floor":
        expect(page.get_by_test_id("company-floor-error")).not_to_be_empty()
    for other_field in ("name", "credit_code", "industry_direction", "membership_tier", "floor"):
        if other_field == field:
            continue
        expect(_error_slot(page, other_field)).to_have_text("")


def _error_slot(page: Page, field: str):
    if field == "name":
        return page.get_by_test_id("company-name-error")
    if field == "credit_code":
        return page.get_by_test_id("company-credit-code-error")
    if field == "industry_direction":
        return page.get_by_test_id("company-industry-error")
    if field == "membership_tier":
        return page.get_by_test_id("company-tier-error")
    return page.get_by_test_id("company-floor-error")


def assert_all_field_errors_empty(page: Page) -> None:
    """No field may be blamed once the form is valid again."""
    for field in ("name", "credit_code", "industry_direction", "membership_tier", "floor"):
        expect(_error_slot(page, field)).to_have_text("")


def read_detail(page: Page, field: str) -> str:
    """Read one field of the rendered detail card by its test id."""
    if field == "id":
        return page.get_by_test_id("company-detail-id").inner_text().strip()
    if field == "credit-code":
        return page.get_by_test_id("company-detail-credit-code").inner_text().strip()
    if field == "industry":
        return page.get_by_test_id("company-detail-industry").inner_text().strip()
    if field == "tier":
        return page.get_by_test_id("company-detail-tier").inner_text().strip()
    if field == "floor":
        return page.get_by_test_id("company-detail-floor").inner_text().strip()
    return page.get_by_test_id("company-detail-created-by").inner_text().strip()
