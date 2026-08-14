# 第二阶段：登录与 JWT 鉴权

本阶段实现了 `sys_user` 数据库认证、单字段角色授权、BCrypt 密码、JWT 签发与校验、受保护接口、Vue 登录页、Pinia 登录状态、Axios Token 拦截器和路由守卫。

## 角色模型与增量迁移

当前阶段使用 `sys_user.role_code` 单字段角色方案，不引入完整多表 RBAC。只允许以下三个角色：

- `ADMIN`：系统管理员，可以访问 `/api/admin/**`。
- `LAW_USER`：法务用户，当前与普通认证用户具有相同基础访问权限，后续业务阶段再细分。
- `USER`：普通用户。

已有数据库必须执行一次增量迁移文件：

```text
docker/mysql/migrations/V002__add_user_role_code.sql
```

迁移内容：

```sql
ALTER TABLE sys_user
ADD COLUMN role_code VARCHAR(32) NOT NULL DEFAULT 'USER'
COMMENT '角色编码：ADMIN、LAW_USER、USER'
AFTER email;

UPDATE sys_user
SET role_code = 'ADMIN'
WHERE username = 'admin';
```

该迁移只新增字段并更新 admin 的角色，不删除表、不清空数据、不修改密码、不修改 `display_name`。迁移只能执行一次；重复执行会因列已存在而失败。

Windows PowerShell 执行迁移：

```powershell
cd D:\Code\workspace\fwwb_ContractMind
Get-Content -Raw .\docker\mysql\migrations\V002__add_user_role_code.sql |
  docker compose --env-file .env exec -T mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" contractmind'
```

验证字段与 admin 角色：

```powershell
docker compose --env-file .env exec mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" contractmind -e "SHOW COLUMNS FROM sys_user LIKE '\''role_code'\''; SELECT id,username,display_name,role_code,status FROM sys_user WHERE username='\''admin'\'';"'
```

必须先迁移，再启动新版后端，否则旧表缺少 `role_code` 时用户查询会失败。

## 一、开始前更新 `.env`

第一阶段已经创建过 `.env` 的同学，需要手动从 `.env.example` 增加以下配置。项目不会自动修改你的本地 `.env`：

```dotenv
JWT_SECRET=<至少32字节的随机密钥>
JWT_EXPIRATION_MINUTES=120
INITIAL_ADMIN_USERNAME=admin
INITIAL_ADMIN_PASSWORD=<至少12位的初始密码>
INITIAL_ADMIN_DISPLAY_NAME=系统管理员
```

在 D 盘项目终端生成随机 JWT 密钥：

```bash
openssl rand -base64 48
```

将输出复制到 `JWT_SECRET`。不要把真实密钥提交到 Git，也不要使用 `.env.example` 中的示例值。

`INITIAL_ADMIN_PASSWORD` 只在用户名不存在时用于创建用户，后续修改环境变量不会重置数据库中的密码。这能避免每次启动都覆盖用户密码。当前阶段尚未实现修改密码页面。

## 二、启动

先启动 MySQL：

```bash
docker compose --env-file .env up -d mysql
docker compose --env-file .env ps mysql
```

启动后端：

```bash
set -a
source .env
set +a
cd backend
mvn spring-boot:run
```

Windows PowerShell 可以在 IDEA Run Configuration 中配置环境变量；不要直接用 PowerShell `source` 命令。

启动前端：

```powershell
cd frontend
npm.cmd run dev
```

访问 <http://localhost:5173/login>，使用 `INITIAL_ADMIN_USERNAME` 和首次启动时设置的密码登录。

## 三、接口说明

### 登录

```http
POST /api/auth/login
Content-Type: application/json

{
  "username": "admin",
  "password": "你的密码"
}
```

成功返回 `accessToken`、有效期和用户信息。用户名或密码错误统一返回 401，不透露用户名是否存在。

### 当前用户

```http
GET /api/auth/me
Authorization: Bearer <accessToken>
```

没有 Token、Token 无效或已过期时返回 401。

返回字段保持兼容并新增角色：`id`、`username`、`displayName`、`roleCode`。

### 管理员权限探测

```http
GET /api/admin/ping
Authorization: Bearer <accessToken>
```

只有数据库当前角色为 `ADMIN` 的用户可以访问，成功返回：

```json
{
  "status": "UP",
  "message": "admin access granted"
}
```

Token 中也携带 `roleCode` claim，便于客户端展示，但后端授权不会信任该 claim。JWT 过滤器会根据 Token 的用户名重新查询 `sys_user.role_code`，因此管理员被降权后，旧 Token 也不能继续使用管理员权限。

### 401 与 403

- `401 Unauthorized`：没有登录、Token 无效、签名不正确或 Token 已过期。
- `403 Forbidden`：身份已经通过认证，但数据库角色没有访问当前资源的权限。例如 `USER` 访问 `/api/admin/ping`。

两种错误均返回 JSON，不返回 Spring Security 默认 HTML 页面。

## 四、你需要理解的代码

