# ContractMind 项目理解备忘（接手中）

> 生成时间：2026-11-07 · 生成者：接手 Agent · 依据：Codex 全部历史会话（2026-07-15 → 2026-11-07）、仓库内文档与代码、当前运行中的服务实测。
> 本文件是「我现在对项目的理解」，不是新的需求书，也不覆盖 `AGENTS.md`。凡与代码/实测冲突，以代码与实测为准。

---

## 0. 先看这一节：现在有两个项目副本，最新的不是当前工作目录

| 位置 | 状态 | 说明 |
|---|---|---|
| `D:\Code\workspace\fwwb\ContractMind` | **最新主干，真正在跑的就是它** | 含 11 月三块新功能（风险召回修复、多轮问答 grounding、企业关系图谱/引用优化）与 `mobile-demo/` 安卓工程。8001/5174 服务由这里的 `.venv` 和 `frontend/node_modules` 启动。 |
| `D:\Code\workspace\ContractMind`（**当前会话工作目录**） | 约 2026-10-20 的快照副本 | 是上者的**真子集**：文件只在 `fwwb` 有、不在这里的有 19 个（`services/relationships.py`、`enterprise_lookup.py`、`enterprise_risk.py`、`chat_grounding.py`、`risk_engine/candidates.py`、`api/relationships.py`、`schemas/relationships.py`、`components/RelationshipAnalysis.vue`、`RelationshipGraph.vue`、`ChatCitations.vue`、`utils/chatCitations.ts`、`types/relationships.ts`、三个新测试文件、三份新文档、`scripts/verify_enterprise_live.py`）。反向为空。 |

**结论**：任何「改代码、跑测试、看界面」的动作都应落到 `fwwb\ContractMind`；在当前目录改动会做无用功，且可能被覆盖。当前目录适合放阅读、分析、备份与文档草稿（本文件即同时写入两处）。

实测佐证（2026-11-07 17:0x）：

- 8001 监听进程：`...\fwwb\ContractMind\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001`
- 5174：`...\fwwb\ContractMind\frontend\node_modules\.bin\vite --port 5174`
- `GET /api/v1/health` → `{"status":"UP","database":{"status":"CONNECTED","engine":"mysql"},"version":"1.0.0"}`
- 另有 3306 MySQL 在跑；8000/5173 当前空闲（那是本机开发口，服务器口是 8001/5174）。

---

## 1. 项目是什么

A24 服务外包比赛作品 **「基于大模型的企业合同智能审核与风险预警系统」**，代码名 `SmartContractReview`，产品界面名 **ContractMind**。定位：企业法务/风控的合同辅助审核工作台，坚持「AI 辅助 + 人工复核」，不宣称法律结论、不鉴定签章真伪。

主链路：

```
上传 DOCX/PDF/有序多图 → 解析(PyMuPDF/python-docx) → OCR(RapidOCR) → 视觉候选(OpenCV 印章/签名)
→ 合同分类 → 19 项要素抽取 → 条款切分 → 规则预筛 → LLM 风险识别(+有限复核) → RiskMerger 合并
→ 标准条款比对/缺失检测 → 确定性评分 → 模型总结 → HTML/PDF 报告
→ 多轮合同问答(可改写条款) → 人工反馈 → 评测/材料沉淀
```

配套四端：

1. **网页正式系统**（`backend/` + `frontend/`）——唯一「正式产品」。
2. **桌面屏幕标注组件** `ContractSentinel-20261008`（与主项目并列，不在仓库内）——WPS/图片上悬浮标注风险，连 8001。
3. **手机演示 APK**（`mobile-demo/`，Android WebView 壳 + 前端资源）——可连后端登录上传，也内置约 10 秒「流程回放」样本。
4. **静态比赛原型** `ui-prototype/`——截图/交互演示用，纯本地数据，默认 4173。

---

## 2. 演进史（为什么现在是这个样子）

