CREATE DATABASE IF NOT EXISTS `contractmind`
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

USE `contractmind`;

CREATE TABLE IF NOT EXISTS `sys_user` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT 'Primary key',
  `username` VARCHAR(64) NOT NULL COMMENT 'Login name',
  `password_hash` VARCHAR(255) NOT NULL COMMENT 'Encoded password',
  `display_name` VARCHAR(100) DEFAULT NULL COMMENT 'Display name',
  `email` VARCHAR(255) DEFAULT NULL COMMENT 'Email address',
  `role_code` VARCHAR(32) NOT NULL DEFAULT 'USER' COMMENT '角色编码：ADMIN、LAW_USER、USER',
  `status` TINYINT NOT NULL DEFAULT 1 COMMENT '1 enabled, 0 disabled',
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_sys_user_username` (`username`),
  UNIQUE KEY `uk_sys_user_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='System user';

CREATE TABLE IF NOT EXISTS `contract` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `owner_user_id` BIGINT UNSIGNED NOT NULL,
  `contract_name` VARCHAR(255) NOT NULL,
  `contract_type` VARCHAR(64) DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'UPLOADED',
  `risk_level` VARCHAR(32) DEFAULT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_contract_owner_user_id` (`owner_user_id`),
  KEY `idx_contract_status` (`status`),
  KEY `idx_contract_created_at` (`created_at`),
  CONSTRAINT `fk_contract_owner_user`
    FOREIGN KEY (`owner_user_id`) REFERENCES `sys_user` (`id`)
    ON UPDATE RESTRICT ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='合同元数据';

CREATE TABLE IF NOT EXISTS `contract_document` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `original_filename` VARCHAR(255) NOT NULL,
  `object_key` VARCHAR(512) NOT NULL,
  `bucket_name` VARCHAR(128) NOT NULL,
  `file_extension` VARCHAR(16) NOT NULL,
  `content_type` VARCHAR(128) NOT NULL,
  `file_size` BIGINT NOT NULL,
  `sha256` VARCHAR(64) NOT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_contract_document_contract_id` (`contract_id`),
  UNIQUE KEY `uk_contract_document_object_key` (`object_key`),
  KEY `idx_contract_document_sha256` (`sha256`),
  CONSTRAINT `fk_contract_document_contract`
    FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`)
    ON UPDATE RESTRICT ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='合同文件元数据';

CREATE TABLE IF NOT EXISTS `contract_parse_task` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, `contract_id` BIGINT UNSIGNED NOT NULL, `document_id` BIGINT UNSIGNED NOT NULL,
  `status` VARCHAR(32) NOT NULL, `parser_type` VARCHAR(32) NOT NULL, `message_id` VARCHAR(64) DEFAULT NULL, `error_code` VARCHAR(64) DEFAULT NULL,
  `error_message` VARCHAR(1000) DEFAULT NULL, `started_at` DATETIME(3) DEFAULT NULL, `finished_at` DATETIME(3) DEFAULT NULL,
  `retry_count` INT NOT NULL DEFAULT 0, `attempt_count` INT NOT NULL DEFAULT 0, `next_retry_at` DATETIME(3) DEFAULT NULL,
  `heartbeat_at` DATETIME(3) DEFAULT NULL, `worker_id` VARCHAR(128) DEFAULT NULL, `failure_type` VARCHAR(32) DEFAULT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3), PRIMARY KEY (`id`),
  KEY `idx_parse_task_contract_id` (`contract_id`), KEY `idx_parse_task_status` (`status`), KEY `idx_parse_task_document_id` (`document_id`),
  UNIQUE KEY `uk_parse_task_message_id` (`message_id`), KEY `idx_parse_task_status_heartbeat` (`status`,`heartbeat_at`), KEY `idx_parse_task_status_next_retry` (`status`,`next_retry_at`),
  CONSTRAINT `fk_parse_task_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_parse_task_document` FOREIGN KEY (`document_id`) REFERENCES `contract_document` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='合同解析任务';

CREATE TABLE IF NOT EXISTS `contract_parsed_content` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, `contract_id` BIGINT UNSIGNED NOT NULL, `document_id` BIGINT UNSIGNED NOT NULL,
  `parse_task_id` BIGINT UNSIGNED NOT NULL, `raw_text` LONGTEXT NOT NULL, `clean_text` LONGTEXT NOT NULL,
  `character_count` INT NOT NULL, `paragraph_count` INT NOT NULL, `language_code` VARCHAR(16) DEFAULT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3), `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`), UNIQUE KEY `uk_parsed_content_contract_id` (`contract_id`), KEY `idx_parsed_content_document_id` (`document_id`),
  KEY `idx_parsed_content_task_id` (`parse_task_id`), CONSTRAINT `fk_parsed_content_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_parsed_content_document` FOREIGN KEY (`document_id`) REFERENCES `contract_document` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_parsed_content_task` FOREIGN KEY (`parse_task_id`) REFERENCES `contract_parse_task` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='最新成功解析内容';

CREATE TABLE IF NOT EXISTS `contract_text_chunk` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, `contract_id` BIGINT UNSIGNED NOT NULL, `parsed_content_id` BIGINT UNSIGNED NOT NULL,
  `chunk_index` INT NOT NULL, `chunk_text` TEXT NOT NULL, `character_count` INT NOT NULL, `start_offset` INT DEFAULT NULL,
  `end_offset` INT DEFAULT NULL, `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3), PRIMARY KEY (`id`),
  UNIQUE KEY `uk_text_chunk_content_index` (`parsed_content_id`, `chunk_index`), KEY `idx_text_chunk_contract_id` (`contract_id`),
  CONSTRAINT `fk_text_chunk_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_text_chunk_content` FOREIGN KEY (`parsed_content_id`) REFERENCES `contract_parsed_content` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='合同文本分段';

CREATE TABLE IF NOT EXISTS `contract_classification_task` (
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

CREATE TABLE IF NOT EXISTS `contract_classification_result` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, `contract_id` BIGINT UNSIGNED NOT NULL, `task_id` BIGINT UNSIGNED NULL,
  `type_code` VARCHAR(32) NOT NULL, `type_name` VARCHAR(64) NOT NULL, `confidence` DECIMAL(6,5) NOT NULL,
  `classifier_type` VARCHAR(32) NOT NULL, `classifier_version` VARCHAR(64) NOT NULL, `reasoning_summary` VARCHAR(1000) NULL,
  `evidence_json` JSON NULL, `manually_corrected` TINYINT(1) NOT NULL DEFAULT 0, `corrected_by` BIGINT UNSIGNED NULL,
  `corrected_at` DATETIME(3) NULL, `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3), PRIMARY KEY (`id`),
  UNIQUE KEY `uk_classification_result_contract_id` (`contract_id`), KEY `idx_classification_result_task_id` (`task_id`), KEY `idx_classification_result_type_code` (`type_code`),
  CONSTRAINT `fk_classification_result_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_classification_result_task` FOREIGN KEY (`task_id`) REFERENCES `contract_classification_task` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_classification_result_corrector` FOREIGN KEY (`corrected_by`) REFERENCES `sys_user` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Latest contract classification result';

-- The competition audit schema is maintained in V007 and mounted as the next
-- Docker initialization script. Existing databases must apply V007 manually;
-- never recreate a volume to obtain schema changes.
