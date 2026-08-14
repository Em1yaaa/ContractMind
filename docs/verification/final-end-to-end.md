# 最终端到端验收

1. 在干净但非生产的数据环境执行初始化；已有环境只执行 V007。
2. 启动 Docker、AI、后端、前端并检查健康状态。
3. 用 USER 上传并审核，用另一 USER 验证不可访问，用 ADMIN 验证可管理任务和条款。
4. 断开 Qwen 或 RabbitMQ一次，验证有限重试、旧结果保留与错误码。
5. 完成五种主合同和三种文件形态的真实演示。
6. 运行三端测试、评测脚本、敏感信息扫描和打包脚本。
7. 对提交包解压复验；不得包含 `.env`、真实合同、Key、构建缓存或旧阶段文档。
# 统一审核重试故障本地复验（2026-07-18）

## 部署前迁移

不要执行 `down -v`。在项目根目录 PowerShell 中先备份数据库，再手工执行：

```powershell
Get-Content .\docker\mysql\migrations\V008__audit_retry_idempotency.sql -Raw |
  docker compose exec -T mysql sh -lc 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" contractmind'
```

V008 只新增 `model_invocation_log.attempt_count`，不删除任务、版本或结果。若该列已存在，不要重复执行 ALTER；先用 `SHOW COLUMNS FROM model_invocation_log LIKE 'attempt_count';` 检查。

## 启动和测试

```powershell
docker compose up -d mysql rabbitmq minio
Set-Location .\ai-service
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# 新开 PowerShell
Set-Location D:\Code\workspace\fwwb_ContractMind\backend
mvn.cmd spring-boot:run
```

自动测试：

```powershell
Set-Location D:\Code\workspace\fwwb_ContractMind\backend
mvn.cmd test
Set-Location ..\ai-service
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider
.\.venv\Scripts\python.exe -m ruff check . --no-cache
```

## 真实故障复验

1. 保留原合同 #4、FAILED task 和旧 audit version，不做 UPDATE/DELETE。
2. 上传或选择测试合同发起一次新的“重新审核”，记录返回 taskId。
3. 临时使 Qwen 上游返回 503，确认状态为 RETRY_WAIT 且 errorCode 为明确的 `LLM_*`，不是 `AUDIT_EXECUTION_FAILED`。
4. 在第 2 次或第 3 次消费前恢复 Qwen，确认最终 SUCCESS。
5. 使用下面 SQL 确认该 task 只有一个 audit version，且 versionNo 在重试前后未变化。
6. 再发起一次新的重新审核：应创建新 task 和更大的 versionNo；如果新审核失败，`GET /api/contracts/4/audit-result` 仍返回之前最新的 SUCCESS 版本。

```sql
SELECT t.id AS task_id, t.status, t.attempt_count, t.error_code,
       v.id AS audit_version_id, v.version_no, v.status AS version_status
FROM contract_audit_task t
LEFT JOIN contract_audit_version v ON v.task_id=t.id
WHERE t.contract_id=4
ORDER BY t.id DESC;

SELECT audit_version_id, COUNT(*) FROM audit_classification_result GROUP BY audit_version_id HAVING COUNT(*)>1;
SELECT audit_version_id, element_code, COUNT(*) FROM contract_element_result GROUP BY audit_version_id,element_code HAVING COUNT(*)>1;
SELECT audit_version_id, COUNT(*) FROM audit_report GROUP BY audit_version_id HAVING COUNT(*)>1;
```

历史故障只读审计脚本：`docs/refactor/optional-audit-failure-inspection.sql`。正常重新审核会创建新 task，不会篡改原失败记录。

## Windows 本机真实验收结果（2026-07-18）

本次在 `D:\Code\workspace\fwwb_ContractMind` 从空 Docker Engine 初始化并完成真实验收。Docker Desktop 的 WSL 数据目录确认位于 `D:\DveSoftWare\DockerData\DockerDesktopWSL`；没有修改 C 盘文件、真实 `.env`、Java 配置或 Maven 配置，Maven 继续使用既有的 `D:\DveSoftWare\Maven\repository`。

- MySQL、RabbitMQ、MinIO 均为 healthy；`contract.audit.queue` 有消费者，retry/dead 队列可用。
- 后端、AI Service、前端健康检查均为 HTTP 200。
- ADMIN 登录、JWT、`/api/auth/me`、ADMIN 200、匿名 401、USER 访问 ADMIN 接口 403 均通过。
- 文本 PDF 上传到 MinIO成功；任务 #4 一次完成 PARSING、CLASSIFYING、EXTRACTING、RISK_AUDIT、GRAPHING、REPORTING，最终为 SUCCESS。
- 任务 #1～#3 的失败记录和版本全部保留；每个 task 恰好对应一个 version，任务 #4 对应 versionNo=4。
- 成功版本包含 286 个段落、1 个分类、6 个要素、5 个条款比对、1 个图谱版本和 1 份报告；图谱接口返回 14 个节点、17 条边。
- 原文件下载、审核结果、HTML 报告、图谱、反馈和 Qwen 连续咨询均通过。
- 旋转图片 OCR 返回 HTTP 200、30 行、762 字，平均置信度 0.9775；未在日志或文档记录识别全文。
- 后端测试：102 tests，0 failure/error；AI Service：19 passed；Ruff：通过；前端 type-check/build：通过（仅有主包超过 500 kB 的性能警告）。

本机运行存在两个需要人工决定的配置差异，本次只使用进程级覆盖，没有写回 `.env`：

1. 后端在 Windows 主机运行时，`RABBITMQ_HOST=rabbitmq` 是 Docker 内部 DNS 名称，应在启动该进程前临时设置 `$env:RABBITMQ_HOST='localhost'`。AI、OCR、MinIO 地址同理使用 localhost。
2. 真实 `.env` 的 `QWEN_TIMEOUT_SECONDS=20` 无法稳定完成图谱请求；本次进程级设为 120 秒后完整审核成功。建议人工确认后再决定是否将真实环境调整为 120。

测试目录中的 `01-contract.docx` 实际文件头是旧版 OLE `.doc`，与 `.docx` 扩展名不匹配，上传接口按设计返回 `FILE_INVALID`；这证明文件签名校验有效，并非 DOCX 解析器故障。
