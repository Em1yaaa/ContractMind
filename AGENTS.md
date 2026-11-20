# SmartContractReview 工程约定

本项目为 A24 企业合同审核比赛应用，Vue 3 + TypeScript + Element Plus 前端，FastAPI + SQLAlchemy 2 后端，MySQL 8 为正式数据库，SQLite 为显式开发选项。

- `backend/app/api` 负责 HTTP/权限；`services` 编排用例；`parsers` 文档；`ocr` OCR；`vision` 候选检测；`risk_engine` 规则/合并/确定性评分；`report` 输出。
- 业务只通过 `LLMService` 调用模型。Provider 实现位于 `llm/providers`；Qwen、local、mock 必须保持一致接口。密钥、具体生产模型、目录和数据库连接使用环境变量。
- 所有主要 AI 输出先经过 Pydantic 校验；证据必须来自原文。失败和 Mock 降级必须可见。禁止伪造法律结论、签章真实性或评测成绩。
- 文件用 UUID 存储；资源下载必须认证且检查合同归属；不记录正文/密码/Token/密钥。HTML 报告必须转义。
- 审核阶段提交结果；重审增加版本，保留历史；API 查询默认当前版本。修改 schema 同步 Alembic。
- 角色与流程：`ADMIN / BUSINESS / REVIEWER` 三角色（法务结论即流程终点，无审批角色），常量与状态机在 `app/core/workflow.py`。合同可见范围由 `repositories/contracts.py` 的 `visible_contracts_filter`/`get_contract` 统一裁决（越权读 404、越权写 403），新接口必须复用它，不能只在按钮层隐藏。
- 业务流程字段是 `Contract.workflow_status`，`Contract.status` 仍是 AI 技术状态；法务审核轮次（`contract_reviews`）、业务协商反馈（`contract_business_responses`）、业务版本（`contract_versions`）只追加不覆盖。需要修改时由法务上传修订稿并退回业务；AI 预审在法务领取时触发（经办人上传只落库），AI 结果不能代替人工结论；`PASSED` 后流程结束且版本锁定。详见 `docs/COLLABORATION_WORKFLOW.md`。
- 风险处理建议库：库规则在 `risk_suggestions`（仅 ADMIN 可写），审核时由 `services/suggestions.py` 匹配并在 `SUGGESTIONS` 阶段交给模型调整，结果存 `contract_risk_suggestions`；审核员采纳/编辑/拒绝后发布，业务只读已发布文本。不得自动改写合同或跳过人工确认，详见 `docs/RISK_SUGGESTIONS.md`。
- 页面结构：`/overview` 为三角色共用业务工作台，`/board` 为法务/经办人运营大屏（顶部标签切换），`/` 为管理员算力大屏；侧栏底部模型标识对所有角色可见。
- 通知：业务/审核事件写入 `notifications`（`services/notifications.py`），铃铛组件 `NotificationCenter.vue`；新增事件类型需补 `TYPE_LABELS` 与对应触发点，不得在通知正文写入合同全文。规则/条款/建议三个库统一在 `/libraries` 标签页，旧路由仅做重定向。
- UI 遵循 `docs/DESIGN_SYSTEM.md`。页面拆分，使用语义状态、真实任务进度、空/错/加载状态、键盘焦点和响应式。
- 不破坏既有 `/api/v1` API；修改功能运行对应 pytest，前端修改执行 type-check/build；核心流水线更改执行 API smoke。
- 不引入额外分布式服务；Windows 本机启动为第一路径。保留用户参考资料。
