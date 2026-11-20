# 企业合同协同审核流程（三角色 / 法务修订 / 业务协商 / 复审）

更新日期：2026-11-11（第二版：取消合同审批角色，法务结论即流程终点）

本次改造把原来的「四角色 + 最终审批」简化为 **ADMIN / BUSINESS / REVIEWER 三角色**：
法务审核结论直接决定流程走向，需要修改时由法务上传修订稿并退回业务，业务与对方协商后回到法务复审。

---

## 1. 角色与权限

| 能力 | ADMIN | BUSINESS | REVIEWER |
|---|---|---|---|
| 上传合同 / 补充材料 | 可（维护用） | 仅本人 | — |
| 查看合同范围 | 全公司 | 仅自己提交 | 全公司（共享池 + 审核历史） |
| 下载合同/版本文件、导出报告 | 全公司 | 仅本人 | 全公司 |
| AI 结果（风险/要素/比对/视觉） | 可 | 仅本人合同 | 全公司 |
| 领取 / 释放合同 | 可 | — | 可 |
| 上传法务修订稿 | 可 | — | 可（审核中） |
| 提交审核结论（通过/修改/补充/不建议签署） | 可 | — | 可（须本人领取） |
| 反馈业务协商结果（协商一致/上传对方版本/仍需修改） | 可 | 仅本人合同 | — |
| 内部备注（仅法务可见） | 可见 | 不可见 | 可见 |
| 规则库 / 标准条款写操作 | 可 | — | — |
| 用户与角色管理、重置密码、操作日志 | 可 | — | — |
| 模型测试、评测、反馈导出 | 可 | — | — |

实现位置：`backend/app/core/workflow.py`（角色与状态机）、`backend/app/repositories/contracts.py`（`visible_contracts_filter` / `can_view_contract` / `get_contract`）、`backend/app/api/*`（`require_roles`）。
越权读统一 **404**，越权写 **403**，全部在后端判定。

## 2. 流程状态机

`Contract.status` 仍是 AI 技术状态；业务流程在 `Contract.workflow_status`：

```
业务经办人提交（仅上传文件与业务信息，不触发模型调用）
  → PENDING_LEGAL（待法务审核，全公司共享池）
  → 法务领取 → 系统自动执行 AI 预审 → IN_LEGAL_REVIEW
      ├ PASS      → PASSED        （无需修改，流程结束，可进入签署/用印）
      ├ REJECT    → REJECTED      （不建议签署，流程终止）
      └ REVISE / SUPPLEMENT → WAITING_BUSINESS（待业务协调）
            法务可直接上传「法务修订稿」（新版本，标记 REVIEWER）
  业务经办人与对方协商（WAITING_BUSINESS）
      ├ AGREED     → PENDING_REREVIEW（协商一致，直接采用法务修订稿）
      ├ UPLOADED   → PENDING_REREVIEW（上传对方返回版本，回到原审核员继续复审，无需重新领取）
      └ NEED_MORE  → IN_LEGAL_REVIEW（退回原审核员继续判断，新开审核轮次）
  法务复审（PENDING_REREVIEW，原审核员点击「继续复审」时对最新版本执行 AI 预审）
      ├ PASS   → PASSED
      └ REVISE → WAITING_BUSINESS（再次进入协商循环）
```

约束：

- **AI 预审由法务触发**：经办人上传只完成“提交”，`POST /contracts/{id}/claim` 会为当前版本创建并启动 AI 任务；同一版本已有 AI 结果时不会重复消耗额度。提交审核结论前若 AI 仍在运行或尚未开始，接口返回 409 `AI_RUNNING` / `AI_NOT_STARTED`。
- **没有最终审批角色**：法务 `PASS` 即流程结束；不存在“审核通过后还要审批”的环节。
- 每次审核都是独立轮次（`contract_reviews.review_round`），任何轮次都不会覆盖历史。
- `PASSED` 版本的合同禁止替换文件（409 `VERSION_LOCKED`）与删除（409 `CONTRACT_PASSED`）。
- AI 结果始终只是证据，不代替人工结论；`REVISE` 必须在审核意见中说明修改要求。

## 3. 共享审核池、领取与复审

