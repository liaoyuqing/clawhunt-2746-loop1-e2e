# 缺失的 data-testid 清单（交前端负责人）

本清单由 `scripts/audit_testids.py` 根据 `tests/testids/testid-inventory.json` 生成，
与用例代码中的 `get_by_test_id(...)` 保持一致；数量变化会在测试中失败。

共 **7** 条尚未提供，需前端补齐后才能在真实工作台上运行本套用例。

| # | 页面 | 缺失 testid | 元素 | 用途 | 补齐建议 |
| --- | --- | --- | --- | --- | --- |
| 1 | /crm/login | `login-captcha-input` | 图形验证码输入框 | 真实环境登录需验证码，桩环境未提供 | 需求未要求验证码，桩环境不实现，真实环境接入前需补 |
| 2 | /crm/companies | `company-row-edit-button` | 行内编辑按钮 | 编辑企业信息，闭环一不覆盖 | 本单范围只含新建，编辑入口在后续闭环用例中覆盖 |
| 3 | /crm/companies | `company-pagination` | 列表分页器 | 翻页，企业数超过一页时需要 | 桩环境固定 page_size=50，分页控件尚未实现 |
| 4 | /crm/companies | `company-tier-filter` | 会籍档位筛选器 | 按档位筛选列表 | 需求范围外，未在闭环一步骤中出现 |
| 5 | /crm/companies/new | `company-toast-message` | 全局轻提示 | 保存成功/失败的全局反馈 | AC2 要求断言字段级错误节点而非一闪而过的 toast，故桩环境未实现 toast |
| 6 | /crm/companies/{id} | `contact-edit-button` | 联系人编辑按钮 | 编辑联系人，闭环一不覆盖 | 本单只含新增，编辑在后续闭环用例覆盖 |
| 7 | /crm/companies/{id} | `contact-delete-button` | 联系人删除按钮 | 删除联系人 | 本单只含新增，删除在后续闭环用例覆盖 |

## 已提供的 testid

其余 58 条已在档模板中提供，完整对照见 `DATA_TESTID_INDEX.md`。
