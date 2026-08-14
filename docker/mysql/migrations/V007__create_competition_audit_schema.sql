USE `contractmind`;

CREATE TABLE IF NOT EXISTS `contract_audit_task` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `document_id` BIGINT UNSIGNED NOT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  `current_stage` VARCHAR(32) NOT NULL DEFAULT 'PENDING',
  `message_id` VARCHAR(64) NOT NULL,
  `attempt_count` INT NOT NULL DEFAULT 0,
  `next_retry_at` DATETIME(3) NULL,
  `heartbeat_at` DATETIME(3) NULL,
  `worker_id` VARCHAR(128) NULL,
  `failure_type` VARCHAR(32) NULL,
  `error_code` VARCHAR(64) NULL,
  `error_message` VARCHAR(1000) NULL,
  `started_at` DATETIME(3) NULL,
  `finished_at` DATETIME(3) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_audit_task_message_id` (`message_id`),
  KEY `idx_audit_task_contract_id` (`contract_id`),
  KEY `idx_audit_task_status_heartbeat` (`status`, `heartbeat_at`),
  KEY `idx_audit_task_status_retry` (`status`, `next_retry_at`),
  CONSTRAINT `fk_audit_task_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_audit_task_document` FOREIGN KEY (`document_id`) REFERENCES `contract_document` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Unified competition audit task history';

CREATE TABLE IF NOT EXISTS `contract_audit_version` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `task_id` BIGINT UNSIGNED NOT NULL,
  `version_no` INT NOT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'BUILDING',
  `model_name` VARCHAR(128) NULL,
  `prompt_version` VARCHAR(64) NULL,
  `completed_at` DATETIME(3) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_audit_version_contract_no` (`contract_id`, `version_no`),
  UNIQUE KEY `uk_audit_version_task` (`task_id`),
  KEY `idx_audit_version_contract_status` (`contract_id`, `status`),
  CONSTRAINT `fk_audit_version_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_audit_version_task` FOREIGN KEY (`task_id`) REFERENCES `contract_audit_task` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Immutable audit result version';

CREATE TABLE IF NOT EXISTS `contract_paragraph` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `audit_version_id` BIGINT UNSIGNED NOT NULL,
  `paragraph_index` INT NOT NULL,
  `page_no` INT NULL,
  `bbox_json` JSON NULL,
  `paragraph_text` TEXT NOT NULL,
  `language_code` VARCHAR(16) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_paragraph_version_index` (`audit_version_id`, `paragraph_index`),
  KEY `idx_paragraph_contract_page` (`contract_id`, `page_no`),
  CONSTRAINT `fk_paragraph_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_paragraph_version` FOREIGN KEY (`audit_version_id`) REFERENCES `contract_audit_version` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Located contract paragraphs';

CREATE TABLE IF NOT EXISTS `model_invocation_log` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `audit_version_id` BIGINT UNSIGNED NULL,
  `request_id` VARCHAR(64) NOT NULL,
  `operation_code` VARCHAR(32) NOT NULL,
  `provider_code` VARCHAR(32) NOT NULL,
  `model_name` VARCHAR(128) NULL,
  `prompt_version` VARCHAR(64) NULL,
  `status` VARCHAR(32) NOT NULL,
  `latency_ms` BIGINT NULL,
  `input_tokens` INT NULL,
  `output_tokens` INT NULL,
  `error_code` VARCHAR(64) NULL,
  `attempt_count` INT NULL COMMENT 'Audit task attempt that made this model call',
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_model_invocation_request` (`request_id`),
  KEY `idx_model_invocation_contract` (`contract_id`, `created_at`),
  CONSTRAINT `fk_model_invocation_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_model_invocation_version` FOREIGN KEY (`audit_version_id`) REFERENCES `contract_audit_version` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Model call metadata without contract text or secrets';

