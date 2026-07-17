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
