# ContractMind

> 当前已完成第五阶段：基于 RabbitMQ 的合同异步解析、可靠发布确认、手动 ACK、数据库幂等、TTL 重试、死信、心跳恢复、前端轮询与 ADMIN 任务管理。启动、迁移和验收见 [第五阶段文档](docs/phase-5-async-parsing.md)。尚未开发 LLM、RAG、合同分类、要素抽取或风险审核。

当前已完成第四阶段“合同文档解析与文本预处理”：支持 PDFBox、POI、PaddleOCR 服务、文本清洗、分段、解析状态与前端预览。启动、迁移和验收见 [第四阶段文档](docs/phase-4-document-parsing.md)。第三阶段资料仍见 [合同上传与 MinIO 文档](docs/phase-3-contract-storage.md)。

ContractMind 是一套基于大语言模型的企业合同智能审核与风险预警系统。目标流程为：合同上传 → 文档解析 → 合同类型识别 → 关键要素抽取 → 风险条款识别 → 标准条款比对 → 审核报告生成 → 用户反馈优化。

当前仓库已完成应用骨架、登录与角色鉴权、合同上传与 MinIO 私有存储、PDF/DOCX/图片解析和文本预处理。尚未开发合同分类、要素抽取、风险审核、LLM、RAG、Milvus 检索或审核报告。

## 技术架构

- 前端：Vue 3、TypeScript、Vite、Element Plus
- 后端：Java 17、Spring Boot 3.x、Maven、MyBatis Plus、Spring Security、JWT
- OCR 服务：Python 3.11、FastAPI、PaddleOCR（当前只负责图片 OCR）
- 数据与中间件：MySQL 8.0、Redis 7、RabbitMQ 3、MinIO、Milvus 2、Etcd
- 部署：Docker、Docker Compose、Nginx（应用接入阶段引入）

浏览器/客户端 → Nginx → Vue 前端与 Spring Boot API；后端通过 RabbitMQ 调度 AI 服务，业务数据进入 MySQL，缓存进入 Redis，原始合同进入 MinIO，Embedding 向量进入 Milvus。Milvus 使用 Etcd 保存元数据并使用 MinIO 保存对象数据。

## 目录结构

```text
ContractMind/
├── frontend/                 # Vue 3 前端工程骨架
├── backend/                  # Spring Boot 后端工程骨架
├── ai-service/               # FastAPI AI 服务工程骨架
├── docker/
│   ├── mysql/init.sql        # 数据库与 sys_user 基础表初始化
│   ├── redis/redis.conf      # Redis 持久化配置
│   ├── rabbitmq/             # RabbitMQ 扩展配置预留目录
│   ├── minio/                # MinIO 扩展配置预留目录
│   └── milvus/               # Milvus 扩展配置预留目录
├── scripts/                  # 环境检查、启动和停止脚本
├── docs/environment.md       # 完整开发环境初始化文档
├── .env.example              # 环境变量模板（可提交）
├── docker-compose.yml        # 本地基础服务编排
└── README.md
```

## 环境要求

推荐 Windows 11 + WSL2 + Docker Desktop；Linux 和 macOS 也受支持。最低需要 Git、Java 17、Maven 3.9、Node.js 20 LTS、Python 3.11、Docker Engine/Desktop 与 Docker Compose v2。建议为 Docker 分配至少 8 GB 内存、4 核 CPU 和 20 GB 可用磁盘；运行 Milvus 时推荐 12 GB 以上内存。

详细安装说明见 [开发环境初始化文档](docs/environment.md)。

如果你正在边学边做，请先阅读 [学习与开发路线](docs/learning-roadmap.md)，再按 [第一阶段启动指南](docs/phase-1-quickstart.md) 验证三个应用。

登录鉴权的配置、启动和学习说明见 [第二阶段 JWT 鉴权文档](docs/phase-2-auth.md)。

## 第一次安装与启动

在 WSL2、Linux、macOS 的 Bash 中执行：

```bash
git clone <repository-url> ContractMind
cd ContractMind
cp .env.example .env

# 必须修改 .env 中的示例密码；QWEN_API_KEY 可在开发 AI 服务前再配置
bash scripts/check-env.sh
bash scripts/start.sh
```

查看服务状态：

```bash
docker compose --env-file .env ps
docker compose --env-file .env logs -f
```

