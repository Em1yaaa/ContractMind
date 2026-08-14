# ContractMind 开发环境初始化

## 1. 推荐系统

推荐 Windows 11 + PowerShell + Docker Desktop（WSL2 后端）。项目和运行缓存固定放在 `D:\Code\workspace\fwwb_ContractMind`。Docker Desktop 数据磁盘由用户自行在图形设置中迁到 D 盘；项目不会修改 Docker Desktop、Windows 环境变量或系统设置。

Linux/macOS 可运行同一技术栈，但本阶段提供的安全启动脚本是 Windows PowerShell 脚本；比赛演示以 Windows 为准。

## 2. 软件与验证

| 软件 | 推荐版本 | 验证命令 |
|---|---:|---|
| Java | 17 | `java -version` |
| Maven | 3.9+ | `mvn.cmd -version` |
| Node.js | 20.19+ | `node -v` |
| npm | 随 Node | `npm.cmd -v` |
| Python | 3.11 | `python --version` |
| Git | 稳定版 | `git --version` |
| Docker Desktop | 稳定版 | `docker --version`、`docker compose version` |

安装软件时由用户选择 D 盘路径。项目不会调整现有 JAVA_HOME、Maven 安装目录、`settings.xml`、Node/npm、Python 或 Docker Desktop 全局配置。Maven 本地仓库继续使用用户已有配置。

## 3. 项目内依赖

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
Copy-Item .env.example .env
notepad .env

Set-Location .\frontend
npm.cmd install

Set-Location ..\ai-service
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

Set-Location ..\backend
mvn.cmd test
```

如果 ai-service 没有 `requirements.txt`，按 `pyproject.toml` 的项目说明安装；不得全局 pip 安装。npm 依赖在 frontend/node_modules，Python 在 ai-service/.venv，构建结果都在 D 盘项目中。

## 4. `.env` 原则

真实 `.env` 由用户手工维护，不提交、不复制到比赛包。至少配置 JWT、MySQL、RabbitMQ、MinIO 和 Qwen。不得把 Key、密码、JWT 或真实合同粘贴到文档、问题截图或日志。

Windows 主机开发模式应使用：

```dotenv
MYSQL_HOST=localhost
RABBITMQ_HOST=localhost
MINIO_ENDPOINT=http://localhost:9000
AI_SERVICE_BASE_URL=http://localhost:8000
OCR_SERVICE_BASE_URL=http://localhost:8000
QWEN_TIMEOUT_SECONDS=120
```

若不想修改已有 `.env`，启动脚本会对 localhost 地址和 Qwen 超时做当前子进程覆盖，并明确打印覆盖说明，不回写文件。

## 5. 端口

| 服务 | 默认端口 |
|---|---:|
| Vue | 5173 |
| FastAPI | 8000 |
| Spring Boot | 8080 |
| MySQL | 3306（本机可通过 `MYSQL_EXPOSE_PORT` 改映射） |
| RabbitMQ AMQP | 5672 |
| RabbitMQ Management | 15672 |
| MinIO API/Console | 9000/9001 |

启动脚本发现占用时只报告 PID、进程名和路径，不结束陌生进程。由用户决定修改本机端口或停止冲突程序。

## 6. 启动、验证和停止

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
.\scripts\start-infrastructure.ps1
.\scripts\start-ai-service.ps1 -QwenTimeoutSeconds 120
.\scripts\start-backend.ps1 -QwenTimeoutSeconds 120
.\scripts\start-frontend.ps1
.\scripts\verify-running.ps1

# 仅停止登记的应用，不停止数据容器
.\scripts\stop-applications.ps1
```

`.runtime` 保存 D 盘临时目录、日志和 PID 登记，不得提交。日志出现故障时只分享错误码和必要堆栈，先移除合同文本、Key、密码和 Token。

## 7. IDE

- IntelliJ IDEA：Java、Spring、Maven、Lombok（若项目需要）和 Docker 支持。
- VS Code：Vue - Official、TypeScript、Python、Pylance、Docker、PowerShell。
- 文件编码统一 UTF-8，Java 17，TypeScript strict，Python Ruff。

## 8. 故障排查

- Docker 容器为空：执行 `start-infrastructure.ps1`，不要 `down -v`。
- RabbitMQ `UnknownHostException: rabbitmq`：Windows 主机使用 localhost。
- Qwen 图谱超时：以 120 秒启动 AI 和后端；检查外网、限流和明确错误码。
- OCR 首次慢：Paddle 模型加载需要时间，缓存位于 `.runtime/cache/paddle`。
- 前端 EPERM：确认 D 盘项目目录 ACL，不要修改 npm 全局缓存；脚本使用项目内 npm cache。
- Maven 依赖问题：先确认现有 `settings.xml` 和 D 盘仓库，不要由项目脚本改全局配置。
- MySQL/MinIO/RabbitMQ 连接失败：执行 `verify-running.ps1`，检查映射端口和容器 health。

备份、恢复、死信和 task/version 核对见 [低资源部署与恢复](submission/low-resource-deployment.md)。