| 时间 | 阶段 | 关键事实 |
|---|---|---|
| 07-15 → 07-19 | **第一版：Java 微服务** | 严格按 A24 原始技术栈：Spring Boot 3 + MyBatis-Plus + Spring Security + JWT + MySQL 8 + Redis 7 + RabbitMQ 3 + MinIO + Milvus + 独立 Python/FastAPI AI 服务，Docker Compose，分「阶段 1–8」逐段交付。跑到第 7/8 阶段时暴露：AI 服务 `/ai/classify` 503、Docker 引擎异常、评测 NOT_EVALUATED、Windows 本机运维成本高。 |
| 08-13/08-14 | 短暂维护 | 小改，未成体系。 |
| **09-10** | **推倒重来（决定性转折）** | 用户在同目录下用「角色与最终目标」提示词要求 **从 0 重建**：单体 Vue3 + FastAPI + SQLAlchemy2 + MySQL 8（SQLite 显式开发项），明确「Windows 本机可跑、不加分布式服务、不要 Redis/RabbitMQ/MinIO/Milvus」。Java 版就此废弃（现仓库已无 `pom.xml`）。 |
| 09-10 → 09-29 | **主体工程 4 周冲刺** | 建 46+ OpenAPI 路径、JWT/RBAC、UUID 存储、任务阶段持久化、重审版本、规则/标准库、报告、问答、反馈、评测集 `contracts_v1`（30 份 DOCX）、`ui-prototype`、校园网部署包、算力大屏。pytest 从 39 涨到 101，Playwright 6。踩过的大坑：Qwen 未发 `enable_thinking` 导致 reasoning 吃满预算、RiskMerger 误报把 19 条压成 9 条 95 分、DOCX 表格漏抽、ONNX DLL 冲突、`.cmd` 编码（改 ASCII+CRLF）、材料里虚构过 Neo4j/LangChain/RAG/92% 全部撤回。 |
| 10-08 → 10-10 | **比赛交付冲刺** | 桌面组件环境修复（PySide6 与 Anaconda 运行库冲突、401、WPS 图片监控、双屏缩放、标注不刷新）；PPT（29 页）/解决方案 PDF（17 页）/方案概要 PDF（4 页）修订；接入自托管模型 `Qwen3.8-27B-NVFP4` 并加**前端模型切换**（默认本地，可切千问 3.8）；模型训练/微调记录；企业使用说明；演示视频配音脚本（目标 4:59）。 |
| 11-03 | **指标与质量攻坚** | ①算清精确指标并声明口径；②用真实 27B 本地模型重测 36 份合成合同：召回 72.41% 不达标 → 做「规则语言变体 + 纯正则候选进模型 + 风险 Prompt 逐项检查 + 有限复核（`risk_recheck`，≤2 批）」→ 召回 100%、精准 98.31%。③多轮问答 grounding（`v6.1-chat-grounded`）。④服务运行目录从旧副本切到 `fwwb`。 |
| 11-05 | 手机端 | `mobile-demo` 打出 1.0→1.3 APK：去「演示/离线/预置」字样、真实上传、按名称排序、约 10 秒快进式流程，默认服务器 `172.11.22.22:8001`（校园网暂不可达）。 |
| 11-06 | 企业关系 + 引用优化 | 企查查 MCP 接入（`QCC_API_KEY`）、企业关系图谱（ECharts，不引入 Neo4j）、企业风险标红（注销/吊销/可核验明细才红）、跨条款联审四组规则、问答「原文依据」卡片（条款名+页码+预览+定位）。只改网页端，未动 APK。 |
| 11-07 | 交接 | Codex 生成 `docs/AGENT_HANDOFF.md`（15860 字节、139 行）。**注意：该文件现在已不在 `fwwb\ContractMind\docs\` 里**（该目录 mtime 为 11-07 17:02，疑似被移动/删除）；原文仍可从会话日志第 17230 条 `FileChange` 记录中恢复。 |

---

## 3. 技术栈与代码地图

后端：Python 3.11 + FastAPI + SQLAlchemy 2 + Alembic + Pydantic 2 + PyMySQL + PyJWT + Argon2 + PyMuPDF + python-docx + OpenCV + RapidOCR(ONNX) + ReportLab + httpx。同步 DB + 线程任务，单进程，无 Redis/Celery。
前端：Vue 3 + TS + Vite + Element Plus + Pinia + Vue Router + Axios + ECharts。

```
backend/app/
  api/        auth chat contracts dashboard demo libraries relationships system
  services/   pipeline tasks chat chat_grounding context elements standards missing text upload
              evaluation timezone relationships enterprise_lookup enterprise_risk
  parsers/  ocr/  vision/  report/
  risk_engine/  engine(taxonomy,RiskMerger,scoring) candidates ...
  llm/ service.py + providers(qwen/local/mock) + prompts(9 个任务，VERSION=v5-risk-recall，chat=v6.1-chat-grounded)
  models/ entities.py（20 张表：users, revoked_tokens, contract_types, contracts, contract_pages,
                     contract_clauses, contract_elements, review_tasks, risk_rules, risk_findings,
                     standard_clauses, clause_comparisons, missing_clauses, visual_findings,
                     chat_sessions, chat_messages, feedback, prompt_versions, llm_call_logs, evaluations）
  schemas/ scripts(seed、smoke、evaluate_demo)
