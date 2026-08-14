# ContractMind 开发环境初始化文档

本文只描述工程初始化与本地基础设施。应用代码尚未创建。

## 一、系统要求

### 推荐方案：Windows 11 + WSL2 + Docker Desktop

推荐将源码放在 WSL2 的 Linux 文件系统中，并在 WSL2 Bash 内运行 Maven、Node、Python 和脚本。该组合兼顾 Windows 办公软件与 Linux 服务端开发体验，Docker Desktop 可直接使用 WSL2 后端；路径、文件权限、Shell 行为和 CI/生产 Linux 环境也更一致。避免把高频读写项目放在 `/mnt/c` 或 `/mnt/d`，否则 Node 依赖安装和文件监听可能变慢。

建议资源：4 核 CPU、12 GB Docker 内存、20 GB 可用磁盘。8 GB 内存通常能启动基础服务，但 Milvus 与后续应用同时运行时余量较小。

### Windows 11

1. 在“启用或关闭 Windows 功能”中启用“适用于 Linux 的 Windows 子系统”和“虚拟机平台”。
2. 管理员 PowerShell 执行 `wsl --install`，重启后安装 Ubuntu LTS。
3. 安装 Docker Desktop，启用“Use the WSL 2 based engine”和对应发行版的 WSL Integration。
4. 在 WSL2 内完成 Git、Java、Maven、Node 和 Python 安装。

纯 Windows PowerShell 也能执行 Docker Compose，但本项目提供的 `.sh` 脚本应在 WSL2 或 Git Bash 中运行。

### Linux

推荐 Ubuntu 22.04/24.04 LTS 或同等级发行版。需要 64 位内核、Docker Engine、Compose v2 插件和当前用户的 Docker 使用权限。生产/共享主机不要为方便而放宽 Docker 权限；本地开发若加入 `docker` 组，重新登录后生效。

### macOS

支持当前仍获安全更新的 macOS。安装 Docker Desktop、Homebrew 和命令行开发工具。Apple Silicon 使用 ARM64 镜像；本文镜像均为常见多架构镜像，但若个别旧版镜像无 ARM64 构建，Docker 会模拟运行且性能下降。

## 二、开发软件安装

版本管理器适合开发机，系统包管理器适合固定服务器。团队应以项目最终锁定的小版本为准。

### 1. Java 17

- Windows/WSL2/Linux：安装 Eclipse Temurin 17 或发行版 OpenJDK 17，例如 Ubuntu 执行 `sudo apt install openjdk-17-jdk`。
- macOS：`brew install --cask temurin@17`。
- 配置 `JAVA_HOME` 指向 JDK 17，并将其 `bin` 加入 `PATH`。

验证：

```bash
java -version
javac -version
echo "$JAVA_HOME"
```

### 2. Maven 3.9.x

- 可使用 Maven Wrapper（后端工程创建后优先）或从 Apache Maven 下载 3.9.x 二进制包。
- Ubuntu 可使用包管理器，但需确认版本满足要求；macOS 可执行 `brew install maven`。
- 手动安装时设置 `MAVEN_HOME` 并将 `$MAVEN_HOME/bin` 加入 `PATH`。

验证：

```bash
mvn -version
```

输出应同时显示 Maven 3.9.x 和 Java 17。

### 3. Node.js 20 LTS

推荐使用 nvm 管理 Node 版本：安装 nvm 后执行：

```bash
nvm install 20
nvm use 20
node -v
npm -v
```

Windows 原生环境可使用 nvm-windows；macOS 也可用 Homebrew，但版本管理器更方便团队切换。

### 4. Python 3.11

- Ubuntu/WSL2：使用系统仓库、deadsnakes（需评估来源）或 pyenv 安装 Python 3.11。
- Windows：从 Python 官方安装器安装，并勾选加入 `PATH`。
- macOS：`brew install python@3.11` 或使用 pyenv。

验证并为后续 AI 服务准备隔离环境：

```bash
python3.11 --version
python3.11 -m venv ai-service/.venv
source ai-service/.venv/bin/activate
python --version
pip --version
```

Windows 原生激活命令为 `ai-service\.venv\Scripts\Activate.ps1`。当前阶段不要安装业务依赖。

### 5. Git

- Windows：安装 Git for Windows；WSL2 内再执行 `sudo apt install git`。
- Ubuntu/Debian：`sudo apt install git`。
- macOS：`xcode-select --install` 或 `brew install git`。

验证与基础配置：