CREATE TABLE IF NOT EXISTS `audit_classification_result` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `audit_version_id` BIGINT UNSIGNED NOT NULL,
  `type_code` VARCHAR(32) NOT NULL,
  `type_name` VARCHAR(64) NOT NULL,
  `confidence` DECIMAL(6,5) NOT NULL,
  `reasoning_summary` VARCHAR(1000) NULL,
  `evidence_json` JSON NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_audit_classification_version` (`audit_version_id`),
  KEY `idx_audit_classification_contract` (`contract_id`),
  CONSTRAINT `fk_audit_classification_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_audit_classification_version` FOREIGN KEY (`audit_version_id`) REFERENCES `contract_audit_version` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Qwen contract classification result';

CREATE TABLE IF NOT EXISTS `contract_element_result` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `audit_version_id` BIGINT UNSIGNED NOT NULL,
  `element_code` VARCHAR(32) NOT NULL,
  `element_name` VARCHAR(64) NOT NULL,
  `element_value` TEXT NULL,
  `normalized_value` VARCHAR(1000) NULL,
  `confidence` DECIMAL(6,5) NOT NULL,
  `evidence_json` JSON NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_element_version_code` (`audit_version_id`, `element_code`),
  KEY `idx_element_contract_code` (`contract_id`, `element_code`),
  CONSTRAINT `fk_element_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_element_version` FOREIGN KEY (`audit_version_id`) REFERENCES `contract_audit_version` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Five required contract elements';

