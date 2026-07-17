USE `contractmind`;

ALTER TABLE `contract_parse_task`
  ADD COLUMN `message_id` VARCHAR(64) NULL AFTER `parser_type`,
  ADD COLUMN `attempt_count` INT NOT NULL DEFAULT 0 AFTER `retry_count`,
  ADD COLUMN `next_retry_at` DATETIME(3) NULL AFTER `attempt_count`,
  ADD COLUMN `heartbeat_at` DATETIME(3) NULL AFTER `next_retry_at`,
  ADD COLUMN `worker_id` VARCHAR(128) NULL AFTER `heartbeat_at`,
  ADD COLUMN `failure_type` VARCHAR(32) NULL AFTER `worker_id`,
  ADD UNIQUE KEY `uk_parse_task_message_id` (`message_id`),
  ADD KEY `idx_parse_task_status_heartbeat` (`status`, `heartbeat_at`),
  ADD KEY `idx_parse_task_status_next_retry` (`status`, `next_retry_at`);

-- This migration is intentionally one-time. Do not run it again after success.
