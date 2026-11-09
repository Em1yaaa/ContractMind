# Windows 部署与故障处理

本文件描述通用本机部署。校内 Windows Server 2016、172.22.11.11、前端5174和后端8001的独立部署流程见根目录 [SERVER_DEPLOYMENT.md](../SERVER_DEPLOYMENT.md)。

## 安装顺序

1. Python 3.11 x64 + Node 22.12+/24 + MySQL 8。MySQL 单独创建应用账号和 utf8mb4 数据库；脚本不会安装/修改系统 MySQL 服务。
2. 首次复制 `.env.example` 为 `.env`，配置数据库和管理员。无 MySQL 时显式使用 SQLite 走通演示，之后按 README 切换。
3. 根目录执行 `powershell -ExecutionPolicy Bypass -File scripts/setup_windows.ps1`。自定义 Python 使用 `-PythonExe`；只装后端使用 `-SkipFrontend`；可选 Paddle 使用 `-InstallPaddle`。
4. 执行 `powershell -ExecutionPolicy Bypass -File scripts/start_all.ps1`，等待输出两个 ready 地址。
5. 进入系统设置测试 DB/LLM/OCR，上传扫描 Demo。网络断开前完成依赖和 OCR 模型安装/预热。

不需要激活虚拟环境，所有脚本都使用项目内 `.venv/Scripts/python.exe`。路径从 PSScriptRoot/源码位置解析，不含个人磁盘路径。迁移和 seed 可重复执行；不会覆盖已有 `.env` 或人工配置。

## 服务与端口

APP_HOST 默认127.0.0.1，APP_PORT默认8000，FRONTEND_PORT默认5173，当前机器使用相同端口。CORS_ORIGINS 与访问的前端源一致。前端脚本自动通过 BACKEND_URL 将 `/api` 代理到配置后端端口；直接 npm run dev 时可手工设置 BACKEND_URL。

start_all 启动隐藏 PowerShell 进程，stdout/stderr 写 logs，PID/时间/脚本路径写 storage/temp/services.json。再次启动会检测端口和应用身份，已运行就复用；冲突明确失败，不杀其他服务。stop_all 只结束身份校验成功的本项目脚本进程树。强制停止会中断审查；重启后保留已提交结果并提示重审。

单独在终端运行 `start_backend.ps1`、`start_frontend.ps1` 可直接看输出，Ctrl+C停止。调试 Uvicorn --reload 可以手工使用，但会中断任务；部署禁止多个 worker。

## MySQL

`scripts/create_mysql.sql` 是建库示例，先换掉示例密码。URL 中密码保留字符要 URL 编码。`init_db.ps1` 只迁移/seed 已配置数据库，不连接其他数据库。切换数据库前停服，同步备份 storage；不同数据库的合同 ID 可能重复，不要把两个业务数据库指向同一份正在使用的 storage，迁移时应设置独立 STORAGE_ROOT。

## 依赖与离线准备

后端 requirements-lock.txt 记录本机 Python3.11 验证版本；基础安装含 RapidOCR 模型。ONNX Runtime 固定1.20.1，解决本机较新版 DLL 加载失败。可选 PaddleOCR 3.x 单独安装与下载。若 DLL 加载失败，先核对 x64 Python、锁定依赖和 Microsoft VC++ 2015–2022 x64 运行库。不要将错误吞掉后输出模拟 OCR。

Node npm 包锁由 package-lock.json 管理；`npm ci` 复现。没有 Microsoft Edge 的机器，安装 Playwright Chromium 后设 PLAYWRIGHT_CHANNEL=chromium，再运行测试。生产构建 dist 用 Nginx/其他静态服务并转发 /api；Vite 开发服务器是本机演示方案。

## 发布前配置

更改默认管理员密码（在首次 seed 前），APP_ENV=production，JWT_SECRET_KEY 使用至少32字符随机值。仅绑定所需网络接口，远程部署加 HTTPS。文件和备份包含合同内容，访问权限由部署环境管理。前端 Token 保存在 localStorage，保持 CSP/XSS 防护并避免不可信脚本。

## 检查命令

```powershell
powershell -ExecutionPolicy Bypass -File scripts/init_db.ps1
powershell -ExecutionPolicy Bypass -File scripts/check.ps1 -Browser
.venv/Scripts/python.exe -m app.scripts.smoke --base-url http://127.0.0.1:8000
```

检查脚本失败会立即退出并指出步骤，不会继续打印虚假成功。日志只记录元数据；保留 request_id 供定位。Docker 配置存在但当前引擎未启动，属于未做容器运行验证的可选路径。