CREATE TABLE IF NOT EXISTS `risk_rule` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `rule_code` VARCHAR(64) NOT NULL,
  `risk_type_code` VARCHAR(64) NOT NULL,
  `risk_name` VARCHAR(128) NOT NULL,
  `default_level` VARCHAR(16) NOT NULL,
  `description` VARCHAR(1000) NOT NULL,
  `enabled` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_risk_rule_code` (`rule_code`),
  KEY `idx_risk_rule_type_enabled` (`risk_type_code`, `enabled`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Auditable risk type catalogue';

CREATE TABLE IF NOT EXISTS `standard_clause_template` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `template_code` VARCHAR(64) NOT NULL,
  `template_name` VARCHAR(128) NOT NULL,
  `contract_type_code` VARCHAR(32) NOT NULL,
  `version_no` INT NOT NULL DEFAULT 1,
  `enabled` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_clause_template_code_version` (`template_code`, `version_no`),
  KEY `idx_clause_template_type_enabled` (`contract_type_code`, `enabled`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Versioned standard clause templates';

CREATE TABLE IF NOT EXISTS `standard_clause` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `template_id` BIGINT UNSIGNED NOT NULL,
  `clause_code` VARCHAR(64) NOT NULL,
  `clause_name` VARCHAR(128) NOT NULL,
  `clause_text` TEXT NOT NULL,
  `keywords_json` JSON NULL,
  `required_clause` TINYINT(1) NOT NULL DEFAULT 0,
  `sort_order` INT NOT NULL DEFAULT 0,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_standard_clause_template_code` (`template_id`, `clause_code`),
  CONSTRAINT `fk_standard_clause_template` FOREIGN KEY (`template_id`) REFERENCES `standard_clause_template` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Queryable MySQL standard clauses';

CREATE TABLE IF NOT EXISTS `contract_risk_result` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `audit_version_id` BIGINT UNSIGNED NOT NULL,
  `risk_type_code` VARCHAR(64) NOT NULL,
  `risk_name` VARCHAR(128) NOT NULL,
  `risk_level` VARCHAR(16) NOT NULL,
  `description` VARCHAR(1000) NOT NULL,
  `suggestion` VARCHAR(2000) NOT NULL,
  `confidence` DECIMAL(6,5) NOT NULL,
  `evidence_json` JSON NULL,
  `source_type` VARCHAR(32) NOT NULL DEFAULT 'QWEN',
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_risk_contract_version` (`contract_id`, `audit_version_id`),
  KEY `idx_risk_type_level` (`risk_type_code`, `risk_level`),
  CONSTRAINT `fk_risk_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_risk_version` FOREIGN KEY (`audit_version_id`) REFERENCES `contract_audit_version` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Located risk results';

CREATE TABLE IF NOT EXISTS `clause_comparison_result` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `audit_version_id` BIGINT UNSIGNED NOT NULL,
  `standard_clause_id` BIGINT UNSIGNED NULL,
  `comparison_status` VARCHAR(32) NOT NULL,
  `contract_paragraph_ids_json` JSON NULL,
  `difference_summary` VARCHAR(2000) NULL,
  `suggestion` VARCHAR(2000) NULL,
  `confidence` DECIMAL(6,5) NOT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_clause_comparison_version` (`audit_version_id`),
  CONSTRAINT `fk_clause_comparison_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_clause_comparison_version` FOREIGN KEY (`audit_version_id`) REFERENCES `contract_audit_version` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_clause_comparison_standard` FOREIGN KEY (`standard_clause_id`) REFERENCES `standard_clause` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Contract and standard clause comparison';

CREATE TABLE IF NOT EXISTS `contract_graph_version` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `audit_version_id` BIGINT UNSIGNED NOT NULL,
  `version_no` INT NOT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_graph_audit_version` (`audit_version_id`),
  KEY `idx_graph_contract_version` (`contract_id`, `version_no`),
  CONSTRAINT `fk_graph_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_graph_audit_version` FOREIGN KEY (`audit_version_id`) REFERENCES `contract_audit_version` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Versioned MySQL contract graph';

CREATE TABLE IF NOT EXISTS `contract_graph_node` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `graph_version_id` BIGINT UNSIGNED NOT NULL,
  `node_key` VARCHAR(128) NOT NULL,
  `node_type` VARCHAR(32) NOT NULL,
  `node_label` VARCHAR(255) NOT NULL,
  `normalized_value` VARCHAR(1000) NULL,
  `properties_json` JSON NULL,
  `paragraph_id` BIGINT UNSIGNED NULL,
  `page_number` INT NULL,
  `start_offset` INT NULL,
  `end_offset` INT NULL,
  `bounding_box` JSON NULL,
  `confidence` DECIMAL(6,5) NOT NULL DEFAULT 0,
  `model_name` VARCHAR(128) NULL,
  `prompt_version` VARCHAR(64) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_graph_node_key` (`graph_version_id`, `node_key`),
  KEY `idx_graph_node_type` (`graph_version_id`, `node_type`),
  CONSTRAINT `fk_graph_node_version` FOREIGN KEY (`graph_version_id`) REFERENCES `contract_graph_version` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Contract graph nodes';

CREATE TABLE IF NOT EXISTS `contract_graph_edge` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `graph_version_id` BIGINT UNSIGNED NOT NULL,
  `source_node_id` BIGINT UNSIGNED NOT NULL,
  `target_node_id` BIGINT UNSIGNED NOT NULL,
  `edge_type` VARCHAR(32) NOT NULL,
  `edge_label` VARCHAR(128) NULL,
  `properties_json` JSON NULL,
  `reason` VARCHAR(1000) NULL,
  `paragraph_id` BIGINT UNSIGNED NULL,
  `confidence` DECIMAL(6,5) NOT NULL DEFAULT 0,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_graph_edge_version_type` (`graph_version_id`, `edge_type`),
  CONSTRAINT `fk_graph_edge_version` FOREIGN KEY (`graph_version_id`) REFERENCES `contract_graph_version` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_graph_edge_source` FOREIGN KEY (`source_node_id`) REFERENCES `contract_graph_node` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_graph_edge_target` FOREIGN KEY (`target_node_id`) REFERENCES `contract_graph_node` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Contract graph edges';

CREATE TABLE IF NOT EXISTS `contract_cross_clause_risk` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `audit_version_id` BIGINT UNSIGNED NOT NULL,
  `rule_code` VARCHAR(64) NOT NULL,
  `risk_level` VARCHAR(16) NOT NULL,
  `description` VARCHAR(1000) NOT NULL,
  `suggestion` VARCHAR(2000) NOT NULL,
  `evidence_json` JSON NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_cross_risk_version` (`audit_version_id`),
  CONSTRAINT `fk_cross_risk_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_cross_risk_version` FOREIGN KEY (`audit_version_id`) REFERENCES `contract_audit_version` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Rules over graph and clauses';

CREATE TABLE IF NOT EXISTS `audit_report` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `audit_version_id` BIGINT UNSIGNED NOT NULL,
  `summary` TEXT NOT NULL,
  `overall_risk_level` VARCHAR(16) NOT NULL,
  `statistics_json` JSON NOT NULL,
  `report_html` LONGTEXT NOT NULL,
  `pdf_object_key` VARCHAR(512) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_report_audit_version` (`audit_version_id`),
  KEY `idx_report_contract_created` (`contract_id`, `created_at`),
  CONSTRAINT `fk_report_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_report_version` FOREIGN KEY (`audit_version_id`) REFERENCES `contract_audit_version` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Structured auditable report';

CREATE TABLE IF NOT EXISTS `audit_feedback` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `audit_version_id` BIGINT UNSIGNED NOT NULL,
  `target_type` VARCHAR(32) NOT NULL,
  `target_id` BIGINT UNSIGNED NULL,
  `feedback_type` VARCHAR(32) NOT NULL,
  `original_value_json` JSON NULL,
  `corrected_value_json` JSON NULL,
  `comment_text` VARCHAR(2000) NULL,
  `created_by` BIGINT UNSIGNED NOT NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_feedback_contract_version` (`contract_id`, `audit_version_id`),
  KEY `idx_feedback_creator` (`created_by`),
  CONSTRAINT `fk_feedback_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_feedback_version` FOREIGN KEY (`audit_version_id`) REFERENCES `contract_audit_version` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_feedback_creator` FOREIGN KEY (`created_by`) REFERENCES `sys_user` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Traceable user corrections';

CREATE TABLE IF NOT EXISTS `audit_chat_session` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `contract_id` BIGINT UNSIGNED NOT NULL,
  `audit_version_id` BIGINT UNSIGNED NOT NULL,
  `owner_user_id` BIGINT UNSIGNED NOT NULL,
  `title` VARCHAR(255) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  `updated_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_chat_session_owner_contract` (`owner_user_id`, `contract_id`),
  CONSTRAINT `fk_chat_session_contract` FOREIGN KEY (`contract_id`) REFERENCES `contract` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_chat_session_version` FOREIGN KEY (`audit_version_id`) REFERENCES `contract_audit_version` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_chat_session_owner` FOREIGN KEY (`owner_user_id`) REFERENCES `sys_user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Contract-scoped advice session';

CREATE TABLE IF NOT EXISTS `audit_chat_message` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `session_id` BIGINT UNSIGNED NOT NULL,
  `role_code` VARCHAR(16) NOT NULL,
  `message_text` TEXT NOT NULL,
  `evidence_json` JSON NULL,
  `request_id` VARCHAR(64) NULL,
  `created_at` DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (`id`),
  KEY `idx_chat_message_session_created` (`session_id`, `created_at`),
  CONSTRAINT `fk_chat_message_session` FOREIGN KEY (`session_id`) REFERENCES `audit_chat_session` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Advice conversation messages';

INSERT INTO `risk_rule` (`rule_code`,`risk_type_code`,`risk_name`,`default_level`,`description`) VALUES
('RISK_UNLIMITED_LIABILITY','UNLIMITED_LIABILITY','无限责任风险','HIGH','责任范围或责任上限缺失'),
('RISK_EXCESSIVE_DAMAGES','EXCESSIVE_LIQUIDATED_DAMAGES','违约金过高风险','HIGH','违约金比例或累计责任可能明显过高'),
('RISK_UNILATERAL_TERMINATION','UNILATERAL_TERMINATION','单方解除风险','HIGH','解除权配置明显不对等'),
('RISK_JURISDICTION','UNFAVORABLE_JURISDICTION','不利管辖风险','HIGH','管辖或仲裁地点对一方明显不利'),
('RISK_PAYMENT','UNREASONABLE_PAYMENT_TERMS','不合理付款风险','HIGH','付款节点、比例、账户或前置条件不合理'),
('RISK_AUTO_RENEWAL','AUTOMATIC_RENEWAL','自动续期风险','MEDIUM','自动续期和退出窗口不清晰'),
('RISK_IP','UNFAVORABLE_IP_OWNERSHIP','知识产权归属风险','HIGH','成果归属或许可范围明显不利'),
('RISK_CONFIDENTIALITY','OVERBROAD_CONFIDENTIALITY','保密义务过宽风险','MEDIUM','保密范围、期限或例外设置过宽'),
('RISK_DATA','DATA_SECURITY_MISSING','数据安全条款缺失','HIGH','个人信息、数据安全或事件响应义务缺失'),
('RISK_ACCEPTANCE','ACCEPTANCE_CRITERIA_UNCLEAR','验收标准不清风险','MEDIUM','交付物或验收标准不明确'),
('RISK_FORCE_MAJEURE','FORCE_MAJEURE_MISSING','不可抗力条款缺失','MEDIUM','不可抗力通知、证明或后果不明确'),
('RISK_DISPUTE','DISPUTE_RESOLUTION_MISSING','争议解决条款缺失','HIGH','管辖、仲裁机构或适用法律不明确')
ON DUPLICATE KEY UPDATE `risk_name`=VALUES(`risk_name`), `default_level`=VALUES(`default_level`), `description`=VALUES(`description`);

INSERT INTO `standard_clause_template` (`template_code`,`template_name`,`contract_type_code`,`version_no`) VALUES
('PURCHASE_BASE','采购合同标准条款','PURCHASE',1),('SALES_BASE','销售合同标准条款','SALES',1),
('NDA_BASE','保密协议标准条款','NDA',1),('OUTSOURCING_BASE','外包合同标准条款','OUTSOURCING',1),
('EMPLOYMENT_BASE','劳动合同标准条款','EMPLOYMENT',1),('OTHER_BASE','通用合同标准条款','OTHER',1)
ON DUPLICATE KEY UPDATE `template_name`=VALUES(`template_name`),`enabled`=1;

INSERT INTO `standard_clause` (`template_id`,`clause_code`,`clause_name`,`clause_text`,`required_clause`,`sort_order`)
SELECT t.id,'PAYMENT','付款与发票','合同应明确付款金额、付款节点、收款账户、发票类型及逾期付款责任。',1,10 FROM standard_clause_template t
WHERE t.template_code IN ('PURCHASE_BASE','SALES_BASE','OUTSOURCING_BASE','OTHER_BASE') AND t.version_no=1
ON DUPLICATE KEY UPDATE `clause_text`=VALUES(`clause_text`);
INSERT INTO `standard_clause` (`template_id`,`clause_code`,`clause_name`,`clause_text`,`required_clause`,`sort_order`)
SELECT t.id,'ACCEPTANCE','交付与验收','合同应明确交付物、交付时间、验收标准、验收期限及不合格处理方式。',1,20 FROM standard_clause_template t
WHERE t.template_code IN ('PURCHASE_BASE','SALES_BASE','OUTSOURCING_BASE','OTHER_BASE') AND t.version_no=1
ON DUPLICATE KEY UPDATE `clause_text`=VALUES(`clause_text`);
INSERT INTO `standard_clause` (`template_id`,`clause_code`,`clause_name`,`clause_text`,`required_clause`,`sort_order`)
SELECT t.id,'LIABILITY','违约责任','违约责任应与损失和过错相适应，并明确责任上限及除外情形。',1,30 FROM standard_clause_template t
WHERE t.template_code IN ('PURCHASE_BASE','SALES_BASE','NDA_BASE','OUTSOURCING_BASE','EMPLOYMENT_BASE','OTHER_BASE') AND t.version_no=1
ON DUPLICATE KEY UPDATE `clause_text`=VALUES(`clause_text`);
INSERT INTO `standard_clause` (`template_id`,`clause_code`,`clause_name`,`clause_text`,`required_clause`,`sort_order`)
SELECT t.id,'CONFIDENTIALITY','保密义务','应明确保密信息范围、使用目的、例外、保护期限、返还销毁和违约责任。',1,10 FROM standard_clause_template t
WHERE t.template_code IN ('NDA_BASE','OUTSOURCING_BASE','EMPLOYMENT_BASE','OTHER_BASE') AND t.version_no=1
ON DUPLICATE KEY UPDATE `clause_text`=VALUES(`clause_text`);
INSERT INTO `standard_clause` (`template_id`,`clause_code`,`clause_name`,`clause_text`,`required_clause`,`sort_order`)
SELECT t.id,'DISPUTE','争议解决','应明确适用法律以及有确定名称和地点的法院或仲裁机构。',1,90 FROM standard_clause_template t
WHERE t.version_no=1
ON DUPLICATE KEY UPDATE `clause_text`=VALUES(`clause_text`);