```bash
git --version
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

### 6. Docker Desktop / Docker Engine

- Windows、macOS：安装 Docker Desktop 稳定版。Windows 使用 WSL2 backend。
- Linux：按 Docker 官方仓库说明安装 Docker Engine 和 `docker-compose-plugin`，不要混用旧版 `docker-compose` v1。

验证：

```bash
docker --version
docker compose version
docker run --rm hello-world
```

若最后一条失败，先确保 Docker Desktop/daemon 已启动。

## 三、IDE 配置

### IntelliJ IDEA

- Project SDK 设置为 JDK 17，Maven Runner JRE 同样选择 JDK 17。
- 启用 EditorConfig、UTF-8 和“保存时格式化”（团队规则确定后再统一开启）。
- 推荐插件：Spring/Spring Boot（Ultimate 内置能力更完整）、Maven、Docker、Vue.js、Python（或单独使用 PyCharm）、EnvFile、SonarLint。

### VS Code

推荐扩展：

- Java：Extension Pack for Java、Spring Boot Extension Pack。
- Vue：Vue - Official（Volar）；Vue 3 项目不要同时启用 Vetur。
- Python：Python、Pylance、Ruff。
- Docker：Docker 扩展。
- 通用：ESLint、Prettier、EditorConfig、Dev Containers（可选）。

工作区编码统一为 UTF-8，换行符推荐 LF。Windows 上建议在 WSL2 中使用 `code .` 打开项目。

## 四、环境变量设计

仓库提供 `.env.example`，首次运行执行：

```bash
cp .env.example .env
```

`.env` 已被 Git 忽略。必须修改其中所有示例密码，严禁提交真实 Qwen API Key。变量分组如下：

- MySQL：`MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_DATABASE`、`MYSQL_USERNAME`、`MYSQL_PASSWORD`、`MYSQL_ROOT_PASSWORD`、`MYSQL_EXPOSE_PORT`。
- Redis：`REDIS_HOST`、`REDIS_PORT`、`REDIS_PASSWORD`、`REDIS_EXPOSE_PORT`。
- RabbitMQ：`RABBITMQ_HOST`、`RABBITMQ_PORT`、`RABBITMQ_MANAGEMENT_PORT`、`RABBITMQ_USERNAME`、`RABBITMQ_PASSWORD`、`RABBITMQ_VHOST`。
- MinIO：`MINIO_HOST`、`MINIO_API_PORT`、`MINIO_CONSOLE_PORT`、`MINIO_ROOT_USER`、`MINIO_ROOT_PASSWORD`、`MINIO_BUCKET`。
- Qwen：`QWEN_API_KEY`、`QWEN_API_BASE_URL`、`QWEN_MODEL`、`QWEN_EMBEDDING_MODEL`。
- Milvus/Etcd：`MILVUS_HOST`、`MILVUS_PORT`、`MILVUS_METRICS_PORT`、`MILVUS_DATABASE`、`ETCD_HOST`、`ETCD_PORT`。

容器间连接使用服务名（如 `mysql:3306`、`redis:6379`）；从宿主机启动应用时，主机名应使用 `localhost` 和对应映射端口。后续 Spring Boot/FastAPI 可通过 profile 将这两种场景分开。

## 五、Docker 基础运行环境

`docker-compose.yml` 包含 MySQL、Redis、RabbitMQ、MinIO、Etcd 和 Milvus。所有镜像均固定版本，不使用 `latest`；所有服务加入 `contractmind-network`；业务数据写入 Docker 命名卷；健康检查用于显示就绪状态并控制 Milvus 依赖启动顺序。

固定镜像版本：

| 服务 | 镜像版本 | 宿主机端口 |
|---|---|---|
| MySQL | `mysql:8.0.40` | 3306 |
| Redis | `redis:7.4.2-alpine` | 6379 |
| RabbitMQ | `rabbitmq:3.13.7-management-alpine` | 5672、15672 |
| MinIO | `minio/minio:RELEASE.2024-05-28T17-19-04Z` | 9000、9001 |
| Etcd | `quay.io/coreos/etcd:v3.5.16` | 2379 |
| Milvus | `milvusdb/milvus:v2.4.23` | 19530、9091 |

Etcd 在本地开发环境映射 2379 端口，便于诊断；应用正常运行时仍应通过 Docker 网络中的 `etcd:2379` 访问。RabbitMQ 管理台、MinIO Console 和 Etcd 端口只应在本地开发网络使用。

## 六、项目目录说明

- `frontend/`：Vue 3 + TypeScript + Vite Web 界面。
- `backend/`：Spring Boot 业务 API、鉴权、任务编排与数据访问。
- `ai-service/`：文档解析、模型调用、Embedding 和审核推理服务。
- `docker/`：中间件初始化及预留扩展配置。
- `scripts/`：跨 WSL2/Linux/macOS 的 Bash 运维脚本。
- `docs/`：架构、环境、接口和运维文档。

当前只创建目录，不写应用代码。

## 七、第一次运行与日常命令

```bash
# 1. 检查工具
bash scripts/check-env.sh

# 2. 创建本地配置并修改密码
cp .env.example .env

# 3. 校验 Compose 展开结果
docker compose --env-file .env config --quiet

# 4. 拉取并启动服务
bash scripts/start.sh

