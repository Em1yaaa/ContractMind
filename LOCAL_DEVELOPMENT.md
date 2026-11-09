# 本机开发与比赛演示

服务器部署改造不会改变本机运行方式。本机仍读取项目根目录 `.env`，使用自己的 MySQL、上传目录和模型配置，不依赖校内服务器。

## 地址和配置

| 服务 | 本机地址 |
| --- | --- |
| 前端（原始脚本默认） | `http://127.0.0.1:5173` |
| 后端（原始脚本默认） | `http://127.0.0.1:8000` |
| 一键启动前端 | `http://127.0.0.1:5174` |
| 一键启动后端 / Swagger | `http://127.0.0.1:8001` / `http://127.0.0.1:8001/docs` |
| MySQL | `127.0.0.1:3306/smart_contract_review` |

已有 `.env`继续使用，不要用 `.env.server`覆盖它。新机器可以从 `.env.example`开始；需要一份明确的本机 MySQL 模板时使用 `.env.local.example`，填写其中所有 `CHANGE_ME`。

## 安装和启动

依赖已经安装后，可直接双击项目根目录的：

```text
一键启动ContractMind.cmd
一键停止ContractMind.cmd
```

一键启动使用前端5174、后端8001，避开本机已有的5173和8000；它不会修改`.env`中的数据库、Qwen或其他配置。启动完成后会自动打开浏览器。启动器会自动识别本机与服务器副本：存在有效`.env.server`时调用服务器脚本，否则调用本机脚本。

也可以继续使用PowerShell命令。原始命令不传端口时仍读取`.env`中的默认值：

```powershell
cd D:\Code\workspace\fwwb\ContractMind
powershell -ExecutionPolicy Bypass -File scripts/setup_windows.ps1
powershell -ExecutionPolicy Bypass -File scripts/start_all.ps1
```

显式使用与一键启动相同的端口：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start_all.ps1 -FrontendPort 5174 -BackendPort 8001
```

停止本机服务：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/stop_all.ps1
```

本机脚本使用项目内 `.venv`。服务器脚本使用另一套 `.venv-server`，并使用独立状态文件，因此不会混用环境或停止对方进程。

## 本机数据库

当前数据库名为 `smart_contract_review`。可以继续使用现有 `DATABASE_URL`；也可以使用 `DB_HOST/DB_PORT/DB_NAME/DB_USER/DB_PASSWORD`分字段配置。分字段配置会优先生成 SQLAlchemy URL，密码中的 `@ : / # %`等字符不需要手工编码。

数据库迁移和幂等初始化：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/init_db.ps1
```

该命令不会删除已有合同、用户或审核历史。

## 与服务器环境的隔离

- 普通本机脚本读取 `.env`。
- `scripts/server`下的脚本只读取 `.env.server`。
- 本机原始脚本默认使用5173/8000；根目录一键启动器改用5174/8001。服务器副本也使用5174/8001，但运行在另一台电脑上，因此不会互相占用端口。
- 两边 MySQL 都监听各自电脑的127.0.0.1:3306，没有实时同步或远程依赖。
- `STORAGE_ROOT=storage`始终相对各自项目副本解析，因此上传文件也相互独立。
