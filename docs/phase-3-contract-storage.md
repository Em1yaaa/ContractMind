# ContractMind 第三阶段：合同上传与 MinIO 文件存储

## 实现范围

本阶段实现合同元数据、私有 MinIO 文件存储、上传、分页列表、详情、短期下载链接、真实删除及 Vue 合同管理页。没有加入文档解析、OCR、RabbitMQ、Redis、AI、RAG 或 Milvus。

接口：

- `POST /api/contracts`：`multipart/form-data`，字段 `file` 和可选 `contractName`。
- `GET /api/contracts?page=1&size=10`：ADMIN 查看全部，其他角色只看自己。
- `GET /api/contracts/{id}`：详情。
- `GET /api/contracts/{id}/download-url`：最长 600 秒的预签名地址。
- `DELETE /api/contracts/{id}`：删除数据库记录和 MinIO 对象。
- Swagger UI：`http://localhost:8080/swagger-ui.html`。

越权访问统一返回 404，避免通过 ID 枚举其他用户的数据；未登录或 Token 无效返回 401。

## 关键设计

- 应用启动时检查并创建 Bucket，同时移除公开 Bucket Policy。
- 对象 Key 使用 `yyyy/MM/dd/UUID.ext`，原文件名只存元数据。
- 同时校验扩展名、Content-Type 和真实文件签名；DOCX 还检查 ZIP 中的 `[Content_Types].xml` 和 `word/document.xml`。
- 允许 PDF、DOCX、JPG、JPEG、PNG，单文件最大 50 MB。
- MinIO 上传失败不会写数据库；数据库写入失败会删除已上传对象。
- 真实删除前将不超过 50 MB 的对象读入内存；MinIO 删除后若数据库事务失败，则恢复对象。
- 同一用户的相同 SHA-256 文件返回 409，不同用户可以上传同一文件。

## 软件、磁盘与端口

需要 Java 17、Maven、Node.js 20+、Docker Desktop、MySQL 8 容器和 MinIO 容器。本阶段不需要安装 Redis、RabbitMQ、OCR 或 Python 包。

检查可能冲突的端口：

```powershell
Get-NetTCPConnection -State Listen | Where-Object LocalPort -In 9000,9001,8080,5173,13306
```

端口用途：MinIO API `9000`、Console `9001`、后端 `8080`、前端 `5173`、当前项目 MySQL 宿主机端口 `13306`。如有冲突，请先自行决定停止冲突程序或调整真实 `.env`，本次没有替你修改真实 `.env`。

Docker Desktop 的程序组件和 WSL 配置可能由软件自身放在 C 盘，这是系统级行为。本项目源码、Maven 缓存、npm 缓存、临时文件和构建产物均放在 D 盘。

## 增量迁移（保留现有数据）

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
docker compose up -d mysql minio
docker compose ps mysql minio
docker exec -it contractmind-mysql mysql -uroot -p
```

输入密码进入 MySQL 后，执行文件 `docker/mysql/migrations/V003__create_contract_tables.sql` 中的 SQL。也可用 MySQL Workbench 打开该文件执行。不要把真实密码写进命令历史。

验证：

```sql
USE contractmind;
SHOW TABLES LIKE 'contract%';
SHOW CREATE TABLE `contract`;
SHOW CREATE TABLE contract_document;
SELECT COUNT(*) FROM sys_user;
```

严禁执行 `docker compose down -v`，不需要删除或重建 MySQL/MinIO 数据卷。

## 启动 MinIO 与应用

只启动本阶段需要的容器：

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind
docker compose up -d mysql minio
docker compose ps mysql minio
```

MinIO Console 为 `http://localhost:9001`。账号来自真实 `.env` 的 `MINIO_ROOT_USER`，密码来自 `MINIO_ROOT_PASSWORD`。应用启动后会自动创建私有 `contract-files` Bucket。