# 5. 查看健康状态和日志
docker compose --env-file .env ps
docker compose --env-file .env logs -f milvus
```

MySQL 初始化仅在 `mysql-data` 卷第一次创建时执行，脚本会创建 `contractmind` 数据库和基础 `sys_user` 表，不包含其他业务表。

后续应用工程创建后，完整启动顺序是：基础设施 → 后端 → 前端 → AI 服务。实际也可先启动 AI 服务再启动后端，但团队应在联调文档中固定一种顺序。

停止服务且保留数据：

```bash
bash scripts/stop.sh
```

## 八、服务验证

```bash
docker compose --env-file .env ps
docker compose --env-file .env exec mysql mysqladmin ping -uroot -p
docker compose --env-file .env exec redis redis-cli -a "$REDIS_PASSWORD" ping
docker compose --env-file .env exec rabbitmq rabbitmq-diagnostics -q ping
curl -f http://localhost:9000/minio/health/live
curl -f http://localhost:9091/healthz
```

第一条命令中服务最终应为 `healthy`。MySQL 命令会交互式要求输入 `.env` 中的 root 密码。若当前 shell 未加载 `.env`，Redis 命令中的变量为空；可先执行 `set -a; source .env; set +a`。

## 九、故障排查

### MySQL 连接失败

1. 执行 `docker compose ps mysql` 和 `docker compose logs mysql`。
2. 确认宿主机连接使用 `localhost:${MYSQL_EXPOSE_PORT}`，容器连接使用 `mysql:3306`。
3. 检查 3306 是否被本机 MySQL 占用；必要时只修改 `.env` 的 `MYSQL_EXPOSE_PORT`。
4. 若修改初始化脚本后表未变化，这是命名卷已存在。先备份数据；确认可删除后执行 `docker compose down -v` 再启动。

### Redis 连接失败

确认客户端携带 `REDIS_PASSWORD`；容器内地址为 `redis:6379`。检查 `docker compose logs redis`，并用 `docker compose exec redis redis-cli -a '<password>' ping` 验证。密码含 `#`、空格或 `$` 时 `.env` 解析可能不符合预期，开发密码建议使用安全的字母数字组合。

### RabbitMQ 无法启动

检查 5672/15672 端口、磁盘空间和 `docker compose logs rabbitmq`。修改默认账号只对新数据卷生效；已有卷会保留原账号。需要重建前先确认消息数据可删除。

### MinIO 无法访问

API 端口是 9000，控制台是 9001。确认没有把 API 地址当作控制台；执行 `curl http://localhost:9000/minio/health/live`。若凭据被修改，Milvus 使用的 MinIO 凭据也必须来自同一 `.env`。

### Milvus 启动失败

Milvus 依赖 Etcd 和 MinIO 健康。依次查看：

```bash
docker compose --env-file .env ps
docker compose --env-file .env logs etcd
docker compose --env-file .env logs minio
docker compose --env-file .env logs milvus
```

常见原因是内存不足、磁盘空间不足、依赖未健康或旧卷与配置不一致。Docker Desktop 建议至少分配 8 GB，联调推荐 12 GB。不要在未备份时删除卷。

### Docker 端口冲突

Windows 使用 `Get-NetTCPConnection -State Listen` 或 `netstat -ano`，Linux/macOS 使用 `ss -lntp`/`lsof -i` 查找占用。优先修改 `.env` 中宿主机映射端口，不要改容器内部固定端口；同步修改宿主机应用 profile。

### Python 依赖安装失败

确认 Python 为 3.11、虚拟环境已激活、pip 属于该虚拟环境：

```bash
python --version
python -m pip --version
python -m pip install --upgrade pip setuptools wheel
```

如编译依赖失败，安装对应系统编译工具和头文件；如网络/证书失败，先修复代理或 CA 配置，不要关闭 TLS 校验。业务依赖创建后应使用锁定文件保证可复现。

### Docker 镜像拉取失败

确认 Docker daemon、DNS、代理和镜像仓库访问正常。公司网络应按安全规范配置 Docker Desktop/daemon 代理。不要随意把固定版本改成 `latest`。

## 十、版本管理与后续工程约束

| 工具/框架 | 推荐版本策略 |
|---|---|
| Java | 17 LTS |
| Spring Boot | 3.x，初始化时固定精确补丁版本 |
| Maven | 3.9.x，并提交 Maven Wrapper |
| Node.js | 20 LTS，提交 `.nvmrc` 或工具版本文件 |
| Vue / Vite | 创建工程时固定版本并提交 lockfile |
| Python | 3.11.x，依赖使用锁定文件 |
| Docker Desktop/Engine | 受支持的最新稳定版，使用 Compose v2 |
| MySQL / Redis / RabbitMQ / MinIO / Etcd / Milvus | 使用 Compose 中固定镜像标签 |

升级基础镜像时应单独提交，阅读发行说明，在空白卷和保留数据卷两种场景测试启动、健康检查、数据读写和回滚。生产环境不得直接复用本文的开发密码、端口暴露或单节点拓扑。
