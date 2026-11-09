# A24 与用户要求映射

参考文件：`参考资料/A24.docx`。附带文件作为比赛业务参考；本次执行范围由用户粘贴的软件开发要求确定。下表区分已运行、降级及待真实数据验证。

| 比赛/用户要求 | 模块与实现文件 | 演示方式 | 测试方式 | 状态 |
|---|---|---|---|---|
| Word/PDF/单图及有序多图上传 | services/upload.py、api/contracts.py | 批量选择、自然排序、缩略图和手动调序 | 文件校验pytest、PDF页序测试、Playwright | 已运行 |
| DOCX表格顺序 | parsers/docx_parser.py | 采购DOCX双方表格 | 表格/要素测试 | 已运行 |
| 电子/扫描/混合PDF | parsers/pdf_parser.py、ocr/service.py | 扫描/混合Demo | 混合页单测、扫描smoke | 已运行 |
| RapidOCR默认 | ocr/providers.py | 配置Rapid | 本机基础依赖 | 已验证并作为当前正式OCR主引擎；Paddle保留为可选增强 |
| OCR框和原始文字 | ocr/base.py、components/ContractViewer.vue | 扫描页框选 | 真实Rapid + 浏览器 | 已运行，无准确率声明 |
| >=5类合同 | llm/providers/mock.py、schemas/domain.py | 5类型10样本 | 实际合成评测 | 合成功能通过；真实85%未验证 |
| 关键要素 | services/elements.py、pipeline.py | 19字段与证据 | 单测+60标注值评测 | 已运行；真实F1目标待验证 |
| >=10风险类型 | risk_engine、seed_data.py | DOCX多项风险 | 规则/混合风险测试 | 已运行；真实precision/recall待验证 |
| 风险等级/证据/建议 | RiskFinding、RiskCard.vue | 点击风险定位 | API与浏览器 | 已运行 |
| 标准库CRUD | libraries.py、LibraryManager.vue | 新增/启用/搜索 | CRUD及浏览器 | 已运行，17条初始标准 |
| 标准候选+语义比对 | services/standards.py | 原文/标准左右对比 | 候选/缺失/失败回退测试 | 已运行 |
| required缺失条款 | MissingClause、standards.py | 缺失建议列表 | 单测+smoke | 已运行，检索基线需复核 |
| 确定性评分 | risk_engine/scoring.py | 展开评分明细 | 确定性/封顶测试 | 已运行 |
| 多轮对话/修订 | services/context.py、chat.py、ContractChat.vue | 20%责任上限两轮问答 | API与浏览器 | 已运行；普通HTTP降级 |
| HTML/PDF报告 | report/service.py、templates/review.html | 下载并打开 | 转义、API、浏览器PDF、8页渲染 | 已运行 |
| 人工反馈和数据导出 | Feedback、api/libraries.py | 正确/误报/修正、JSONL | pytest+smoke+浏览器 | 已运行 |
| 印章候选 | vision/detectors.py | 红章框与裁图 | 真实图像smoke | 已运行，不能验真 |
| 签名区域/空白 | SignatureCandidateDetector | UNCERTAIN/MISSING | 扫描API、浏览器定位 | 已运行；不确认手写真实性 |
| 可选视觉模型 | vision/providers、llm/factory.py | 系统设置 | 无真实VLM服务 | 已实现，当前未联调 |
| 视觉主体匹配 | VisualFinding.party_match | UNVERIFIED | schema/页面 | 保守降级，未实现可靠匹配 |
| Qwen→Local切换 | llm/base/factory/providers | 改env重启 | MockTransport、空Key测试及人工 Qwen 审核 | Qwen 已连通；Local 需在部署环境验证 |
| 离线/低配置运行 | Mock、RapidOCR、LocalTaskRunner | 断网演示 | 本机CPU完整链路 | 已运行；无Redis/GPU强依赖 |
| MySQL与迁移 | models、alembic | 配置MySQL | 隔离MySQL8.0.26真实smoke | 已运行，当前UI用SQLite |
| 登录与RBAC | core/security.py、auth.py | 登录/退出/失效 | JWT撤销/过期/归属/角色测试 | 已运行 |
| 后台任务与重审 | tasks.py、pipeline.py | 进度和历史版本 | API历史保留测试 | 已运行；重启不续跑 |
| Dashboard与系统检查 | dashboard.py、system.py、Vue页面 | 总览与连接测试 | 浏览器、真实API | 已运行 |
| Prompt/反馈/评测关联 | PromptVersion、LLMCallLog、Feedback、Evaluation | 调用日志/导出 | 单测+真实评测记录 | 已实现并运行 |
| Windows本机部署 | scripts/*.ps1 | 一键启动 | PowerShell5.1实际启停/检查 | 已运行 |
| Docker可选 | Dockerfile.*、docker-compose.yml | 可选部署 | 仅配置检查；引擎未启动 | 未做容器运行验证 |
| 代码/测试/文档/Demo | README、docs、tests、demo_data | 文档导航 | 实际检查与构建 | 已交付 |
| 真实数据训练及准确率 | evaluation、训练记录 | 展示验证边界 | 无真实数据和训练任务 | 未开展，不伪造指标 |

实际验证证据见 `docs/verification` 和完成报告；表内后端路径均相对 `backend/app`，Vue路径相对 `frontend/src`。A24附件中的展示PPT、演示视频和正式训练材料未在此次软件开发任务中制作；可使用本系统与演示脚本另行录制/编制。
