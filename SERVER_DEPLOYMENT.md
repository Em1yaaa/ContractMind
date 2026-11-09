# ContractMind 校内 Windows Server 部署

本说明适用于 Windows Server 2016、服务器地址 `172.22.11.11`。ContractMind 使用前端5174、后端8001和服务器本机 MySQL 3306，不操作已有方太系统的5173、8000或 Neo4j 7687。

## 推荐流程：本机生成部署包，服务器双击部署

在本机项目根目录双击：

```text
一键生成校园网部署包.cmd
```

它会导出当前 MySQL 数据库快照、构建前端，并下载 Python 3.11、MySQL 8.4、VC++ 运行库和 Python wheels，生成可离线使用的：

```text
dist-deploy\ContractMind-Server.zip
```

把 ZIP 复制到服务器并解压，然后双击：

```text
一键部署到校园网服务器.cmd
```

部署器会申请管理员权限并依次完成：环境检查、缺失运行环境安装、服务器配置生成、独立 MySQL 初始化、本机数据库快照导入、Python 虚拟环境安装、数据库迁移、前后端启动、防火墙规则和健康检查。首次运行只需确认服务器校园网 IPv4，并输入管理员密码与可选的 Qwen Key；留空管理员密码时会生成密码并写入仅管理员可读的 `storage/server-access.txt`。

若部署包没有携带离线环境，部署器会从 Python、Node.js、MySQL 和 Microsoft 官方地址下载缺失组件。服务器无法访问外网时，必须使用默认的“一键生成校园网部署包”产生完整离线包。

## 1. 服务器准备

一键部署器会自动检查并补齐：

- Python 3.11 x64，并勾选 Python Launcher/PATH。
- Node.js 仅在部署包缺少预构建前端时才需要；标准部署包不要求服务器安装 Node.js。
- MySQL 8 Server和命令行客户端；MySQL作为现有 Windows Service运行。
- Microsoft Visual C++ 2015–2022 Redistributable x64，供 ONNX Runtime/OpenCV使用。

项目不需要 Poppler、Java、Tesseract、PaddleOCR、CUDA、Redis、Neo4j或 Docker。RapidOCR、PyMuPDF、OpenCV由独立 `.venv-server`安装。已有 MySQL 8 会被复用；没有 MySQL 时部署器安装只监听 `127.0.0.1:3306` 的 `ContractMindMySQL84` 服务。

## 2. 在本机生成数据库快照和部署包

推荐直接双击 `一键生成校园网部署包.cmd`。下面的命令用于需要拆分操作的情况：

在本机项目根目录执行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/database/export-local-db.ps1
powershell -ExecutionPolicy Bypass -File scripts/build-server-package.ps1 -IncludeDatabaseDump
```

第一条命令使用 `mysqldump`并交互读取本机 `scr`用户密码，生成 `deploy/database/smart_contract_review.sql`。第二条命令生成：

```text
dist-deploy/ContractMind-Server/
dist-deploy/ContractMind-Server.zip
```

SQL是生成时刻的一次性快照。服务器导入后与本机完全独立，不存在主从、同步或远程连接。

带数据库快照的 ZIP会包含业务记录、账号名和不可逆密码哈希，应按敏感资料保管，只通过可信介质复制到服务器；它不会包含 MySQL连接密码或 Qwen密钥。

数据库只保存业务记录和文件相对路径，不包含上传的合同原件、OCR页面图、视觉裁图和报告。部署包默认不携带这些可能敏感的文件。若服务器必须打开本机历史合同，先确认数据已脱敏，再另行复制本机 `storage/contracts`、`storage/pages`、`storage/crops`和`storage/reports`到服务器同名目录；不要复制 `storage/.jwt-secret`或`storage/temp`。仅展示新上传合同则无需复制历史存储。

## 3. 解压并创建服务器配置

推荐解压后双击 `一键部署到校园网服务器.cmd`，它会安全生成 `.env.server`。下面是手工配置方式：

将 ZIP 复制到服务器并解压，例如：

```powershell
New-Item -ItemType Directory -Force D:\ContractMind | Out-Null
Expand-Archive .\ContractMind-Server.zip -DestinationPath D:\ContractMind
cd D:\ContractMind\ContractMind-Server
Copy-Item .env.server.example .env.server
notepad .env.server
```

至少替换：

```dotenv
DB_PASSWORD=服务器contract_app用户密码
JWT_SECRET_KEY=至少32字符的独立随机值
DEMO_ADMIN_PASSWORD=服务器演示管理员密码
QWEN_API_KEY=服务器使用的Qwen密钥
QWEN_MODEL=账号实际可用的模型ID
```

保留以下服务器边界：

```dotenv
APP_ENV=server
APP_HOST=0.0.0.0
APP_PORT=8001
FRONTEND_PORT=5174
PUBLIC_SERVER_IP=172.22.11.11
DB_HOST=127.0.0.1
DB_PORT=3306
CORS_ORIGINS=http://172.22.11.11:5174,http://127.0.0.1:5174,http://localhost:5174
VITE_API_BASE_URL=http://172.22.11.11:8001/api/v1
```

`.env.server`不会进入部署 ZIP的后续版本，也不要通过聊天、邮件或截图传播。服务器脚本设置 `CONTRACTMIND_ENV_FILE=.env.server`，后端不会误读本机 `.env`。

## 4. 导入数据库并创建应用账号

一键部署器会在新数据库中自动导入打包的快照；检测到已有服务器数据库时会保留原数据并跳过快照导入。下面是手工导入方式：

以 MySQL 管理账号执行导入；命令会交互读取密码：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/database/import-server-db.ps1 `
  -SqlFile .\database\smart_contract_review.sql
