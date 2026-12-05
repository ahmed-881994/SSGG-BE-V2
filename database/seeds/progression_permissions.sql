-- Progression permissions, route patterns, and role bindings
-- Run after base seeds. Permission IDs 39-41, route_pattern_ids 46-54.

INSERT INTO SSGG.permissions (permission_id, name, display_name, description, category, is_active, created_at, updated_at) VALUES
	 (39, 'read_progression', 'Read Progression', 'View progression templates and member cards', 'Progression', 1, NOW(), NULL),
	 (40, 'update_progression', 'Update Progression', 'Mark progression requirements as Done', 'Progression', 1, NOW(), NULL),
	 (41, 'manage_progression_template', 'Manage Progression Template', 'Create and edit Stage progression requirements', 'Progression', 1, NOW(), NULL);

INSERT INTO SSGG.route_patterns (`method`, path_pattern, name, description, is_active, created_at, updated_at, route_pattern_id) VALUES
	 ('GET', '/progression/stages/{stage_entity_id}/template', 'get_progression_template', 'Get Stage progression template', 1, NULL, NULL, 46),
	 ('PUT', '/progression/stages/{stage_entity_id}/template', 'put_progression_template', 'Replace Stage progression template', 1, NULL, NULL, 47),
	 ('POST', '/progression/stages/{stage_entity_id}/requirements', 'create_progression_requirement', 'Add requirement to Stage template', 1, NULL, NULL, 48),
	 ('PATCH', '/progression/requirements/{requirement_id}', 'patch_progression_requirement', 'Update progression requirement', 1, NULL, NULL, 49),
	 ('DELETE', '/progression/requirements/{requirement_id}', 'delete_progression_requirement', 'Soft-delete progression requirement', 1, NULL, NULL, 50),
	 ('GET', '/progression/cards/{card_id}', 'get_progression_card', 'Get progression card detail', 1, NULL, NULL, 51),
	 ('POST', '/progression/cards/{card_id}/requirements/{snapshot_requirement_id}/complete', 'complete_progression_requirement', 'Mark requirement Done', 1, NULL, NULL, 52),
	 ('GET', '/entities/{entity_id}/progression', 'get_entity_progression', 'Get team progression summaries', 1, NULL, NULL, 53),
	 ('GET', '/members/{member_id}/progression', 'get_member_progression', 'Get member progression history', 1, NULL, NULL, 54);

INSERT INTO SSGG.route_permissions (route_pattern_id, permission_id, is_required, created_at) VALUES
	 (46, 39, 1, NULL),
	 (47, 41, 1, NULL),
	 (48, 41, 1, NULL),
	 (49, 41, 1, NULL),
	 (50, 41, 1, NULL),
	 (51, 7, 1, NULL),
	 (52, 40, 1, NULL),
	 (53, 39, 1, NULL),
	 (54, 7, 1, NULL);
-- 7 = read_member, so anyone who can open a profile can view the card.
-- 40 = update_progression, the permission required to sign a requirement.

INSERT INTO SSGG.role_permissions (role_id, permission_id, created_at, created_by) VALUES
	 (1, 39, NOW(), 1),
	 (1, 40, NOW(), 1),
	 (1, 41, NOW(), 1);
