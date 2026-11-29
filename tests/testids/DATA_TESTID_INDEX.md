# data-testid 对照表

每一行对应用例中的一处定位；“已提供”表示档模板里存在该属性。

| 页面 | testid | 元素 | 用途 | 已提供 |
| --- | --- | --- | --- | --- |
| /crm/login | `login-page` | 登录页根容器 | 等待登录页渲染完成 | 是 |
| /crm/login | `login-form` | 登录表单 | 提交登录 | 是 |
| /crm/login | `login-employee-no` | 工号输入框 | 填写会员经理工号 | 是 |
| /crm/login | `login-password` | 密码输入框 | 填写会员经理密码 | 是 |
| /crm/login | `login-submit` | 登录按钮 | 提交登录表单 | 是 |
| /crm/login | `login-error` | 登录错误提示 | 断言错误凭据被拒绝 | 是 |
| /crm/login | `login-captcha-input` | 图形验证码输入框 | 真实环境登录需验证码，桩环境未提供 | 否 |
| /crm/companies | `companies-page` | 企业列表页根容器 | 等待列表页渲染完成 | 是 |
| /crm/companies | `current-user` | 当前登录员工姓名 | 确认登录态对应当前员工 | 是 |
| /crm/companies | `company-search-input` | 名称搜索框 | 按企业名称搜索 | 是 |
| /crm/companies | `company-search-submit` | 搜索按钮 | 触发搜索 | 是 |
| /crm/companies | `company-create-button` | 新建企业按钮 | 进入新建表单 | 是 |
| /crm/companies | `company-total-count` | 企业总数计数器 | AC2 断言企业总数不变 | 是 |
| /crm/companies | `company-table-body` | 企业列表表体 | 承载列表行 | 是 |
| /crm/companies | `company-row` | 企业列表行 | 断言搜索结果行数 | 是 |
| /crm/companies | `company-row-name` | 行内企业名称单元格 | 断言搜索结果行的企业名称文本 | 是 |
| /crm/companies | `company-row-detail-link` | 行内详情链接 | 从列表进入详情 | 是 |
| /crm/companies | `company-list-empty` | 列表空态 | 断言无匹配结果 | 是 |
| /crm/companies | `company-row-edit-button` | 行内编辑按钮 | 编辑企业信息，闭环一不覆盖 | 否 |
| /crm/companies | `company-pagination` | 列表分页器 | 翻页，企业数超过一页时需要 | 否 |
| /crm/companies | `company-tier-filter` | 会籍档位筛选器 | 按档位筛选列表 | 否 |
| /crm/companies/new | `company-create-page` | 新建企业页根容器 | 断言仍停留在新建页 | 是 |
| /crm/companies/new | `company-form` | 新建企业表单 | 表单整体可见性 | 是 |
| /crm/companies/new | `company-name-input` | 企业名称输入框 | 填写企业名称 | 是 |
| /crm/companies/new | `company-name-error` | 企业名称错误提示 | 断言必填提示 | 是 |
| /crm/companies/new | `company-credit-code-input` | 统一社会信用代码输入框 | 填写信用代码 | 是 |
| /crm/companies/new | `company-credit-code-error` | 信用代码错误提示 | AC2 断言必填提示可见 | 是 |
| /crm/companies/new | `company-industry-select` | 产业方向下拉框 | 选择产业方向 | 是 |
| /crm/companies/new | `company-industry-error` | 产业方向错误提示 | 断言必填提示 | 是 |
| /crm/companies/new | `company-tier-select` | 会籍档位下拉框 | 选择会籍档位 | 是 |
| /crm/companies/new | `company-tier-error` | 会籍档位错误提示 | 断言必填提示 | 是 |
| /crm/companies/new | `company-floor-input` | 入驻楼层输入框 | 填写入驻楼层 | 是 |
| /crm/companies/new | `company-floor-error` | 入驻楼层错误提示 | 断言必填提示 | 是 |
| /crm/companies/new | `company-submit-button` | 保存按钮 | 提交新建表单 | 是 |
| /crm/companies/new | `company-cancel-button` | 取消按钮 | 放弃新建 | 是 |
| /crm/companies/new | `company-form-error` | 表单级错误提示 | 承载非字段级错误 | 是 |
| /crm/companies/new | `company-toast-message` | 全局轻提示 | 保存成功/失败的全局反馈 | 否 |
| /crm/companies/{id} | `company-detail-page` | 企业详情页根容器 | 等待详情页渲染 | 是 |
| /crm/companies/{id} | `company-detail-name` | 详情页企业名称 | 断言名称与输入一致 | 是 |
| /crm/companies/{id} | `company-detail-id` | 详情页企业 ID | 断言详情与接口指向同一实体 | 是 |
| /crm/companies/{id} | `company-detail-credit-code` | 详情页信用代码 | 断言字段与输入一致 | 是 |
| /crm/companies/{id} | `company-detail-industry` | 详情页产业方向 | 断言字段与输入一致 | 是 |
| /crm/companies/{id} | `company-detail-tier` | 详情页会籍档位 | 断言字段与输入一致 | 是 |
| /crm/companies/{id} | `company-detail-floor` | 详情页入驻楼层 | 断言字段与输入一致 | 是 |
| /crm/companies/{id} | `company-detail-created-by` | 详情页创建人 | 对照 AC3 的 created_by | 是 |
| /crm/companies/{id} | `company-detail-contact-count` | 详情页联系人数 | 断言联系人数为 2 | 是 |
| /crm/companies/{id} | `contact-total-count` | 联系人区块计数 | 添加后断言 +1 | 是 |
| /crm/companies/{id} | `contact-table-body` | 联系人表体 | 承载联系人行 | 是 |
| /crm/companies/{id} | `contact-row` | 联系人行 | 断言联系人数为 2 | 是 |
| /crm/companies/{id} | `contact-decision-badge` | 决策人标记 | 断言决策人标记正确 | 是 |
| /crm/companies/{id} | `contact-list-empty` | 联系人空态 | 断言暂无联系人 | 是 |
| /crm/companies/{id} | `contact-form` | 添加联系人表单 | 提交联系人 | 是 |
| /crm/companies/{id} | `contact-name-input` | 联系人姓名输入框 | 填写姓名 | 是 |
| /crm/companies/{id} | `contact-name-error` | 联系人姓名错误提示 | 断言必填提示 | 是 |
| /crm/companies/{id} | `contact-title-input` | 联系人职务输入框 | 填写职务 | 是 |
| /crm/companies/{id} | `contact-title-error` | 联系人职务错误提示 | 断言必填提示 | 是 |
| /crm/companies/{id} | `contact-phone-input` | 联系人电话输入框 | 填写电话 | 是 |
| /crm/companies/{id} | `contact-phone-error` | 联系人电话错误提示 | 断言号码格式提示 | 是 |
| /crm/companies/{id} | `contact-decision-maker-checkbox` | 决策人勾选框 | 勾选决策人 | 是 |
| /crm/companies/{id} | `contact-decision-maker-error` | 决策人错误提示 | 断言只能有一名决策人 | 是 |
| /crm/companies/{id} | `contact-submit-button` | 添加联系人按钮 | 提交联系人 | 是 |
| /crm/companies/{id} | `contact-form-error` | 联系人表单级错误提示 | 承载非字段级错误 | 是 |
| /crm/companies/{id} | `contact-edit-button` | 联系人编辑按钮 | 编辑联系人，闭环一不覆盖 | 否 |
| /crm/companies/{id} | `contact-delete-button` | 联系人删除按钮 | 删除联系人 | 否 |
| /crm/companies/{id} | `back-to-list-link` | 返回列表链接 | 回到列表页 | 是 |