- `SecurityConfig`：哪些接口公开，哪些接口需要认证，以及 JWT 过滤器的位置。
- `DatabaseUserDetailsService`：Spring Security 如何从 `sys_user` 读取用户。
- `RoleCode`：角色白名单以及非法数据库角色回退为 `USER` 的最小权限策略。
- `JwtService`：Token 的签发、签名验证和过期时间。
- `JwtAuthenticationFilter`：如何从 `Authorization: Bearer` 请求头恢复用户身份。
- `AdminUserInitializer`：为什么只创建不存在的初始用户。
- `stores/auth.ts`：Pinia 如何保存用户状态。
- `services/http.ts`：Axios 如何自动携带 Token、遇到 401 如何退出。
- `router/index.ts`：未登录用户为什么无法访问 `/dashboard`。

浏览器 Token 使用 `sessionStorage`，关闭当前标签页后消失。它比长期存入 `localStorage` 更适合当前开发阶段，但仍必须防范 XSS；任何用户输入都不能用 `v-html` 直接渲染。

## 五、验证命令

后端测试与构建缓存全部放在 D 盘项目目录：

```powershell
$env:MAVEN_OPTS='-Djava.io.tmpdir=D:\Code\workspace\fwwb_ContractMind\.tmp'
mvn "-Dmaven.repo.local=D:\Code\workspace\fwwb_ContractMind\.m2" test
```

前端 npm 缓存放在 D 盘：

```powershell
$env:npm_config_cache='D:\Code\workspace\fwwb_ContractMind\.npm-cache'
npm.cmd install
npm.cmd run type-check
npm.cmd run build
```

PowerShell 启动后端时，可让 Spring Boot 读取当前 PowerShell 中的环境变量；本项目不会修改真实 `.env`：

```powershell
cd D:\Code\workspace\fwwb_ContractMind\backend
$env:JWT_SECRET='<你的至少32字节密钥>'
$env:MYSQL_HOST='localhost'
$env:MYSQL_EXPOSE_PORT='3306'
$env:MYSQL_DATABASE='contractmind'
$env:MYSQL_USERNAME='contractmind'
$env:MYSQL_PASSWORD='<你的数据库密码>'
mvn spring-boot:run
```

登录并验证 ADMIN 权限：

```powershell
$body = @{ username = 'admin'; password = '<你的admin密码>' } | ConvertTo-Json
$login = Invoke-RestMethod -Method Post -Uri 'http://localhost:8080/api/auth/login' -ContentType 'application/json' -Body $body
$token = $login.accessToken
$login.user
Invoke-RestMethod -Method Get -Uri 'http://localhost:8080/api/admin/ping' -Headers @{ Authorization = "Bearer $token" }
```

验证 USER 返回 403：使用数据库中一个非 admin 测试账号，将其 `role_code` 设置为 `USER`，登录取得 Token 后执行：

```powershell
try {
  Invoke-RestMethod -Method Get -Uri 'http://localhost:8080/api/admin/ping' -Headers @{ Authorization = "Bearer $userToken" }
} catch {
  $_.Exception.Response.StatusCode.value__
}
```

输出应为 `403`。不要为了测试修改 admin 的角色。自动化测试 `SecurityEndpointTest` 已覆盖 ADMIN=200、USER=403、未登录=401。

## 六、常见问题

- 启动提示 `Could not resolve placeholder 'JWT_SECRET'`：旧 `.env` 没有新增 JWT 配置。
- 启动提示初始密码不安全：修改 `INITIAL_ADMIN_PASSWORD`，至少 12 位且不能使用示例值。
- 修改初始密码后仍无法登录：用户已经创建，环境变量不会覆盖数据库密码。请使用已有密码；不要重建数据卷。
- 后端提示 `Unknown column 'role_code'`：尚未执行 `V002__add_user_role_code.sql`。
- 登录返回 401：检查用户名、密码、用户 `status` 是否为 1。
- 前端刷新后回到登录页：Token 过期、JWT 密钥变化，或后端 `/api/auth/me` 无法访问。
- 前端接口返回 403/401：在浏览器 Network 中确认请求是否携带 `Authorization: Bearer ...`。

## 七、本地环境冲突说明

当前机器的 Docker CLI 会读取 `C:\Users\Admin\.docker\config.json`，并且当前会话无权访问 Docker Engine named pipe。因此本轮没有擅自启动容器或迁移 Docker 配置。

Docker Desktop 的镜像和命名卷通常位于其 Linux 虚拟磁盘中，默认位置可能在 C 盘。若要求 Docker 数据也完全不占用 C 盘，需要你先在 Docker Desktop 设置中确认 Disk image location，并决定是否迁移到 D 盘。迁移属于本机全局设置变更，本项目不会自动执行。

## 现有数据库保护要求

本次角色修复必须保留现有 MySQL 数据和已修复的中文 `display_name`。禁止执行：

```text
docker compose down -v
```

也不要删除 MySQL 命名卷、删除 `sys_user`、执行 `TRUNCATE` 或重新运行首次初始化流程。只能执行上面的 V002 增量迁移。