基础入口：

- MySQL：`localhost:3306`
- Redis：`localhost:6379`
- RabbitMQ AMQP：`localhost:5672`
- RabbitMQ 管理台：<http://localhost:15672>
- MinIO API：<http://localhost:9000>
- MinIO Console：<http://localhost:9001>
- Milvus gRPC：`localhost:19530`
- Milvus metrics/health：<http://localhost:9091>
- Etcd：`localhost:2379`（仅用于本地诊断）

登录用户名和密码以本机 `.env` 为准。

## 停止与清理

停止容器并保留数据：

```bash
bash scripts/stop.sh
```

重新启动仍会使用原命名卷。只有在明确需要清空本地数据时，才执行以下破坏性命令：

```bash
docker compose --env-file .env down -v
```

> 当前已有数据库包含需保留的用户与中文显示名称，角色升级必须执行 `docker/mysql/migrations/V002__add_user_role_code.sql`。当前项目禁止执行上述 `down -v`，除非未来已完成独立备份并明确决定废弃全部数据。

## 开发启动流程

第一次运行的完整顺序：

1. 按 `docs/environment.md` 安装并验证开发工具。
2. 将 `.env.example` 复制为 `.env`，修改所有示例密码并配置必要密钥。
3. 执行 `bash scripts/start.sh` 启动 Docker 基础设施。
4. 首次创建 MySQL 命名卷时，镜像会自动执行 `docker/mysql/init.sql`。
5. 后续在 `backend/` 启动 Spring Boot 后端。
6. 后续在 `frontend/` 启动 Vite 前端。
7. 后续在 `ai-service/` 激活 Python 虚拟环境并启动 FastAPI。

> 当前阶段只有第 1–4 步可执行；三个应用目录刻意保持为空。

## 常见问题

- Docker 启动后服务仍显示 `starting`：Milvus 首次启动可能需要下载镜像和初始化存储；先执行 `docker compose ps`，再查看对应服务日志。
- 修改 `init.sql` 没有效果：初始化脚本只在 MySQL 数据目录为空时执行。开发期需重新初始化时先确认数据可删除，再执行 `docker compose down -v` 后重启。
- `.env` 中改了容器端口却无法连接：应用在容器网络内使用服务名和容器端口，例如 `mysql:3306`；宿主机才使用映射端口。
- Windows 无法执行 `.sh`：在 WSL2 终端执行；也可以直接运行等价的 `docker compose --env-file .env up -d`。
- 其他问题：参见 [故障排查](docs/environment.md#九故障排查)。

## 开发规范

- 分支建议：`main` 保持可发布，功能使用 `feature/<scope>`，修复使用 `fix/<scope>`。
- Commit 建议遵循 Conventional Commits，例如 `feat: ...`、`fix: ...`、`docs: ...`、`chore: ...`。
- 禁止提交 `.env`、API Key、真实合同、客户数据、密码、私钥和生产日志。
- 配置通过环境变量注入；仓库只保存无敏感信息的 `.env.example`。
- Java 使用 UTF-8、Java 17；TypeScript 开启严格模式；Python 使用独立虚拟环境并固定依赖版本。
- 数据库结构变更在业务开发阶段统一引入 Flyway 或 Liquibase；不要依赖手工修改数据库。
- API 使用统一错误码、请求追踪 ID 和结构化日志；敏感字段不得写入日志。
- Pull Request 至少通过格式检查、单元测试、依赖安全检查和配置验证。
- 合同文件与模型输入按敏感数据处理，开发数据必须脱敏并遵守最小权限原则。

## 版本基线

| 组件 | 推荐/固定版本 |
|---|---|
| Java | 17 LTS |
| Spring Boot | 3.x（创建工程时固定补丁版本） |
| Maven | 3.9.x |
| Node.js | 20 LTS |
| Python | 3.11.x |
| MySQL 镜像 | 8.0.40 |
| Redis 镜像 | 7.4.2-alpine |
| RabbitMQ 镜像 | 3.13.7-management-alpine |
| MinIO 镜像 | RELEASE.2024-05-28T17-19-04Z |
| Etcd 镜像 | v3.5.16 |
| Milvus 镜像 | v2.4.23 |
| Docker | 当前稳定版，Compose v2 |