后端：

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind\backend
$env:MAVEN_OPTS='-Djava.io.tmpdir=D:\Code\workspace\fwwb_ContractMind\.tmp'
mvn "-Dmaven.repo.local=D:\Code\workspace\fwwb_ContractMind\.m2" spring-boot:run
```

Spring Boot 在 Windows 本机运行，因此环境变量使用 `MYSQL_HOST=localhost`、`MYSQL_PORT=13306`、`MINIO_ENDPOINT=http://localhost:9000`，不要使用容器内部主机名 `mysql` 或 `minio`。继续使用第二阶段已有的 JWT 和管理员环境变量。

前端：

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind\frontend
$env:npm_config_cache='D:\Code\workspace\fwwb_ContractMind\.npm-cache'
npm.cmd run dev
```

## PowerShell 接口验收

登录（只在本地输入真实密码）：

```powershell
$body = @{ username = 'admin'; password = '<管理员密码>' } | ConvertTo-Json
$login = Invoke-RestMethod -Method Post -Uri http://localhost:8080/api/auth/login -ContentType 'application/json' -Body $body
$headers = @{ Authorization = "Bearer $($login.accessToken)" }
```

上传与查询：

```powershell
curl.exe -X POST "http://localhost:8080/api/contracts" -H "Authorization: Bearer $($login.accessToken)" -F "file=@D:\test-files\sample.pdf" -F "contractName=测试合同"
Invoke-RestMethod -Uri 'http://localhost:8080/api/contracts?page=1&size=10' -Headers $headers
Invoke-RestMethod -Uri 'http://localhost:8080/api/contracts/1' -Headers $headers
Invoke-RestMethod -Uri 'http://localhost:8080/api/contracts/1/download-url' -Headers $headers
Invoke-RestMethod -Method Delete -Uri 'http://localhost:8080/api/contracts/1' -Headers $headers
```

权限验收：分别用 USER 和 ADMIN 登录。USER 列表不应出现他人记录，访问他人 ID 返回 404；ADMIN 能访问全部；删除 Authorization 头后 `/api/contracts/**` 返回 401 JSON。

## 自动检查

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind\backend
$env:MAVEN_OPTS='-Djava.io.tmpdir=D:\Code\workspace\fwwb_ContractMind\.tmp'
mvn "-Dmaven.repo.local=D:\Code\workspace\fwwb_ContractMind\.m2" test

Set-Location D:\Code\workspace\fwwb_ContractMind\frontend
$env:npm_config_cache='D:\Code\workspace\fwwb_ContractMind\.npm-cache'
npm.cmd run type-check
npm.cmd run build
```

## 本阶段学习路线

1. 理解 Bucket、Object Key、私有策略和预签名 URL，与本地磁盘路径的区别。
2. 学习 `MultipartFile`、MIME、Magic Number、SHA-256 和上传大小限制，并在 Swagger 中测试真假文件。
3. 跟踪 `ContractService` 的“MinIO + 数据库”补偿流程，理解数据库事务无法自动回滚外部存储。
4. 理解对象归属校验：JWT 识别当前用户，数据库 `owner_user_id` 才决定能否访问对象。
5. 调试 Vue FormData、Axios 上传进度、Element Plus Upload 和分页。

你应当能解释：为什么不能只信扩展名、为什么 Key 不用原文件名、为什么签名 URL 必须短期有效，以及为什么跨系统操作需要补偿。

## 常见问题

- Bucket 初始化失败：确认 `docker compose ps minio` 健康，检查 9000 和 `MINIO_ENDPOINT`。
- Console 能开但 SDK 连不上：9001 是管理界面，SDK 使用 9000。
- 413：文件或 multipart 请求超过限制。
- 400：检查扩展名、Content-Type、真实文件头及文件完整性。
- 下载 URL 失效：重新调用接口，地址最长有效 10 分钟。
- 表不存在：执行 V003 增量迁移，不要重建卷。
