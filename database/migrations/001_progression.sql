-- Progression feature tables
-- Age group = Stage entity (entity_type_id = 2)

CREATE TABLE IF NOT EXISTS `progression_levels` (
  `id` int NOT NULL AUTO_INCREMENT,
  `stage_entity_id` int NOT NULL,
  `name_en` varchar(100) NOT NULL,
  `name_ar` varchar(100) DEFAULT NULL,
  `sort_order` int NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_progression_levels_stage` (`stage_entity_id`),
  CONSTRAINT `fk_progression_levels_stage`
    FOREIGN KEY (`stage_entity_id`) REFERENCES `entities` (`entity_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `progression_requirements` (
  `id` int NOT NULL AUTO_INCREMENT,
  `level_id` int NOT NULL,
  `name_en` varchar(255) NOT NULL,
  `name_ar` varchar(255) DEFAULT NULL,
  `sort_order` int NOT NULL DEFAULT 0,
  `is_active` tinyint(1) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  KEY `idx_progression_requirements_level` (`level_id`),
  CONSTRAINT `fk_progression_requirements_level`
    FOREIGN KEY (`level_id`) REFERENCES `progression_levels` (`id`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `member_progression_cards` (
  `id` int NOT NULL AUTO_INCREMENT,
  `member_id` varchar(255) CHARACTER SET utf8mb3 COLLATE utf8mb3_general_ci NOT NULL,
  `team_entity_id` int NOT NULL,
  `stage_entity_id` int NOT NULL,
  `status` varchar(20) NOT NULL DEFAULT 'Active',
  `started_at` datetime NOT NULL,
  `locked_at` datetime DEFAULT NULL,
  `locked_reason` varchar(50) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_mpc_member` (`member_id`),
  KEY `idx_mpc_team` (`team_entity_id`),
  KEY `idx_mpc_stage` (`stage_entity_id`),
  KEY `idx_mpc_member_status` (`member_id`, `status`),
  CONSTRAINT `fk_mpc_member`
    FOREIGN KEY (`member_id`) REFERENCES `members` (`member_id`),
  CONSTRAINT `fk_mpc_team`
    FOREIGN KEY (`team_entity_id`) REFERENCES `entities` (`entity_id`),
  CONSTRAINT `fk_mpc_stage`
    FOREIGN KEY (`stage_entity_id`) REFERENCES `entities` (`entity_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `member_progression_requirements` (
  `id` int NOT NULL AUTO_INCREMENT,
  `card_id` int NOT NULL,
  `source_requirement_id` int DEFAULT NULL,
  `level_name_en` varchar(100) NOT NULL,
  `level_name_ar` varchar(100) DEFAULT NULL,
  `level_sort_order` int NOT NULL DEFAULT 0,
  `name_en` varchar(255) NOT NULL,
  `name_ar` varchar(255) DEFAULT NULL,
  `sort_order` int NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_mpr_card` (`card_id`),
  KEY `idx_mpr_source` (`source_requirement_id`),
  CONSTRAINT `fk_mpr_card`
    FOREIGN KEY (`card_id`) REFERENCES `member_progression_cards` (`id`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `member_progression_completions` (
  `id` int NOT NULL AUTO_INCREMENT,
  `card_id` int NOT NULL,
  `snapshot_requirement_id` int NOT NULL,
  `marked_by_member_id` varchar(100) NOT NULL,
  `marked_at` datetime NOT NULL,
  `leader_name_en` varchar(255) DEFAULT NULL,
  `leader_name_ar` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_completion_snapshot` (`snapshot_requirement_id`),
  KEY `idx_mpc_comp_card` (`card_id`),
  CONSTRAINT `fk_mpc_comp_card`
    FOREIGN KEY (`card_id`) REFERENCES `member_progression_cards` (`id`)
    ON DELETE CASCADE,
  CONSTRAINT `fk_mpc_comp_snapshot`
    FOREIGN KEY (`snapshot_requirement_id`) REFERENCES `member_progression_requirements` (`id`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