backend/tests/  13 个 test_*.py（auth/capability/chat/environment/perf/model-switching/offline-eval/
                parsing/quality/relationships/risk_llm/risk_recall/workflow）
frontend/src/views  Login, ComputeDashboard(默认 /), Dashboard(/overview), Upload(/review), Contracts,
                ContractDetail, Chat, RiskRules, StandardClauses, Feedback, Evaluation, Settings
frontend/src/components  ContractViewer, ContractChat, ChatCitations, RelationshipAnalysis, RelationshipGraph ...
frontend/tests  workspace / model-switching / contract-chat / relationships / chat-citations (.spec.ts)
scripts/  setup_windows, start_all/stop_all/start_backend/start_frontend, init_db, check.ps1,
          build-server-package, verify_enterprise_live.py, database/export|import
evaluation/ datasets(contracts_v1) fixtures results/<run-id> live_local_benchmark.py metrics.py chat_quality.py
mobile-demo/ Android WebView 工程（app/、web/、scripts/、verification/、dist/*.apk、一键生成APK.cmd）
ui-prototype/ 静态比赛原型（4173）
demo_data/ 合成 DOCX/电子PDF/扫描PDF/混合PDF/PNG/JPG
storage/  contracts|pages|crops|reports|relationships|temp（UUID 存储，不入库不入版本管理）
```

`/api/v1` 前缀固定；`/docs`、`/redoc`、`/api/v1/health` 可用。Swagger 的 Authorize 只填 Token（不加 Bearer 前缀）。

---

## 4. 核心机制与「不变量」

**流水线阶段**（`services/pipeline.py`，每阶段提交、可标 SUCCESS/DEGRADED/FAILED，进度真实推进）：
`PARSE(5) → OCR(15) → VISUAL_ANALYSIS(28) → CLASSIFICATION(36) → ELEMENT_EXTRACTION(43) → … 风险/标准/评分 → 总结`，结果写 `review_tasks.result_snapshot`；重审 **新增版本**、保留历史、查询默认当前版本。

**模型层**：业务只经 `LLMService`；`qwen | local | mock` 三 Provider 同接口；所有输出先过 Pydantic，证据必须逐字来自原文，失败/降级必须显式可见（`LLM_ALLOW_MOCK_FALLBACK=false` 时不偷偷降级）。逐任务 token 预算与 Qwen/Local 不同参数（Qwen 用 `max_completion_tokens` + 逐任务 Thinking 开关；Local 用 `max_tokens`，并且 `LOCAL_LLM_SUPPORTS_JSON=false`、`LOCAL_LLM_RISK_ENABLE_THINKING=false` 已成为本地默认，避免强制 JSON 与 reasoning 吃满预算）。

**风险引擎**：数据库 `risk_rules`（初始 19 条，canonical taxonomy + 别名）+ 模型输出 → 同类型同条款/证据重叠合并为 HYBRID（置信度 +≤0.03、上限 0.98）→ 确定性评分（聚合风险在有具体风险时不计分）。11 月新增：语言变体（无上限责任/任意终止/自行判断验收/既有知识产权转让/公开信息永久保密）、自然日与比例前置的违约金正则、**纯正则规则也作为候选进模型**、`risk_recheck` 有限复核（≤2 批、≤3 条款、受字符预算约束、只针对「规则有疑点但模型未识别」）。

**标准条款**：锚点+关键词+相似度召回 → 模型比对 → 差异；`required` 缺失进缺失清单并影响评分；主体匹配保守（MISSING / PARTIAL_MATCH / MATCH / UNVERIFIED）。

**问答**：`context.py` 检索（条款编号含「第十二条/第12条」、主题、最近修改对象；最多 8 条原条款、原文预算 24000 字符、近 12 条历史、独立带上一版建议稿）→ `chat.py` 编排 + `chat_grounding.py` 校验（引用须属于已提供原文、改写须对应完整真实条款、核对 20%/25% 等数值、限制无依据数值）→ 有界纠正（含 JSON 引号未转义的针对性修复）→ 失败不保存、前端保留输入可重试。审核版本不一致返回 409。建议稿不覆盖原文件、不自动重算分数。

**企业关系**：`relationships.py`（权限/版本隔离 + 证据图谱）、`enterprise_lookup.py`（企查查 MCP，只允许固定 HTTPS 地址与工具白名单）、`enterprise_risk.py`（标红=注销/吊销/可核验明细；「有记录·待核验」「资料不足·待核验」不显示为安全）。额度纪律：进页面不查、默认 2 项工具、其余按需、24h 全量结果缓存/5min 部分失败缓存、≤2 跳、≤100 主体/版本、图最多 18 节点。跨条款联审为 4 组确定性规则（付款↔验收、责任上限↔例外、仲裁↔诉讼、保密↔披露），每条线索连接 ≥2 个条款并保留逐字原文/页码/条款号。

**安全与合规红线**（`AGENTS.md` + 历次用户明确要求）：
文件 UUID 存储；下载须认证 + 合同归属校验；不记录正文/密码/Token/密钥；HTML 报告转义；密钥只从环境变量来、不进前端/报告/日志；禁止伪造法律结论、签章真实性、评测成绩；不做 Git 操作（不 commit/push/branch）；不改 MySQL 结构与既有评分；不改 `QWEN_API_KEY`；**自动测试固定 Mock，绝不耗真实模型额度**；真实接口（Qwen/企查查）只在命令行显式 `--allow-real-llm` / `--confirm-live-query` 才调用。

---

## 5. 配置现状（已脱敏，取自 `fwwb\ContractMind\.env`）

| 项 | 值 |
|---|---|
| 端口 | `APP_PORT=8001`、`FRONTEND_PORT=5174`（本机开发口 8000/5173 为另一套） |
| 数据库 | MySQL 8 `smart_contract_review`（`scr` 账号，密码在 `.env`；SQLite 为显式开发选项，**不会**在 MySQL 失败时静默切库） |
| 默认模型 | `LLM_PROVIDER=local` → `https://<SELF_HOSTED_LLM_HOST>/v1`，`Qwen3.8-27B-NVFP4`（自托管，公网 HTTPS + Bearer，非离线） |
| 备选模型 | `qwen` → dashscope 兼容模式，`qwen3.8-max-0902` |
| 降级 | `LLM_ALLOW_MOCK_FALLBACK=false` |
| 视觉 | `VISION_PROVIDER=none`（OpenCV 候选照常工作，VLM 关闭） |
| OCR | `OCR_PROVIDER=rapid`、`OCR_FALLBACK_PROVIDER=none`（RapidOCR 为正式主引擎，不报降级） |
| 上传 | 单文件 30MB、文档 ≤100 页 |
| 企业查询 | `QCC_API_KEY`（企查查 MCP；额度有限，用户明确要求少调） |
| 上下文 | `LLM_CONTEXT_LENGTH=32768`，Local 侧 `LOCAL_LLM_CONTEXT_LENGTH=262144`，超时 180s，重试 0 |

账号：演示管理员为 `admin`（口令见 `.env`；数据库只存 Argon2 哈希）；另可按需配置审核员账号（口令见本地环境文件）。对外材料若需账号请向项目维护者索取，不写进文档。

---

## 6. 验收与数字（务必带口径）

**工程验证（Mock/隔离环境）**：pytest **185 通过**（11-06 最新）、Playwright **17 通过**、`vue-tsc` 与 Vite build 通过、Ruff 通过（`evaluation/results` 历史快照有 5 项既有告警，未为过检改写历史记录）。

**真实模型效果（`Qwen3.8-27B-NVFP4`，36 份合成合同 / 7 类 / 247 要素标注 / 10 类风险 / 58 风险正例，2026-11-03 重测，230 次调用全成功无降级）**：

| 指标 | 值 | 计算 |
|---|---:|---|
| 分类准确率 | 97.222222% | 35÷36 |
| 要素抽取 F1 | 99.595142% | TP246 / FP1 / FN1 |
| 风险精准率 | 98.305085% | 58÷59 |
| 风险召回率 | 100.000000% | 58÷58 |
| 风险 F1 | 99.145299% | 116÷117 |

另 20 条冻结正反对照（10 正 10 负）精准/召回/F1 均 100%。修复前同集为：分类 100%、要素 98.56%、精准 100%、**召回 72.41%**、F1 84%。

**历史 4B LoRA 离线评测**（另一口径，勿混用）：30 份 → 分类 100%、要素 F1 100%（仅 10 个已标注字段）、风险精准 100%、召回 89.09%、F1 94.23%。

**企查查真实验收**（11-06）：公开企业 1 家、**2 次工具调用**、HTTP 200、返回 35 个风险维度、重复请求命中缓存、0 次真实大模型调用。

**必须记住的口径纪律**：以上全部是**合成数据**成绩；要素标注**缺「争议解决方式」**（旧集）；风险只覆盖 **9→10 类**；不等于真实企业合同、不等于含 OCR/视觉的端到端准确率；4B 微调实验 ≠ 当前 27B 服务。写进材料时必须区分「已实现 / 已验证 / 目标值」。

证据目录：`docs/verification/`（pytest-*.xml、playwright*.json、api_smoke*.json、ui-*.png、enterprise-live-acceptance.json、chat-citations-summary.json）、`evaluation/results/<run-id>/`（summary.json / predictions.json / REPORT.md / COMPARISON.md）。

---

## 7. 我判断的缺口与风险（按优先级）

1. **双副本分裂**（最高）：旧副本 `D:\Code\workspace\ContractMind` 会被误当主线改动；且当前会话工作目录正是它。建议统一到 `fwwb\ContractMind`，旧目录只留备份。
2. **8001 上疑似两个 uvicorn**：`34920`（Anaconda python，持有监听）与 `50256`（项目 `.venv`）同时存在，属历史重启残留。有概率导致「改了代码没生效 / 环境错乱」，应确认并只留一个。
3. **校园服务器未验证**：`172.11.22.22:8001` 当前不可达；服务器侧只做过 `-CheckOnly`，依赖、MySQL 导入、防火墙、5174/8001 可达性、Qwen 外网均未真机验收。
4. **APK 落后**：`mobile-demo` 停留在 1.3，未包含企业关系、问答引用、召回修复；且未在 Android 真机/模拟器验收。
5. **评测集覆盖**：要素缺「争议解决方式」（新 6 份补充样本已补，但主集未重标）；风险类型只测到 10 类（代码定义 14 类）；没有独立法务盲测集。
6. **能力边界未闭环**：PaddleOCR 未装未测；VLM 关闭；DOCX 内嵌图片不做视觉；无 SSE 流式；无分布式续跑；印章不鉴定真伪。
7. **桌面组件遗留**：M2 两项锚点失效测试未过；「运行期间 ContractMind 文件未变化」自检项曾失败（129/130）。
8. **材料一致性**：PPT/说明书/演示脚本里的指标、模型称谓（开源 vs 云端）、私有化边界需与 11-03 新数字和 11-06 新功能同步；姓名的「张镌枫/张镌峰」待报名表确认。
9. **仓库状态**：`fwwb` 无 git；当前目录 `.git` 只有一条 2026-09-11 09:08 的 baseline 提交（"baseline: Codex generated working version"）。用户长期要求「不做 Git 操作」，我不会擅自提交。

---

## 8. 我接下来的工作方式（除非用户另有指令）

1. **所有改动落在 `fwwb\ContractMind`**；先把当前目录定位为只读参考。
2. 改动前先读 `AGENTS.md` + 相关 `docs/*.md`；改 API 不破坏 `/api/v1`；改 schema 同步 Alembic。
3. 分层守规矩：HTTP/权限在 `api/`，用例在 `services/`，规则与评分在 `risk_engine/`，模型只走 `LLMService`。
4. 验证顺序（成本从低到高）：
   ```powershell
   cd D:\Code\workspace\fwwb\ContractMind
   .\.venv\Scripts\python.exe -m ruff check backend evaluation --exclude evaluation/results
   .\.venv\Scripts\python.exe -m pytest backend/tests -q            # 全 Mock
   cd frontend; npm.cmd run type-check; npm.cmd run build
   # 需要时：
   $env:FRONTEND_URL='http://127.0.0.1:5174'; npx.cmd playwright test tests
   # 显式真实调用（会花钱/耗额度，必须用户同意）
   .\.venv\Scripts\python.exe evaluation/live_local_benchmark.py --run-id <id>
   .\.venv\Scripts\python.exe scripts/verify_enterprise_live.py --confirm-live-query
   ```
5. 结果落地：新证据写 `docs/verification/`，新评测单独 `evaluation/results/<run-id>/`，不覆盖历史；文档更新到 `docs/`。
6. 不擅自：重启用户正在演示的服务、清空 `storage/`、改 `.env` 密钥、动 MySQL 结构、做 Git 操作、批量消耗 Qwen/企查查额度。
7. 汇报风格：先说结论与可用入口，再说改了哪几个文件、跑了哪些验证、哪些仍是「未验证」。

---

## 9. 取证来源（便于复核）

- Codex 会话（`<USER_HOME>\.codex\sessions\`）：
  - 2026-07-15~08-14 共 8 个早期会话（路径 `D:\Code\workspace\fwwb_ContractMind`，Java 微服务期）
  - `2026\09\10\rollout-2026-09-10T23-50-15-01a08c03-…jsonl`（364MB，2026-09-10 → 11-07 的完整主线）
- 本次抽取的中间件（可复用）：`D:\Code\workspace\ContractMind\tmp\codex_review\`
  - `extract.py` / `collect.py` / `segment.py`：会话 → 纯文本（user / assistant / 压缩摘要）
  - `u_jul_aug.md`、`u_sept.md`、`u_oct_nov.md`、`a_*.md`、`all_compacted.md`
- 仓库文档：`README.md`、`AGENTS.md`、`LOCAL_DEVELOPMENT.md`、`SERVER_DEPLOYMENT.md`、`docs/COMPLETION_REPORT.md`、`docs/PROJECT_AUDIT_2026-09-12.md`、`docs/MODEL_SWITCHING.md`、`docs/RISK_RECALL_OPTIMIZATION.md`、`docs/CHAT_QUALITY_OPTIMIZATION.md`、`docs/ENTERPRISE_RELATIONSHIPS.md`、`docs/DESIGN_SYSTEM.md`、`docs/EVALUATION.md`
- 实测：`GET http://127.0.0.1:8001/api/v1/health`、`Get-NetTCPConnection`、`Get-CimInstance Win32_Process`
