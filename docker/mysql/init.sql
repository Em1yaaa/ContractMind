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
