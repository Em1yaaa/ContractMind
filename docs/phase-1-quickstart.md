# 第一阶段应用骨架启动指南

## 目标

本阶段验证三件事：Spring Boot 能连接 MySQL，Vue 能通过 Vite 代理访问后端，FastAPI 能独立运行。此阶段没有合同业务功能。

## 1. 启动基础设施

在项目根目录创建本地配置：

```bash
cp .env.example .env
```

修改 `.env` 中的示例密码，然后启动服务。初学阶段可先节省资源，只启动当前需要的 MySQL：

```bash
docker compose --env-file .env up -d mysql
docker compose --env-file .env ps
```

## 2. 启动后端

打开第一个终端：

```bash
set -a
source .env
set +a
cd backend
mvn spring-boot:run
```

验证：

```bash
curl http://localhost:8080/api/health
curl http://localhost:8080/actuator/health
```

运行测试：

```bash
cd backend
mvn test
```

如果 IDEA 启动后连接 MySQL 失败，确认 Run Configuration 中配置了根目录 `.env` 的变量，或先使用上面的终端方式启动。

## 3. 启动前端

打开第二个终端：

```bash
cd frontend
npm install
npm run dev
```

访问 <http://localhost:5173>。后端已启动时页面显示“后端连接正常”。首次 `npm install` 会生成 `package-lock.json`，应提交该锁文件。

前端校验：

```bash
npm run type-check
npm run build
```

## 4. 启动 AI 服务

打开第三个终端：

```bash
cd ai-service
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

访问：

- 健康检查：<http://localhost:8000/health>
- Swagger 文档：<http://localhost:8000/docs>

运行测试和代码检查：

```bash
pytest
ruff check .
```

Windows PowerShell 的虚拟环境激活命令：

```powershell
.venv\Scripts\Activate.ps1
```

## 5. 推荐启动顺序

1. Docker Desktop。
2. MySQL 容器。
3. Spring Boot 后端。
4. Vue 前端。
5. FastAPI AI 服务。

RabbitMQ、Redis、MinIO、Etcd、Milvus 在当前骨架阶段可以不启动。等开发对应模块时再逐个引入。

## 常见错误

- `java: command not found`：未安装 JDK 17或 `PATH` 未配置。
- Maven 显示 Java 版本不是 17：修正 `JAVA_HOME` 后重新打开终端。
- `Communications link failure`：MySQL 容器未健康、端口冲突或 `.env` 凭据不一致。
- `npm install` 失败：确认 Node.js 至少为 20.19，并检查代理/网络。
- 首页显示后端未连接：直接访问 `http://localhost:8080/api/health`，再检查 Vite 终端的代理错误。
- `No module named fastapi`：没有激活 `.venv`，或依赖安装命令未成功。
- PowerShell 禁止激活脚本：优先在 WSL2 执行；或按学校/个人电脑安全策略调整当前用户执行策略。

