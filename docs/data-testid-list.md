# data-testid 契约清单（载体页面 × 用例）

本清单由 `scripts/audit_testids.py` 生成，由 `tests/meta/test_testid_contract.py` 逐条校验：
每个 testid 必须在载体页面里真实渲染，且在用例里真实被 `get_by_test_id` 使用。

共 **58** 条。

| testid | 页面 | 渲染位置 | 使用位置 |
| --- | --- | --- | --- |
| `login-page` | /crm/login | `pages/login.html` | `tests/e2e/test_loop1_company_create.py` |
| `login-form` | /crm/login | `pages/login.html` | `tests/e2e/test_loop1_company_create.py` |
| `login-employee-no` | /crm/login | `pages/login.html` | `tests/conftest.py`, `tests/e2e/test_loop1_company_create.py` |
| `login-password` | /crm/login | `pages/login.html` | `tests/conftest.py`, `tests/e2e/test_loop1_company_create.py` |
| `login-submit` | /crm/login | `pages/login.html` | `tests/conftest.py`, `tests/e2e/test_loop1_company_create.py` |
| `login-error` | /crm/login | `pages/login.html` | `tests/e2e/test_loop1_company_create.py` |
| `companies-page` | /crm/companies | `pages/companies.html` | `tests/conftest.py`, `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `current-user` | /crm/companies | `pages/companies.html` | `tests/e2e/test_loop1_company_create.py` |
| `company-search-input` | /crm/companies | `pages/companies.html` | `tests/utils/flow.py` |
| `company-search-submit` | /crm/companies | `pages/companies.html` | `tests/utils/flow.py` |
| `company-create-button` | /crm/companies | `pages/companies.html` | `tests/utils/flow.py` |
| `company-total-count` | /crm/companies | `pages/companies.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `company-table-body` | /crm/companies | `pages/companies.html` | `tests/utils/flow.py` |
| `company-row` | /crm/companies | `pages/companies.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `company-row-name` | /crm/companies | `pages/companies.html` | `tests/e2e/test_loop1_company_create.py` |
| `company-row-detail-link` | /crm/companies | `pages/companies.html` | `tests/e2e/test_loop1_company_create.py` |
| `company-list-empty` | /crm/companies | `pages/companies.html` | `tests/e2e/test_loop1_company_create.py` |
| `company-create-page` | /crm/companies/new | `pages/company-new.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `company-form` | /crm/companies/new | `pages/company-new.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `company-name-input` | /crm/companies/new | `pages/company-new.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `company-name-error` | /crm/companies/new | `pages/company-new.html` | `tests/utils/flow.py` |
| `company-credit-code-input` | /crm/companies/new | `pages/company-new.html` | `tests/utils/flow.py` |
| `company-credit-code-error` | /crm/companies/new | `pages/company-new.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `company-industry-select` | /crm/companies/new | `pages/company-new.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `company-industry-error` | /crm/companies/new | `pages/company-new.html` | `tests/utils/flow.py` |
| `company-tier-select` | /crm/companies/new | `pages/company-new.html` | `tests/utils/flow.py` |
| `company-tier-error` | /crm/companies/new | `pages/company-new.html` | `tests/utils/flow.py` |
| `company-floor-input` | /crm/companies/new | `pages/company-new.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `company-floor-error` | /crm/companies/new | `pages/company-new.html` | `tests/utils/flow.py` |
| `company-submit-button` | /crm/companies/new | `pages/company-new.html` | `tests/utils/flow.py` |
| `company-cancel-button` | /crm/companies/new | `pages/company-new.html` | `tests/e2e/test_loop1_company_create.py` |
| `company-form-error` | /crm/companies/new | `pages/company-new.html` | `tests/e2e/test_loop1_company_create.py` |
| `company-detail-page` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `company-detail-name` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
| `company-detail-id` | /crm/companies/{id} | `pages/company-detail.html` | `tests/utils/flow.py` |
| `company-detail-credit-code` | /crm/companies/{id} | `pages/company-detail.html` | `tests/utils/flow.py` |
| `company-detail-industry` | /crm/companies/{id} | `pages/company-detail.html` | `tests/utils/flow.py` |
| `company-detail-tier` | /crm/companies/{id} | `pages/company-detail.html` | `tests/utils/flow.py` |
| `company-detail-floor` | /crm/companies/{id} | `pages/company-detail.html` | `tests/utils/flow.py` |
| `company-detail-created-by` | /crm/companies/{id} | `pages/company-detail.html` | `tests/utils/flow.py` |
| `company-detail-contact-count` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
| `contact-total-count` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `contact-table-body` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
| `contact-row` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
| `contact-decision-badge` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
| `contact-list-empty` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
| `contact-form` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `contact-name-input` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `contact-name-error` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
| `contact-title-input` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `contact-title-error` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
| `contact-phone-input` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `contact-phone-error` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
| `contact-decision-maker-checkbox` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `contact-decision-maker-error` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
| `contact-submit-button` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py`, `tests/utils/flow.py` |
| `contact-form-error` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
| `back-to-list-link` | /crm/companies/{id} | `pages/company-detail.html` | `tests/e2e/test_loop1_company_create.py` |
