USE `contractmind`;

CREATE TABLE IF NOT EXISTS `contract_parse_task` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `document_id` BIGINT UNSIGNED NOT NULL,
  `status` VARCHAR(32) NOT NULL,
  `parser_type` VARCHAR(32) NOT NULL,
  `error_code` VARCHAR(64) DEFAULT NULL,
  `error_message` VARCHAR(1000) DEFAULT NULL,
  `started_at` DATETIME(3) DEFAULT NULL,
  `finished_at` DATETIME(3) DEFAULT NULL,
  `retry_count` INT NOT NULL DEFAULT 0,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_parse_task_contract_id` (`contract_id`),
  KEY `idx_parse_task_status` (`status`),
  KEY `idx_parse_task_document_id` (`document_id`),
  CONSTRAINT `fk_parse_task_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_parse_task_document` FOREIGN KEY (`document_id`) REFERENCES `contract_document` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='合同解析任务';

CREATE TABLE IF NOT EXISTS `contract_parsed_content` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `document_id` BIGINT UNSIGNED NOT NULL,
  `parse_task_id` BIGINT UNSIGNED NOT NULL,
  `raw_text` LONGTEXT NOT NULL,
  `clean_text` LONGTEXT NOT NULL,
  `character_count` INT NOT NULL,
  `paragraph_count` INT NOT NULL,
  `language_code` VARCHAR(16) DEFAULT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_parsed_content_contract_id` (`contract_id`),
  KEY `idx_parsed_content_document_id` (`document_id`),
  KEY `idx_parsed_content_task_id` (`parse_task_id`),
  CONSTRAINT `fk_parsed_content_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_parsed_content_document` FOREIGN KEY (`document_id`) REFERENCES `contract_document` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_parsed_content_task` FOREIGN KEY (`parse_task_id`) REFERENCES `contract_parse_task` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='最新成功解析内容';

CREATE TABLE IF NOT EXISTS `contract_text_chunk` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `parsed_content_id` BIGINT UNSIGNED NOT NULL,
  `chunk_index` INT NOT NULL,
  `chunk_text` TEXT NOT NULL,
  `character_count` INT NOT NULL,
  `start_offset` INT DEFAULT NULL,
  `end_offset` INT DEFAULT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_text_chunk_content_index` (`parsed_content_id`, `chunk_index`),
  KEY `idx_text_chunk_contract_id` (`contract_id`),
  CONSTRAINT `fk_text_chunk_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_text_chunk_content` FOREIGN KEY (`parsed_content_id`) REFERENCES `contract_parsed_content` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='合同文本分段';