```

目标数据库不存在时，脚本以 `utf8mb4/utf8mb4_unicode_ci`创建。目标已存在时默认要求选择：回车取消、`MERGE`保留数据后导入，或`REPLACE`明确删除并重建。日常部署不要使用 `REPLACE`。

随后进入 MySQL客户端创建专用账号；把示例密码换成与 `.env.server`相同的值：

```powershell
mysql -u root -p
```

```sql
CREATE USER IF NOT EXISTS 'contract_app'@'127.0.0.1' IDENTIFIED BY 'CHANGE_ME';
GRANT ALL PRIVILEGES ON smart_contract_review.* TO 'contract_app'@'127.0.0.1';
FLUSH PRIVILEGES;
```

不要向校园网开放3306，后端只通过服务器本机127.0.0.1访问 MySQL。

## 5. 安装独立依赖并构建前端

标准部署包已经包含前端生产构建，服务器通过 Python 静态服务运行，不依赖 Node/npm。以下脚本仍可用于手工安装或重新部署：

在项目根目录执行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/server/setup-server.ps1
```

脚本将：

1. 校验 `.env.server`、5174/8001、CORS、API地址和必要密钥；
2. 检查 Python、Node、npm和 MySQL客户端；
3. 创建项目专用 `.venv-server`；
4. 安装锁定 Python依赖和前端依赖；
5. 使用 `VITE_API_BASE_URL`执行服务器前端构建；
6. 创建存储和日志目录；
7. 执行 Alembic升级及幂等 seed，不删除已有数据。

如果数据库尚未准备好，可以首次加 `-SkipDatabase`安装依赖，数据库就绪后必须不带该参数再执行一次。

## 6. 添加本项目防火墙规则

以管理员身份打开 PowerShell：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/server/setup-firewall.ps1
```

脚本只创建：

- `ContractMind Frontend`：TCP 5174
- `ContractMind Backend`：TCP 8001

已有同名规则不会被修改。脚本不创建3306、5173、8000或7687规则，也不会删除或调整方太项目规则。

## 7. 启动和检查

日常一键启动：

```text
双击：一键启动ContractMind.cmd
双击：一键停止ContractMind.cmd
```

启动器检测到`.env.server`中的`APP_ENV=server`后，会自动调用服务器启动或停止脚本。也可以使用PowerShell：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/server/start-all.ps1
```

服务以隐藏子进程运行，日志位于：

```text
logs/server-backend.stdout.log
logs/server-backend.stderr.log
logs/server-frontend.stdout.log
logs/server-frontend.stderr.log
```

健康检查：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/server/check-server.ps1
```

脚本检查服务器本机 MySQL、前后端，以及172.22.11.11的校园网访问地址。全部通过后，其他校园网电脑访问：

```text
http://172.22.11.11:5174
```

Swagger：`http://172.22.11.11:8001/docs`。

停止 ContractMind服务器副本：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/server/stop-all.ps1
```

停止脚本只处理 `server-services.json`中经过PID、启动时间和脚本路径验证的 ContractMind进程，不会按端口结束其他项目。

## 8. 常见问题

- 端口5174或8001已占用：启动脚本会失败并显示占用进程，不会停止它。先由服务器管理员确定新的端口规划。
- 老师电脑访问不到：在服务器执行 `check-server.ps1`，确认网卡地址确为172.22.11.11、网络配置文件允许所建防火墙规则，并确认校园网没有上级 ACL。
- 前端仍请求旧地址：确认 `.env.server`中的 `VITE_API_BASE_URL`，重新运行 `setup-server.ps1`完成构建后再启动。
- MySQL认证失败：确认 `contract_app@127.0.0.1`、授权数据库及 `.env.server`密码一致。分字段配置会安全处理密码特殊字符。
- OCR DLL加载失败：确认 Python 3.11 x64、VC++ x64运行库，并重新运行安装脚本；不要安装 PaddleOCR来绕过环境问题。
- Qwen不可用：在系统设置测试文本模型，核对服务器能访问配置的 Base URL、Key和模型ID。VLM保持可选，不影响文本审核或 OpenCV候选检测。
- 服务重启：不会重建或删除数据库。被中断的审核任务会保留阶段数据并提示重新审核。

Windows Server 2016、校园网防火墙、服务器 MySQL实例和真实 Qwen网络连通性必须在目标服务器上最终验证，本机无法替代这些检查。
