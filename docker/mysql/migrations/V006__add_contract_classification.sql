USE `contractmind`;

CREATE TABLE `contract_classification_task` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, `contract_id` BIGINT UNSIGNED NOT NULL, `parsed_content_id` BIGINT UNSIGNED NOT NULL,
  `status` VARCHAR(32) NOT NULL, `message_id` VARCHAR(64) NOT NULL, `attempt_count` INT NOT NULL DEFAULT 0,
  `next_retry_at` DATETIME(3) NULL, `heartbeat_at` DATETIME(3) NULL, `worker_id` VARCHAR(128) NULL,
  `failure_type` VARCHAR(32) NULL, `error_code` VARCHAR(64) NULL, `error_message` VARCHAR(1000) NULL,
  `started_at` DATETIME(3) NULL, `finished_at` DATETIME(3) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3), `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`), UNIQUE KEY `uk_classification_task_message_id` (`message_id`), KEY `idx_classification_task_contract_id` (`contract_id`),
  KEY `idx_classification_task_status_heartbeat` (`status`,`heartbeat_at`), KEY `idx_classification_task_status_retry` (`status`,`next_retry_at`),
  CONSTRAINT `fk_classification_task_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_classification_task_content` FOREIGN KEY (`parsed_content_id`) REFERENCES `contract_parsed_content` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Contract classification task history';

CREATE TABLE `contract_classification_result` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, `contract_id` BIGINT UNSIGNED NOT NULL, `task_id` BIGINT UNSIGNED NULL,
  `type_code` VARCHAR(32) NOT NULL, `type_name` VARCHAR(64) NOT NULL, `confidence` DECIMAL(6,5) NOT NULL,
  `classifier_type` VARCHAR(32) NOT NULL, `classifier_version` VARCHAR(64) NOT NULL, `reasoning_summary` VARCHAR(1000) NULL,
  `evidence_json` JSON NULL, `manually_corrected` TINYINT(1) NOT NULL DEFAULT 0, `corrected_by` BIGINT UNSIGNED NULL,
  `corrected_at` DATETIME(3) NULL, `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3), PRIMARY KEY (`id`),
  UNIQUE KEY `uk_classification_result_contract_id` (`contract_id`), KEY `idx_classification_result_task_id` (`task_id`),
  KEY `idx_classification_result_type_code` (`type_code`),
  CONSTRAINT `fk_classification_result_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_classification_result_task` FOREIGN KEY (`task_id`) REFERENCES `contract_classification_task` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_classification_result_corrector` FOREIGN KEY (`corrected_by`) REFERENCES `sys_user` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Latest contract classification result';