- `GET /review-pool?scope=pool|rereview|mine|reviewed`：待法务审核 / 待复审 / 我的审核任务 / 我已审核。
- 领取用原子更新（`UPDATE ... WHERE claimed_by_id IS NULL`），并发只有一个审核员成功；合同展示 `claimed_by_name`。
- 同一时间只有一份进行中的审核记录；他人此时领取返回 409 `REVIEW_CLAIMED`。
- 释放后按是否已有已提交记录回到 `PENDING_LEGAL` 或 `PENDING_REREVIEW`。
- REVISE / SUPPLEMENT 后保留 claimed_by_id：合同始终归原审核员；业务协商或上传新版本后进入 PENDING_REREVIEW，原审核员在「我的审核任务」中点击「继续复审」即可开新轮次，不需要重新领取。
- 业务反馈「仍需修改」时，系统自动为原审核员开新轮次，不需要再抢单。

## 4. 版本管理

- 首次上传 = V1（`origin=BUSINESS`）。
- 法务修订稿 = 新版本（`origin=REVIEWER`），不会触发 AI 重跑（变更由法务掌控）。
- 业务上传对方返回版本 = 新版本（`origin=BUSINESS`），自动重新 AI 预审，完成后进入 `PENDING_REREVIEW`。
- 旧版本文件与旧审核记录全部保留，可逐版本下载：`GET /contracts/{id}/versions/{n}/file`。
- 审核记录通过 `contract_version` 关联具体版本；法务上传修订稿时，当前审核轮次自动对齐到新版本号。

## 5. 数据库变更

第二版迁移 `c2d3e4f5a6b7`（`a1b2c3d4e5f6 → c2d3e4f5a6b7`）：

- 新增 `contract_business_responses`（协商结果：AGREED / UPLOADED / NEED_MORE，含经办人、说明、版本、关联审核轮次）。
- `contracts` 新增 `ai_review_target`（AI 完成后进入 `PENDING_LEGAL` 还是 `PENDING_REREVIEW`）。
- `contract_versions` 新增 `origin`（BUSINESS / REVIEWER / MIGRATION）。
- 数据迁移：`users.role='APPROVER' → 'REVIEWER'`；`PENDING_APPROVAL/APPROVED → PASSED`、`REVISION_REQUIRED → WAITING_BUSINESS`、`ON_HOLD → PENDING_LEGAL`；历史版本标记 `MIGRATION`。
- 删除 `contract_approvals` 表与 `contracts.approved_by_id/approved_at`（审批角色取消；表内从未写入业务数据）。

第一版迁移 `a1b2c3d4e5f6` 仍然保留：新增 `contract_versions`、`contract_reviews`、`contract_attachments`、`audit_logs`，以及 `contracts` 的 `version / workflow_status / partner_name / amount / business_context / claimed_by_id / claimed_at / last_conclusion`。

执行与回滚：

```powershell
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head      # 本次已执行，当前 c2d3e4f5a6b7
..\.venv\Scripts\python.exe -m alembic downgrade -1      # 回滚第二版（恢复审批表/字段与四角色枚举值）
..\.venv\Scripts\python.exe -m alembic downgrade -2      # 再回滚第一版（谨慎）
```

升级前备份：`backup/db-20261111-182921-before-workflow.sql`（第一版前）、`backup/db-*-before-simplify.sql`（第二版前）、`backup/source-*-before-workflow.zip`。

## 6. API 一览

| 方法 | 路径 | 角色 |
|---|---|---|
| GET | `/api/v1/workflow/summary` | 全部 |
| GET | `/api/v1/review-pool?scope=pool\|rereview\|mine\|reviewed` | REVIEWER/ADMIN |
| POST | `/api/v1/contracts/{id}/claim`（领取并自动开始 AI 预审） · `/release` | REVIEWER/ADMIN |
| GET | `/api/v1/contracts/{id}/legal-reviews` | 可见范围 |
| POST | `/api/v1/contracts/{id}/legal-reviews` | 审核员（开新一轮） |
| POST | `/api/v1/contracts/{id}/legal-reviews/{review_id}/submit` | 领取人/ADMIN |
| POST | `/api/v1/contracts/{id}/legal-revision` | 审核中合同的审核员（上传修订稿） |
| GET/POST | `/api/v1/contracts/{id}/business-responses` · `/business-response` | GET 可见范围；POST 经办人 |
| GET/POST | `/api/v1/contracts/{id}/versions` | GET 可见范围；POST 经办人 |
| GET | `/api/v1/contracts/{id}/versions/{n}/file` | 可见范围 |
| GET/POST | `/api/v1/contracts/{id}/attachments` | GET 可见范围；POST 经办人 |
| GET | `/api/v1/contracts/{id}/workflow` | 可见范围（含权限提示） |
| GET/POST/PUT | `/api/v1/users`、`/users/{id}`、`/users/{id}/reset-password` | ADMIN |
| GET | `/api/v1/audit-logs` | ADMIN |

