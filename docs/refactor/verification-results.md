# 2026-07-18 自动验证结果

| 检查 | 结果 |
|---|---|
| Backend `mvn.cmd test` | 91 tests，0 failures，0 errors |
| Backend `mvn.cmd -DskipTests package` | BUILD SUCCESS |
| AI Service pytest | 16 passed |
| AI Service Ruff | All checks passed |
| Evaluation metrics unit tests | 2 passed |
| Frontend `npm.cmd run type-check` | passed |
| Frontend `npm.cmd run build` | passed；仅有主 chunk > 500 kB 的 Vite 性能警告 |
| Docker Compose services | mysql、rabbitmq、minio |
| Docker Compose volumes | mysql-data、rabbitmq-data、minio-data |
| 禁止技术/旧路由/密钥模式扫描 | 当前运行配置、前端、AI、README、提交与验收文档零结果 |
| 空评测数据保护 | 正确退出并输出 NOT_EVALUATED |

尚未完成：真实 Qwen Key 端到端调用、V007 在用户现有库的人工执行、五类匿名标注集指标、浏览器视觉验收和比赛 ZIP 生成。

ZIP 未生成原因：本机 PowerShell ExecutionPolicy 禁止执行 `.ps1`。脚本语法已通过 Parser 验证。是否使用一次性 `-ExecutionPolicy Bypass` 应由用户决定，本次没有更改系统策略。

本次工具还观察到 Docker CLI 自动读取 Windows 用户目录下的 Docker Desktop 配置并因沙箱权限产生警告；这是 Docker Desktop 的用户级配置路径，不是项目输出。另一次系统 `python` 命中了非项目 Python，随后所有评测均改用 D 盘项目的 Python 3.11 虚拟环境。
# 统一审核重试幂等故障修复（2026-07-18）

## 根因审计

- `contract_audit_version.uk_audit_version_task(task_id)` 正确约束一个任务只能有一个审核版本，索引未删除、未放宽。
- 第一次消费由 `AuditExecutionService.execute` 在解析完成后调用旧的 `createVersion`，创建 `taskId -> auditVersionId` 和合同级 `versionNo`。
- RabbitMQ 重试消息保留相同 `taskId`、`messageId`，仅增加消息 attempt；旧实现每次执行仍无条件计算 `MAX(version_no)+1` 并 INSERT，所以第二次或第三次消费撞上 `uk_audit_version_task`。
- `taskId` 表示一次用户审核请求及其 RabbitMQ 任务；`auditVersionId` 是该任务稳定的结果容器主键；`versionNo` 是同一合同的用户审核版本序号。消息重试三者都不变，只有新的“重新审核”请求才创建新 task、新 auditVersionId 和下一个 versionNo。
- 原测试只覆盖提交任务和 RabbitMQ 拓扑，没有让同一 task 完成“503 -> retry -> success”的数据库版本创建路径，也没有并发唯一键测试，因此未发现问题。
- 审计确认分类和报告存在唯一键重复风险；要素会撞 `(audit_version_id, element_code)`；风险、条款、图谱边和交叉风险缺少足够唯一约束，会累积重复行。它们已统一改为按 auditVersionId 原子替换当前阶段。
- 旧 `finish` 是同类内部调用的 `protected @Transactional`，不会经过 Spring 代理，事务注解实际不生效。现改用明确的 `TransactionTemplate` 划分每个阶段及最终成功切换事务。

## 修复

- 新增 `AuditVersionService.getOrCreate`：先按 task_id 查询；不存在时锁定 contract 行后分配 versionNo；并发命中且仅命中 `uk_audit_version_task` 时重新查询获胜版本。任何其他 `DuplicateKeyException` 原样抛出。
- 每次消息重试复用同一个 auditVersionId。重试采用明确的“完整重跑”规则：先原子清理该 BUILDING/FAILED 版本的物化阶段结果，再逐阶段原子替换。模型调用日志不清理，并记录 attempt_count。
- 报告、版本 SUCCESS 和 contract 展示字段在同一最终事务提交。`AuditResultService` 仍只查询最新 SUCCESS，因此新审核失败不会覆盖旧成功版本。
- AI Service 与后端统一保存 `LLM_NOT_CONFIGURED`、`LLM_AUTHENTICATION_FAILED`、`LLM_RATE_LIMITED`、`LLM_TIMEOUT`、`LLM_SERVICE_UNAVAILABLE`；错误日志不含 API Key 或合同全文。

## 修改与测试

- 后端新增版本幂等服务、消息重试测试、并发唯一键冲突测试、阶段清理测试和错误码测试。
- AI Service 新增未配置、认证、限流、网络、上游 5xx、超时错误测试。
- `mvn.cmd test`：102 tests，0 failures，0 errors，BUILD SUCCESS。
- `python -m pytest -p no:cacheprovider`：19 passed。
- `python -m ruff check . --no-cache`：All checks passed。

## 数据与环境保证

- 未修改真实 `.env`，未执行 `docker compose down -v`，未启动数据库迁移，未删除或更新任何现有数据。
- 原 FAILED task 和已有 audit version 原样保留。只读检查见 `docs/refactor/optional-audit-failure-inspection.sql`。
- 既有库部署代码前需手工执行 V008；新库的 V007 已直接包含 `model_invocation_log.attempt_count`。
# 统一综合审查补充（2026-07-19）

第六、七阶段统一审查完成：后端 103 项、AI 20 项、评测 6 项、前端 type-check/build 均通过；MySQL/RabbitMQ/MinIO healthy，统一审核队列消费者为 1；真实权限、五类文件上传、旋转 OCR 和已有完整审核结果通过。分类/要素/风险比赛指标仍为 `NOT_EVALUATED`，详见 `docs/verification/unified-comprehensive-review.md`。
