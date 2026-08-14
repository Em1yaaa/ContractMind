USE `contractmind`;

-- Read-only diagnostics for the historical failed task. This file intentionally
-- performs no UPDATE or DELETE; the failed task and its version remain evidence.
SELECT t.id AS task_id, t.contract_id, t.status, t.current_stage,
       t.attempt_count, t.error_code, t.error_message,
       v.id AS audit_version_id, v.version_no, v.status AS version_status
FROM contract_audit_task t
LEFT JOIN contract_audit_version v ON v.task_id = t.id
WHERE t.contract_id = 4
ORDER BY t.id DESC;

SELECT task_id, COUNT(*) AS version_count,
       MIN(id) AS audit_version_id, MIN(version_no) AS version_no
FROM contract_audit_version
GROUP BY task_id
HAVING COUNT(*) <> 1;

-- After deploying the fix, use the normal UI/API "重新审核" action. That creates
-- a new task and version; do not mutate the historical FAILED task into a new run.