已移除：`/approvals/*`、`POST /contracts/{id}/approvals`。原 `/contracts/{id}/reviews` 仍返回 AI 审核任务历史，未改动。

## 7. 账号与验证

账号创建：

- 界面「用户与角色」→ 新建账号（登录名、显示名、角色 ADMIN/BUSINESS/REVIEWER、初始密码）。
- 命令行：`python -m app.scripts.create_user --username li.business --role BUSINESS --display-name "李经办"`（密码随机、只显示一次）。
- 代码中没有统一初始密码；原 APPROVER 账号已被迁移为 REVIEWER，可由管理员改角色或禁用。

手工验证路径：

1. `biz_demo` 登录 → 上传合同 → 自动 AI 预审 → 进入「待法务审核」。
2. 任一 REVIEWER → 共享审核池 → 领取 → 详情页：上传法务修订稿 → 提交「需要修改」。
3. `biz_demo` → 合同详情 → 协商结果：协商一致 / 上传对方版本（自动重新预审）/ 仍需修改。
4. 协商一致或对方版本就绪后，审核员在「待复审」领取 → 提交「无需修改」→ 流程结束（审核通过）。
5. 另一 BUSINESS 账号看不到他人合同；BUSINESS 调用 `/claim`、`/legal-reviews` 返回 403。

## 8. 自动化验证（2026-11-11 第二版）

- 后端 `pytest`：**193 passed / 0 failed**（Mock，无真实模型调用；协同流程 8 项覆盖三角色、领取冲突、法务修订稿、协商三条分支、复审通过、版本保留、用户管理与审计）。
- `ruff check backend evaluation --exclude evaluation/results`：通过。
- 前端 `vue-tsc --noEmit`、`vite build`：通过。
- Playwright（独立 Mock 后端 + 隔离 SQLite，31 项）：**30 passed / 1 skipped**。
- MySQL 实库：第二版迁移后 49 份合同、49 条版本记录全部保留；原 APPROVER 账号已转为 REVIEWER；`contract_business_responses` 表已建立。

## 9. 已知边界

- 领取为单实例数据库原子更新，无租约超时回收（与现有单进程任务执行器一致）。
- 协商无站内信/邮件通知，双方通过列表状态感知变化。
- 法务修订稿不做文本 diff（版本可分别下载），AI 重跑仅针对业务上传的新版本。
- 手机端 APK 未接入新流程；企业关系图谱与问答引用不受影响。
- 业务大屏为 `/overview`（按角色展示），算力大屏 `/` 仅管理员可见；系统设置、运行状态、用户与角色、操作日志同样仅管理员可见。
- 审核员可在风险条款页逐条采纳/编辑/拒绝企业修改建议，确认后发布的文本才会展示给业务经办人（见 [RISK_SUGGESTIONS.md](RISK_SUGGESTIONS.md)）。
- 经办人上传不再自动发起模型分析；如审核员未领取，合同会停留在「待法务审核」，不消耗模型额度。
- 关键节点会写入站内通知：审核结论（通过 / 不予签署 / 需要修改 / 补充材料）通知业务经办人；协商一致 / 上传对方版本 / 仍需修改与新版本提交通知法务。
- `/overview` 三角色统一为业务工作台（同一版式，按角色显示不同 KPI）；法务与经办人的运营大屏移至 `/board`，顶部标签「业务大屏 / 业务工作台」切换，退出大屏回到 `/overview`。
- 操作日志无防篡改链；合同全文检索仍通过 `normalized_text` 查询，未做独立索引。
