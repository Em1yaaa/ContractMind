# 企业合同风险处理建议库

更新日期：2026-11-12 · 与 AI 审核、风险识别、企业标准条款库联动

管理员维护「风险处理建议」规则；AI 预审时按风险类型、合同类型与我方身份自动匹配，交给模型结合原文调整；审核员逐条采纳 / 编辑 / 选择备选 / 拒绝，确认后发布给业务经办人。AI 不修改合同文件、不改变流程状态，最终意见必须由人工确认。

---

## 1. 数据模型

| 表 / 字段 | 用途 |
|---|---|
| `risk_suggestions` | 企业建议库：`risk_type`（关联 canonical 风险分类）、`applicable_contract_types`（JSON，空=全部）、`party_role`（ANY/BUYER/SUPPLIER/LESSOR/LESSEE/EMPLOYER/EMPLOYEE）、`condition_text`、`name`、`description`、`recommended_action`（REPLACE/DELETE/ADD/LIMIT/CLARIFY/NEGOTIATE）、`template_text`、`alternatives`（JSON `[{label,text}]`）、`is_mandatory`（必须修改 / 允许协商）、`standard_clause_id`、`priority`、`enabled` |
| `contract_risk_suggestions` | 每条风险的建议实例：风险快照（类型/名称/等级/条款号）、`library_id` 与 `matched_library_ids`、`enterprise_text`、`standard_text`、`ai_text`、`final_text`、`alternatives`、`source`（ENTERPRISE / AI_ONLY）、`status`（PROPOSED/ADOPTED/EDITED/ALTERNATIVE/REJECTED/PUBLISHED）、审核员、备注、拒绝原因、`published_at`、`generated_by`；按 `contract_id + review_version` 归属审核版本 |
| `contracts.our_party_role` | 我方交易身份，上传时由业务经办人选择，用于适用条件匹配 |

历史合同、风险规则、标准条款、审核记录与文件均未改动。

系统首次启动会写入 11 条**演示用**起始建议（责任上限、违约责任对等、违约金比例、付款期限、验收标准、解除权、单方变更、知识产权、保密、争议解决、整体失衡）；按建议名称幂等插入，管理员修改或删除后不会再次覆盖，正式使用前应由法务按企业政策逐条复核。

## 2. 匹配规则

1. 风险类型按 `risk_engine.taxonomy.canonical_risk_type` 归一后比较（别名自动兼容）。
2. 合同类型：`applicable_contract_types` 为空表示全部；否则必须包含合同分类结果。
3. 我方身份：`party_role=ANY` 或等于合同的 `our_party_role`。
4. 多条命中时排序：**必须修改优先 → priority 数值大优先 → 指定身份优先于 ANY → id**；最多取 3 条进入模型上下文。
5. 无命中即不提供企业建议，由模型生成并标记 `AI_ONLY`。

## 3. AI 联动

- 新流水线阶段 `SUGGESTIONS`（进度 88，位于风险/标准比对之后、总结之前）：每条风险携带风险信息、原文、企业建议与关联标准条款，按每批 4 条、最多 3 批调用 `risk_suggestion` 任务；输出经 Pydantic `SuggestionBatch` 校验。
- Prompt 版本 `v1-suggestion`，输出预算 `LLM_SUGGESTION_MAX_TOKENS=2000`，关闭 Thinking；MockProvider 同样实现该任务，自动化测试不产生真实费用。
- 要求模型只依据输入文本，优先采用企业方向与标准条款，可结合上下文调整措辞；不得虚构公司政策、标准条款或法律依据；`used_library_ids` 只能来自输入。
- 降级可见：模型失败时保留企业模板文本并在任务警告与阶段结果中标记 `DEGRADED`；无企业建议时 `source=AI_ONLY`，前端显示「AI 生成建议，未经企业规则确认」。
- 建议结果写入 `contract_risk_suggestions`，与风险、审核版本绑定；库规则后续修改不会改写已生成的实例（快照保留）。

