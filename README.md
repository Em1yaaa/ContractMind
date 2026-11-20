# SmartContractReview

**基于大模型的企业合同智能审核与风险预警系统**，面向 A24 比赛的完整 Windows 本机应用。产品界面名为 ContractMind。Vue 3 工作台连接真实 FastAPI 后端，支持 MySQL 8；无需模型密钥即可在 Mock 模式完成合同审核和真实扫描件 OCR。

上传 DOCX / PDF / 单图或有序多图 → 解析与 OCR → 签章候选定位 → 分类与要素 → 风险与标准比对 → 确定性评分 → 对话修订 → HTML / PDF 报告 → 人工反馈与评测。

> 当前机器演示地址：[工作台](http://127.0.0.1:5173)、[Swagger](http://127.0.0.1:8000/docs)。当前 `.env` 与模板均使用后端8000、前端5173。安装脚本不会覆盖已有 `.env`。

## 能力与验证范围

- Word 段落和表格顺序解析，电子 / 扫描 / 混合 PDF 按页处理；多张合同照片支持自然排序、人工调序并按确认顺序合成 PDF；真实 OCR 输出文字、置信度和坐标。
- 左原文、右审核结果，点击风险/要素/视觉候选定位；19 项要素、19 条初始规则、17 条企业标准、缺失提示和评分明细。
- OpenCV 红章候选、签署区域与空白辅助检查；不鉴定印章真伪，不把笔画直接断言为有效签名。
- Qwen / Local / Mock 统一 Provider，结构化输出校验、有限重试、明确降级、Prompt 版本与调用记录。
- JWT 登录、管理员/审核员权限、历史审核版本、持久化任务进度、上下文对话、可复制修订建议、反馈 JSON/JSONL 导出。
- 完整 Vue 页面、真实 Dashboard 数据、系统连接测试、合成评测入口、Windows 脚本和可选 Docker。
- 企业协同：ADMIN / BUSINESS / REVIEWER 三角色，共享法务审核池、领取与并发控制、多轮独立审核、业务版本 V1/V2…、法务修订稿与业务协商、仅法务可见的内部备注、用户与角色管理、操作日志。[协同流程与迁移说明](docs/COLLABORATION_WORKFLOW.md)
- 风险处理建议库：管理员维护风险类型 / 合同类型 / 我方身份下的处理说明、推荐修改方式、建议文本、备选方案、必须修改或允许协商、关联标准条款；AI 审核时自动匹配并由模型结合原文调整，审核员采纳 / 编辑 / 选择备选 / 拒绝并发布，业务只看到正式发布的修改意见。[建议库说明](docs/RISK_SUGGESTIONS.md)

已实际验证 Windows 上的 SQLite 全链路、独立 MySQL 8.0.26 迁移与审核、RapidOCR、93 项 pytest、5 项浏览器端到端测试以及 TypeScript / Vite 构建。当前项目已连接 Qwen 兼容接口；自动回归固定使用 Mock，不产生真实模型费用。本地推理服务、PaddleOCR 和视觉大模型仍需在对应部署环境验证。详见 [完成报告](docs/COMPLETION_REPORT.md)。

## 架构与技术栈

```mermaid
flowchart LR
  UI[Vue 3 / Element Plus / ECharts] --> API[FastAPI / JWT / RBAC]
  API --> DB[(MySQL 8 / SQLite 开发)]
  API --> Runner[本地任务执行器]
  Runner --> Pipeline[ReviewPipeline 分阶段提交]
  Pipeline --> Parse[DOCX / PyMuPDF / OCR]
  Parse --> Vision[OpenCV 候选 + 可选 VLM]
  Pipeline --> LLM[LLMService / JSON 校验]
  LLM --> Providers[Qwen / Local / Mock]
  Pipeline --> Risk[数据库规则 / 标准比对 / 评分]
  Pipeline --> Report[HTML / 中文 PDF]
  API --> Chat[多轮检索对话 / 反馈 / 评测]
```

后端：Python 3.11+、FastAPI、SQLAlchemy 2、Alembic、Pydantic 2、PyMySQL、httpx、PyJWT、Argon2、PyMuPDF、python-docx、OpenCV、RapidOCR/PaddleOCR、ReportLab。前端：Vue 3、TypeScript、Vite、Element Plus、Pinia、Vue Router、Axios、ECharts。同步数据库配合本地线程任务，单后端进程，无 Redis 依赖。

```text
backend/app/       API、模型、解析、OCR、视觉、LLM、规则、服务、报告
backend/alembic/   独立版本化迁移
backend/tests/     权限、解析、模型异常、规则、完整流程测试
frontend/src/      Vue 页面、组件、状态、API、样式
frontend/tests/    Playwright 浏览器流程
scripts/          Windows 安装、迁移、启停、检查、MySQL SQL
demo_data/        合成 DOCX、电子/扫描/混合 PDF、PNG/JPG
evaluation/       合成标注、实际预测、指标计算器
docs/             架构、部署、接口、比赛映射与验证证据
storage/          原件、页面、裁图、报告、临时文件（忽略提交）
logs/             运行日志（忽略提交）
参考资料/A24.docx   用户提供的比赛参考，保留原文件
```

## Windows 快速开始

安装 Python 3.11 x64（Python 安装器勾选 PATH / Launcher），Node.js 22.12+ 或 24，MySQL Community Server 8 x64。PowerShell 5.1/7 均可；不需要 Docker 或 Poppler。建议演示机器 8GB+ 内存，首次安装需网络；之后 Mock + RapidOCR 不调用网络。较新的 Python 版本可能需要调整 ONNX Runtime 兼容版本，已锁定验证环境为 3.11。

在项目根目录运行：

```powershell
Copy-Item .env.example .env   # 仅首次；已有配置不要覆盖
# 编辑 .env，优先按下一节配置 MySQL；未就绪可保留 SQLite
powershell -ExecutionPolicy Bypass -File scripts/setup_windows.ps1
powershell -ExecutionPolicy Bypass -File scripts/start_all.ps1
```

若 Python Launcher 没有 3.11，可传入 `-PythonExe '你的Python可执行文件路径'`。脚本创建 `.venv`、安装锁定依赖、`npm ci`、Alembic 迁移、幂等 seed、合成 Demo。后端和前端以隐藏进程运行，日志位于 `logs/`。

停止脚本创建的服务：`powershell -ExecutionPolicy Bypass -File scripts/stop_all.ps1`。它校验 PID、启动时间和脚本路径，不会按端口杀其他项目。单独调试可在两个终端运行 `scripts/start_backend.ps1` 和 `scripts/start_frontend.ps1`。

本机与校内服务器共用同一份代码，但使用完全独立的环境、端口、数据库和文件存储：

| 环境 | 前端 | 后端 | 配置文件 | Python环境 |
| --- | --- | --- | --- | --- |
| 本机开发/比赛 | 5173 | 8000 | `.env` | `.venv` |
| 校内服务器 | 5174 | 8001 | `.env.server` | `.venv-server` |

本机完整说明见 [LOCAL_DEVELOPMENT.md](LOCAL_DEVELOPMENT.md)。校内 Windows Server 2016部署见 [SERVER_DEPLOYMENT.md](SERVER_DEPLOYMENT.md)。服务器脚本不会操作已有5173、8000、7687端口或其他项目进程。

默认账号由 `.env` 的 `DEMO_ADMIN_USERNAME` / `DEMO_ADMIN_PASSWORD` 创建。模板演示值为 **admin / Demo@2026!**，数据库仅保存 Argon2 哈希。seed 不覆盖已有用户密码。正式部署应在首次初始化前改掉演示密码，设置 `APP_ENV=production` 和至少 32 字符的随机 `JWT_SECRET_KEY`；`.env` 已忽略提交。

## MySQL 配置（正式数据库）

使用 MySQL 管理账号执行以下 SQL，或在 MySQL 客户端加载 `scripts/create_mysql.sql`，自行替换示例密码：

```sql
CREATE DATABASE smart_contract_review CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'scr'@'localhost' IDENTIFIED BY 'YOUR_STRONG_PASSWORD';
GRANT ALL PRIVILEGES ON smart_contract_review.* TO 'scr'@'localhost';
```

`.env` 设置（密码中 `@ : / # %` 等字符必须 URL 编码）：

```dotenv
DATABASE_URL=mysql+pymysql://scr:YOUR_STRONG_PASSWORD@127.0.0.1:3306/smart_contract_review?charset=utf8mb4
```

然后停止后端、运行 `powershell -ExecutionPolicy Bypass -File scripts/init_db.ps1`，再启动。SQLite 数据不会自动复制到 MySQL；切换后是独立数据库，需重新上传 Demo。SQLite 开发配置为 `DATABASE_URL=sqlite:///./storage/dev.db`，**不会在 MySQL 连接失败时悄悄切库**。

也可以使用 `DB_HOST/DB_PORT/DB_NAME/DB_USER/DB_PASSWORD`分字段配置。存在任一 `DB_*`连接字段时，系统要求字段完整并通过 SQLAlchemy `URL.create()`组装连接地址，避免特殊字符密码破坏 URL。

本机数据库复制到服务器使用一次性快照：

```powershell
# 本机导出
powershell -ExecutionPolicy Bypass -File scripts/database/export-local-db.ps1
# 服务器导入
powershell -ExecutionPolicy Bypass -File scripts/database/import-server-db.ps1 `
  -SqlFile .\database\smart_contract_review.sql
```

两边数据库导入后各自独立，不连接、不实时同步。数据库不包含上传文件；需要服务器访问本机历史原件时，只能在确认脱敏后另行复制对应 `storage`子目录。

## 校内服务器部署包

推荐在本机双击 `一键生成校园网部署包.cmd`，生成包含数据库快照、预构建前端及离线运行环境的 ZIP。复制并解压到服务器后，双击 `一键部署到校园网服务器.cmd`；部署器会自动补齐缺失环境、配置独立 MySQL、启动服务并执行健康检查。

在本机生成不含 `.env`、虚拟环境、`node_modules`、日志和上传文件的 ZIP：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build-server-package.ps1
# 已先导出数据库且确认允许放入部署包时：
powershell -ExecutionPolicy Bypass -File scripts/build-server-package.ps1 -IncludeDatabaseDump
# 目标服务器不能访问外网时，同时打包官方安装程序和 Python wheels：
powershell -ExecutionPolicy Bypass -File scripts/build-server-package.ps1 `
  -IncludeDatabaseDump -BundleOfflineRuntime
```

输出为 `dist-deploy/ContractMind-Server.zip`。服务器解压、配置、数据库导入、防火墙、启动和健康检查的顺序见 [SERVER_DEPLOYMENT.md](SERVER_DEPLOYMENT.md)。

## 企业协同审核流程

三类账号（登录后按角色显示菜单，权限全部在后端校验）：

| 角色 | 主要入口 | 能做什么 |
|---|---|---|
| ADMIN 超级管理员 | 用户与角色、操作日志、全公司合同 | 账号/角色/密码管理、规则与标准维护、异常处理 |
| BUSINESS 业务经办人 | 合同智能审核、我的合同 | 登记合同信息并上传；查看进度与法务意见；与对方协商后上传新版本或反馈协商结果 |
| REVIEWER 法务审核员 | 共享审核池、合同管理 | 领取合同、查看 AI 结果、上传法务修订稿、提交审核结论、复审 |

流程：经办人提交合同与业务信息（只上传，不触发模型分析）→ 进入共享审核池 → 法务领取时系统自动执行 AI 预审 → 法务审核（通过即结束流程；需要修改可上传法务修订稿并退回业务）→ 业务与对方协商（协商一致 / 上传对方版本 / 仍需修改）→ 法务复审（领取时对最新版本重新预审）→ 审核通过后进入签署、用印。法务结论即流程终点，不存在额外审批环节。详细规则、API 与数据库迁移见 [docs/COLLABORATION_WORKFLOW.md](docs/COLLABORATION_WORKFLOW.md)。

界面按角色收敛：算力大屏、系统设置、系统运行状态、用户与角色、操作日志仅管理员可见；业务经办人仅保留提交合同、合同管理、AI 助手等与经办相关的入口；`/overview` 三角色统一为业务工作台（同一版式，按角色显示法务审核总览 / 我的合同总览 / 合同运营总览）；法务与经办人的数据大屏位于 `/board`，通过顶部「业务大屏 / 业务工作台」切换（管理员对应「算力大屏 / 业务工作台」）。左侧栏底部对全部角色展示当前模型与「企业合同智能审核引擎」标识。

账号创建：管理员在「用户与角色」新建，或 `python -m app.scripts.create_user`（密码随机、只显示一次）；代码中不存在统一初始密码。

## 规则与条款库、通知与账号管理

- **规则与条款库**：左侧单一入口，页面内以标签切换「风险规则库 / 标准条款库 / 风险处理建议库」；旧地址 `/risk-rules`、`/standard-clauses`、`/risk-suggestions` 自动重定向到对应标签。
- **通知中心**：右上角铃铛（全屏大屏内也有）展示合同审核通过 / 不予签署 / 需要修改 / 需要补充材料、业务协商一致 / 上传对方版本 / 仍需修改、业务提交新版本等事件，支持未读计数、单条已读、全部已读、点击跳转合同；数据来自 `notifications` 表。
- **用户与角色**：管理员可新建、编辑、启停、重置密码，并**删除未被业务引用的账号**（有合同、审核或协商记录时拒绝删除并提示停用，以保留历史）。
- 模型评测页面已下线（后端 `/api/v1/evaluations` 数据接口保留，便于历史结果查询，无前端入口）。

## 三种模型模式
离线演示：

```dotenv
LLM_PROVIDER=mock
VISION_PROVIDER=none
```

Qwen：

```dotenv
LLM_PROVIDER=qwen
QWEN_API_KEY=填写自己的密钥
QWEN_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
QWEN_MODEL=填写账号实际可用的模型ID
LLM_ALLOW_MOCK_FALLBACK=false
```

本地模型：

```dotenv
LLM_PROVIDER=local
LOCAL_LLM_BASE_URL=http://127.0.0.1:8001/v1
LOCAL_LLM_MODEL=本地服务实际注册的模型ID
LOCAL_LLM_API_KEY=
```

本地服务需要兼容 `POST /v1/chat/completions`；空 Key 允许，模型 ID 必填。修改 `.env` 后重启后端，进入系统设置测试。若服务不支持 JSON mode，设 `LLM_SUPPORTS_JSON=false`，仍执行结构校验。只有明确设置 `LLM_ALLOW_MOCK_FALLBACK=true` 才会在失败后切 Mock，页面/报告保留提示。[完整模型接口与故障说明](docs/LLM_PROVIDER.md)。

模型任务采用独立输出预算：分类 1000、要素 2000、风险批次 2200、条款比对 900、总结 1400、聊天 1800 token，全局 `LLM_MAX_TOKENS` 仍作为上限和回退。风险审核按最多 4 个条款/4500 字符分批、最大并发 2；标准条款比对最大并发 3。任一批失败会把阶段标为 `DEGRADED`，继续保留成功批次、规则结果和证据。

Qwen 采用逐任务思考策略：分类、要素、条款比对、总结和视觉关闭 Thinking；风险分析保留 Thinking，思考预算 1000 token，思考与答案合计最多 3200 token。合同助手单独可配置，默认思考预算 1200、总输出 3000。Qwen 请求使用 `max_completion_tokens`，Local 继续使用 `max_tokens`，Mock 不接收这些远程模型参数。

## OCR 与视觉

当前 Windows 演示配置使用 `OCR_PROVIDER=rapid`、`OCR_FALLBACK_PROVIDER=none`。基础安装包含已经验证可运行的 RapidOCR ONNX CPU 引擎及模型文件，因此它作为正式主引擎显示“已就绪”，不会被误报为降级。PaddleOCR 保留为未来可选增强：在 `.venv` 内安装 `backend/requirements-ocr.txt` 后，经真实扫描件对比验证再切换。[OCR 文档](docs/OCR.md)。

默认视觉 AI 为 `none`，CV 候选检测仍工作。启用 Qwen 视觉需 `VISION_PROVIDER=qwen`、`QWEN_VISION_MODEL` 与 Key；本地视觉用 `VISION_PROVIDER=local`、`LOCAL_VISION_MODEL`；同时确认 `LLM_SUPPORTS_VISION=true`。候选可能误检；签名无法确认时为 `UNCERTAIN`，明显空白为 `MISSING`。主体匹配保守为 `UNVERIFIED`。DOCX 当前仅正文和表格，不分析其中图片。[视觉边界](docs/VISION_INSPECTION.md)。

## 测试与比赛演示

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check.ps1
# 先启动前后端，再执行浏览器测试（默认本机 Edge）
powershell -ExecutionPolicy Bypass -File scripts/check.ps1 -Browser
# 与已运行的后端通信；根据 .env 修改端口
.venv/Scripts/python.exe -m app.scripts.smoke --base-url http://127.0.0.1:8000 --output docs/verification/api_smoke_sqlite.json
# 扩展验收PNG/JPG/混合PDF
.venv/Scripts/python.exe -m app.scripts.smoke --base-url http://127.0.0.1:8000 --all-formats --output docs/verification/api_smoke_all_formats.json
.venv/Scripts/python.exe -m app.scripts.evaluate_demo
```

pytest 使用独立临时数据库，并阻断真实模型 HTTP；不会删除开发数据库。API smoke 创建合成合同、反馈和对话；不要在真实业务数据库上演练。服务已运行时优先 `--base-url`，避免另一个 TestClient 生命周期将运行任务标为中断。

演示顺序：登录 → 智能总览 → 合同智能审核 → “扫描采购合同·签署异常” → 看 OCR 框和印章/签名候选 → 点击风险定位 → 标准条款比对 → 问“把违约责任上限改为合同金额的20%” → 下载 PDF → 标记反馈。详见 [5–8 分钟演示脚本](docs/DEMO_SCRIPT.md)。

`evaluation/evaluation_result.json` 是早期 10 份合成样本回归结果。`evaluation/datasets/contracts_v1` 新增了 30 份分层电子 DOCX 和离线评测运行器，但尚未执行真实 Qwen 全量评测。两者都不是业务准确率证明，A24 真实指标仍需独立专家标注测试集验证。详见 [评测设计](docs/EVALUATION.md)。

## Docker（可选）

在 `.env` 增加强随机 `MYSQL_PASSWORD`、`MYSQL_ROOT_PASSWORD`（应用密码建议 URL 安全字符），运行 `docker compose up --build -d`。前端 8080、后端 8000，启动前确认端口空闲；若占用，在 Compose 中改宿主端口。容器内后端只启动一个 worker。MySQL、存储与日志使用持久化卷。Docker 是补充部署文件，本机没有运行中的 Docker 引擎，未做容器运行验证；Windows 原生运行已验证。

## API 与开发文档

Swagger `/docs`，ReDoc `/redoc`，健康接口 `/api/v1/health`。接口基址固定 `/api/v1`。Swagger 登录接口返回 Token，可复制到右上角 Authorize（仅 Token，不重复加 Bearer）。[API](docs/API.md) · [数据库](docs/DATABASE.md) · [架构](docs/ARCHITECTURE.md) · [评分](docs/RISK_SCORE.md) · [需求映射](docs/COMPETITION_REQUIREMENTS.md) · [Windows 部署](docs/DEPLOYMENT_WINDOWS.md) · [安全与脱敏说明](docs/SECURITY_AND_DESENSITIZATION.md)。

## 常见问题与限制

- 启动提示表不存在：运行 `scripts/init_db.ps1`，确认 `.env` 指向期望数据库。数据库不可达会明确失败，原始错误不会含密码返回页面。
- 8000/5173 占用：改 `APP_PORT`、`FRONTEND_PORT`，同步 `CORS_ORIGINS`，脚本会传后端代理地址。先确认端口进程归属，再停止不再使用的旧项目。
- `onnxruntime` DLL 错误：使用 Python 3.11 x64 和本项目锁定版本 1.20.1，必要时安装 Microsoft VC++ 2015–2022 x64 运行库。当前机器已实际运行通过。
- npm 提示 esbuild 安装脚本受限：当前 Windows 的预编译包可完成构建，已验证；其他环境按 npm 的受信包安装策略批准 esbuild 后重新安装。
- Token 失效：重新登录。退出会撤销当前 JWT；改变 JWT 密钥会使原 Token 失效。
- 任务在重启后失败：阶段结果保留，点击重新审核创建新版本。当前不是分布式队列，不支持中断点续跑和多后端进程。
- 加密 PDF、手写合同全文 OCR、复杂多栏顺序、低清倾斜扫描、表格跨页语义仍有限；低质量页明确 warning，整份无有效文本则失败。
- 无真实数据训练、无在线法律数据库、无印章真伪鉴定、无文件自动改写、无 SSE token 流。所有审核建议需专业法务确认。

开发前阅读 [AGENTS.md](AGENTS.md)，模型、路径和密钥只从环境配置读取；上传文件、解析文字、日志和 `.env` 不纳入代码提交。
