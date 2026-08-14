USE `contractmind`;

-- Add-only migration. It does not delete tasks, versions, results, or user data.
-- V007 already contains this column for brand-new databases.
ALTER TABLE `model_invocation_log`
  ADD COLUMN `attempt_count` INT NULL
  COMMENT 'Audit task attempt that made this model call'
  AFTER `error_code`;

-- The invariant remains strict. Do not remove or weaken this index.
-- Existing installations can verify it with:
-- SHOW INDEX FROM contract_audit_version WHERE Key_name='uk_audit_version_task';