## 4. 审核员操作与业务可见性

| 动作 | 说明 |
|---|---|
| 采纳 | `POST .../adopt`，默认使用 AI 文本；`alternative_index` 指定备选方案 |
| 编辑 | `POST .../edit`，写入 `final_text`，状态 `EDITED` |
| 拒绝 | `POST .../reject`，必填原因，状态 `REJECTED` |
| 发布 | `POST .../publish` 或提交 `REVISE/SUPPLEMENT` 时自动发布，状态 `PUBLISHED` 并记录时间 |
| 重新生成 | `POST /contracts/{id}/risk-suggestions/generate`（审核员），用于旧合同或失败重试 |

- 已发布（`PUBLISHED`）的建议不可再编辑，需重新发起审核轮次。
- 业务经办人只能看到本人合同且 **已发布** 的建议（仅最终文本、风险与条款号，不含 AI 草稿、企业库原文、内部备注）；未发布时接口返回空列表。
- 审核通过（`PASS`）不会发布任何建议，流程直接结束。

## 5. 接口

| 方法 | 路径 | 权限 |
|---|---|---|
| GET | `/api/v1/risk-suggestions`、`/risk-suggestions/options` | ADMIN、REVIEWER |
| POST / PUT / DELETE | `/api/v1/risk-suggestions[/{id}]` | ADMIN |
| GET | `/api/v1/contracts/{id}/risk-suggestions` | 按合同可见范围；BUSINESS 仅 PUBLISHED |
| POST | `/api/v1/contracts/{id}/risk-suggestions/generate` | REVIEWER、ADMIN |
| POST | `/api/v1/contracts/{id}/risk-suggestions/{sid}/adopt\|edit\|reject` | REVIEWER、ADMIN |
| POST | `/api/v1/contracts/{id}/risk-suggestions/publish` | REVIEWER、ADMIN |

越权读返回 404（合同）/403（库），库的写操作只允许 ADMIN。

## 6. 数据库迁移

- 迁移 `d4e5f6a7b8c9`（`c2d3e4f5a6b7 → d4e5f6a7b8c9`）：新增 `risk_suggestions`、`contract_risk_suggestions` 与 `contracts.our_party_role`，纯增量，无数据回填。
- 升级前备份：`backup/db-20261112-*-before-suggestions.sql`；升级后核对：合同 49 份、风险规则 19 条、标准条款 17 条均保留，新表建立成功。
- 回滚：`alembic downgrade -1`（删除两张新表与新增列）。

## 7. 自动化验证

- `backend/tests/test_risk_suggestions.py`（7 项）：管理员维护建议库与角色限制、按风险类型匹配、合同类型/我方身份过滤、AI 结合建议生成、无匹配时 AI_ONLY 标记、采纳/编辑/备选/拒绝/发布与业务可见性、`REVISE` 提交自动发布、历史快照不被库更新覆盖、不存在 APPROVER 与审批接口。
- 全量 `pytest`：**200 passed / 0 failed**（Mock，无真实模型调用）。
- Playwright 全量：**31 passed / 1 skipped**（含新增建议库与审核员流程截图）。
- 证据：`docs/verification/ui-suggestion-library.png`、`ui-suggestion-editor.png`、`ui-suggestion-reviewer.png`、`ui-suggestion-business.png`。

## 8. 已知边界

- 建议匹配为确定性规则 + 模型改写，不做语义相似度召回；条件字段为文本说明，不参与自动判断。
- 每条风险只保留一条建议实例（综合企业方案 + 模型文本），未做“按方案 A/B 生成多个候选草稿”的并列表述。
- 修订稿文件仍由审核员手工上传（`/legal-revision`）；未实现自动生成 Word 文档。
- 业务与对方线下协商过程不在系统内留痕，只记录协商结果（一致 / 上传新版本 / 仍需修改）。
