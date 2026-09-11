# SmartContractReview 工程约定

本项目为 A24 企业合同审核比赛应用，Vue 3 + TypeScript + Element Plus 前端，FastAPI + SQLAlchemy 2 后端，MySQL 8 为正式数据库，SQLite 为显式开发选项。

- `backend/app/api` 负责 HTTP/权限；`services` 编排用例；`parsers` 文档；`ocr` OCR；`vision` 候选检测；`risk_engine` 规则/合并/确定性评分；`report` 输出。
- 业务只通过 `LLMService` 调用模型。Provider 实现位于 `llm/providers`；Qwen、local、mock 必须保持一致接口。密钥、具体生产模型、目录和数据库连接使用环境变量。
- 所有主要 AI 输出先经过 Pydantic 校验；证据必须来自原文。失败和 Mock 降级必须可见。禁止伪造法律结论、签章真实性或评测成绩。
- 文件用 UUID 存储；资源下载必须认证且检查合同归属；不记录正文/密码/Token/密钥。HTML 报告必须转义。
- 审核阶段提交结果；重审增加版本，保留历史；API 查询默认当前版本。修改 schema 同步 Alembic。
- UI 遵循 `docs/DESIGN_SYSTEM.md`。页面拆分，使用语义状态、真实任务进度、空/错/加载状态、键盘焦点和响应式。
- 不破坏既有 `/api/v1` API；修改功能运行对应 pytest，前端修改执行 type-check/build；核心流水线更改执行 API smoke。
- 不引入额外分布式服务；Windows 本机启动为第一路径。保留用户参考资料。
