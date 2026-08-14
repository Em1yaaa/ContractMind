# 验收 2：文档解析

分别上传 DOCX、文本 PDF、中文 JPG、旋转 90 度 JPG 和扫描 PDF。记录段落数、页码、boundingBox 和 OCR 可读性。确认日志不含全文。扫描 PDF 必须逐页调用 OCR，而不是返回“需要 OCR”。
# 本阶段补充：OCR 后统一审核重试验收

本次故障不是 OCR 本身：合同 #4 的 `/ocr` 已返回 200。故障链是 `/ai/classify` 返回 503 后，同一 RabbitMQ task 重试时重复创建 audit version。修复后 OCR/解析可以重复执行，但任务始终复用同一个 auditVersionId；每次重试会原子替换该版本的段落和后续阶段结果。

验收时记录以下值：

1. 首次失败后的 `taskId`、`auditVersionId`、`versionNo` 和 `attemptCount`。
2. 恢复 AI Service 后等待重试成功，再确认前三项不变，attemptCount 增加，最终状态为 SUCCESS。
3. 连续重复投递同一消息时，任务成功后 consumer 只 ACK，不再次执行 OCR 或写结果。
4. 日志只允许记录合同 ID、任务 ID、阶段、attempt 和错误码，不检查或打印 OCR 全文、合同全文或 Qwen Key。

确认一个 task 只有一个 version：

```sql
SELECT t.id AS task_id, COUNT(v.id) AS version_count,
       MIN(v.id) AS audit_version_id, MIN(v.version_no) AS version_no
FROM contract_audit_task t
LEFT JOIN contract_audit_version v ON v.task_id=t.id
GROUP BY t.id
HAVING COUNT(v.id) <> 1;
```

当所有已开始执行的任务均符合约束时，该查询应返回空结果。尚未被 consumer 领取的 PENDING task 可以暂时没有 version。
