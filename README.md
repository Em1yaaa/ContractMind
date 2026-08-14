# ContractMind

ContractMind 是基于 Qwen API 的企业合同智能审核与风险预警系统。浏览器只访问 Spring Boot；Spring Boot 负责鉴权、合同数据、MinIO 文件和 RabbitMQ 任务，FastAPI 负责 PaddleOCR 与 qwen-plus 协议适配。

## 当前真实能力

- JWT 登录、`ADMIN / LAW_USER / USER` 角色及合同所有者隔离。
- PDF、DOCX、JPG/JPEG/PNG 上传到私有 MinIO；50 MB、MIME、文件签名和 SHA-256 校验。
- DOCX、文本 PDF、扫描 PDF、图片解析；EXIF 与 0/90/180/270 度 OCR 校正。
- `contract.audit.*` 统一 RabbitMQ 审核任务：持久消息、Confirm/Return、manual ACK、有限重试、死信、心跳和恢复扫描。
- Qwen 严格 JSON 分类、五类关键要素、12 类风险、MySQL 标准条款比对和证据定位。
- 版本化 MySQL 合同图谱、跨条款风险、HTML 报告、浏览器打印/导出 PDF、结构化反馈与人工修正、合同修改咨询。
- ADMIN 审核任务与标准条款管理。

正式模型路线仅为 `QwenApiProvider / qwen-plus`，未进行参数微调。不使用 Redis、Milvus、Etcd、Neo4j、ChatGLM、LoRA、本地模型或双模型。分类 Accuracy、要素 F1、风险 Precision/Recall 均为 `NOT_EVALUATED`，不能用置信度或工程测试通过率代替指标。

第八阶段的离线评测基础设施已就绪，但仓库没有独立人工标注的 50 份测试合同。准备合规脱敏数据后，使用 `ai-service\.venv\Scripts\python.exe -m evaluation.run_all`；标准答案与模型预测必须分离，测试集不得用于 Prompt 优化。

## 技术栈

- 前端：Vue 3、TypeScript、Vite、Element Plus、Pinia、Axios。
- 后端：Java 17、Spring Boot 3.5、Spring Security、MyBatis-Plus、MySQL 8。
- AI：Python 3.11、FastAPI、PaddleOCR、Qwen API。
- 中间件：RabbitMQ 3、MinIO、Docker Compose。

## 环境与 D 盘约束

推荐 Windows 11 + PowerShell + Docker Desktop，安装 Java 17、Maven 3.9+、Node.js 20.19+、Python 3.11 和 Git。项目位于 `D:\Code\workspace\fwwb_ContractMind`。项目脚本仅设置子进程环境，TEMP、pip、Paddle、npm 和 Maven 临时目录在 `.runtime`；不修改 Java/Maven/Node/Python/Docker Desktop 全局配置。

Docker Desktop 数据磁盘由用户在 `Settings > Resources > Advanced > Disk image location` 手工设置到 D 盘，项目不会自动修改。详见 [开发环境](docs/environment.md) 和 [低资源部署与恢复](docs/submission/low-resource-deployment.md)。

## 首次部署

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
Copy-Item .env.example .env
notepad .env
```

用户手工填写数据库、RabbitMQ、MinIO 密码、JWT_SECRET 和 QWEN_API_KEY；不得提交 `.env`。保持 `COMPETITION_MODEL_ROUTE=QWEN_API_ONLY`、`LLM_PROVIDER=qwen_api`。现有数据库只执行尚未应用的向前迁移，不重建卷。

## 一键分步启动

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
.\scripts\start-infrastructure.ps1
.\scripts\start-ai-service.ps1 -QwenTimeoutSeconds 120
.\scripts\start-backend.ps1 -QwenTimeoutSeconds 120
.\scripts\start-frontend.ps1
.\scripts\verify-running.ps1
.\scripts\verify-end-to-end.ps1
```

基础设施脚本只启动 MySQL、RabbitMQ、MinIO。Windows 主机连接它们使用 localhost；Docker 容器之间才使用 Compose 服务名。脚本只输出 `QWEN_API_KEY loaded=True/False`，不输出 Key。访问 `http://127.0.0.1:5173`。

## 安全停止

```powershell
.\scripts\stop-applications.ps1
```

该脚本只停止由上述脚本登记且创建时间匹配的 AI/后端/前端进程，不按名称终止陌生 java/python/node，也不停止 Docker 数据服务。禁止执行 `docker compose down -v`，禁止删除命名卷。

## 测试与构建

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind\backend
mvn.cmd test
Set-Location ..\ai-service
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider
.\.venv\Scripts\python.exe -m ruff check . --no-cache
Set-Location ..\frontend
npm.cmd run type-check
npm.cmd run build
Set-Location ..
docker compose config --quiet
```

安全比赛包：

```powershell
.\scripts\build-competition-package.ps1
```

输出为 `dist\competition-package` 和 `dist\ContractMind-competition-package.zip`，包含构建报告和 SHA-256 清单；排除 `.env`、真实合同、缓存、依赖、构建目录和 Docker 数据，并执行源目录/成品双重敏感扫描。

## 主要 API

- `POST /api/auth/login`、`GET /api/auth/me`。
- `POST /api/contracts`、`GET /api/contracts`、`GET /api/contracts/{id}`、下载地址和删除。
- `POST /api/contracts/{id}/audit`（202）、`GET /audit-status`、`GET /audit-result`、`GET /audit-report`、`GET /graph`。
- `POST /api/contracts/{id}/feedback`（正确/错误/遗漏/人工修改）、`POST /api/contracts/{id}/chat-advice`。
- `GET /api/admin/audit-tasks`、`POST /api/admin/audit-tasks/{taskId}/retry`、死信摘要。
- `/api/admin/standard-clauses` 的查询、新增、修改和删除。

## 常见问题

- RabbitMQ 主机名无法解析：Windows 后端必须使用 localhost；`start-backend.ps1` 已做进程级覆盖，不修改 `.env`。
- 图谱阶段超时：20 秒通常不足，使用 `-QwenTimeoutSeconds 120`。
- Qwen 401/403：仅在本机检查 `.env` Key，不分享 Key 或日志全文。
- 端口冲突：脚本显示 PID、进程名和路径，但不自动终止；由用户确认后处理。
- DOCX 被 `FILE_INVALID` 拒绝：检查文件是否实际为旧 `.doc` 却使用 `.docx` 扩展名。
- 审核失败：查看 audit-status 明确错误码、RabbitMQ 队列和 ADMIN 任务页；旧成功版本仍保留。

## 提交材料

- [项目概览](docs/submission/project-overview.md)
- [详细方案](docs/submission/detailed-solution.md)
- [用户手册](docs/submission/user-manual.md)
- [演示视频脚本](docs/submission/demo-video-script.md)
- [PPT 大纲](docs/submission/ppt-outline.md)
- [项目介绍 PPT](docs/submission/ContractMind-project-introduction.pptx)
- [模型开发记录](docs/submission/model-development-record.md)
- [数据集说明](docs/submission/dataset-description.md)
- [团队日志模板](docs/submission/team-work-log-template.md)
- [低资源部署与恢复](docs/submission/low-resource-deployment.md)

## 开发约束

不得记录合同全文、Key、密码或完整 Token。模型输出必须通过白名单、严格 Schema 和证据校验；后端授权不能依赖前端。数据库只使用向前迁移，不自动 DROP。真实合同、评测原始数据和秘密禁止进入 Git 与比赛包。
