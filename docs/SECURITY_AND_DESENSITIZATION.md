# 安全与脱敏说明（Security & Desensitization Guide）

本仓库为比赛作品的公开源码归档版本。在整理历史版本与准备开源发布时，已对所有提交节点与文档执行脱敏和体积清理，确保仓库中**不包含任何真实 API Key、数据库密码、JWT 密钥、SSH 私钥/口令或个人运行数据**。

## 1. 已执行的脱敏措施

| 类别 | 处理方式 | 涉及文件 / 目录 |
|---|---|---|
| 环境配置与密钥 | 仅保留模板文件；所有 `.env` 及历史备份均已加入 `.gitignore` 并从 Git 历史彻底排除 | 保留 `.env.example`、`.env.local.example`、`.env.server.example`；忽略 `.env`、`.env.*`、`*.secret`、`*.key` |
| 自托管模型接口与运维文档 | 移除真实公网域名、公网/内网 IP、Bearer API Key、SSH 口令、私钥文件名及本机绝对路径，替换为占位符 | [Qwen3.8-27B-公网API使用说明.md](../Qwen3.8-27B-公网API使用说明.md)、[MODEL_SWITCHING.md](MODEL_SWITCHING.md)、[PROJECT_UNDERSTANDING_2026-11-07.md](PROJECT_UNDERSTANDING_2026-11-07.md) |
| 评测快照与前端测试 | 将自托管测试端点替换为脱敏占位地址 | [cuad-real-20261115/README.md](../evaluation/results/cuad-real-20261115/README.md)、[cuad-real-20261115/run.json](../evaluation/results/cuad-real-20261115/run.json)、[model-switching.spec.ts](../frontend/tests/model-switching.spec.ts) |
| 本地数据库、缓存与媒体大文件 | 从 Git 跟踪中排除本地运行缓存、数据库导出、上传文件、答辩演示视频/PPT 及压缩备份包 | `storage/`、`logs/`、`tmp/`、`output/`、`backup/`、`deploy/database/*.sql`、`参考资料/`（仅保留赛题说明 `A24.docx`） |

> 注：部分测试与演示脚本中出现的 `admin / Demo@2026!` 为公开文档约定的**本地演示初始口令**（在 `.env.example` 与 `README.md` 中已注明），正式部署前务必修改 `DEMO_ADMIN_PASSWORD` 与 `JWT_SECRET_KEY`。部署脚本与示例配置中的 `172.22.11.11` 为内网保留段（RFC 1918）示例地址，实际部署时请替换为目标服务器内网 IP。

## 2. 本地运行前如何恢复配置

1. **复制环境变量模板**：
   ```powershell
   Copy-Item .env.local.example .env
   ```
2. **填写本地私有配置**（`.env` 已被 `.gitignore` 忽略，不会被提交）：
   * `DB_PASSWORD` / `DATABASE_URL`：填写你本地 MySQL 8 密码（或使用 SQLite 开发模式）。
   * `JWT_SECRET_KEY`：生成不少于 32 字符的随机字符串。
   * `QWEN_API_KEY` / `LOCAL_LLM_API_KEY`：如需调用真实大模型，填入你自己的 DashScope 或自托管 OpenAI 兼容端点密钥；若仅体验全链路与自动测试，保持 `LLM_PROVIDER=mock` 即可运行。
   * `QCC_API_KEY`：仅在启用企业工商关系核验功能时按需填写。

## 3. 历史版本分支说明

* `master`：ContractMind 主线版本（FastAPI + SQLAlchemy 2 + Vue 3），按真实开发快照还原了 `2026-09-11` 基线、`2026-11-09` 阶段归档、`2026-11-11` 工作流重构前快照及 `2026-11-20` 最终比赛版本。
* `archive/v1-springboot`：保留 `2026-07` ~ `2026-08` 早期 Spring Boot + FastAPI 微服务架构开发记录，供架构演进对照。
* 配套桌面端悬浮审核组件见独立仓库 **ContractSentinel**（合同哨兵）。
