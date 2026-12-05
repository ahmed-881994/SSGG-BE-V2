-- The checked-in users dump predates the email column the API model requires.
ALTER TABLE users ADD COLUMN email varchar(100) NULL;
UPDATE users SET email = 'su@localhost' WHERE user_name = 'su' AND (email IS NULL OR email = '');

-- Local demo data for the progression feature.
-- Stage entity type is 2. Team 22 sits under the Cubs stage.

INSERT INTO entity_types (entity_type_id, entity_type_name_en, entity_type_name_ar) VALUES
  (1, 'Group', 'مجموعة'),
  (2, 'Stage', 'مرحلة'),
  (3, 'Team', 'فريق');

INSERT INTO entity_roles (entity_role_id, entity_role_name_en, entity_role_name_ar) VALUES
  (1, 'Leader', 'قائد'),
  (5, 'Member', 'عضو');

INSERT INTO attendance_states (attendance_state_id, attendance_state_name_en, attendance_state_name_ar) VALUES
  (1, 'Present', 'حاضر'),
  (2, 'Absent', 'غائب'),
  (3, 'Excused', 'بعذر'),
  (5, 'Not Specified', 'غير محدد');

INSERT INTO event_types (event_type_id, event_type_name_en, event_type_name_ar) VALUES
  (1, 'Meeting', 'اجتماع');

INSERT INTO entities (entity_id, entity_name_en, entity_name_ar, entity_parent_id, entity_type_id) VALUES
  (1, 'Sporting Scouts', 'الكشافة الرياضية', NULL, 1),
  (2, 'Cubs', 'الأشبال', 1, 2),
  (22, 'Pack 22', 'فرقة 22', 2, 3);

INSERT INTO members (member_id, name_en, name_ar, email) VALUES
  ('S00300001', 'Super User', 'المشرف', 'su@localhost'),
  ('M00000001', 'Scout One', 'كشاف واحد', 'scout1@localhost');

INSERT INTO entity_members (entity_id, member_id, member_entity_role_id, date_from) VALUES
  (22, 'S00300001', 1, '2024-01-01'),
  (22, 'M00000001', 5, '2024-01-01');

INSERT INTO events (event_id, event_type_id, event_name_en, event_name_ar, event_start_date, organizing_entity_id, created_at) VALUES
  (1, 1, 'Pack meeting', 'اجتماع الفرقة', '2026-11-15', 22, NOW());

INSERT INTO attendance (member_id, event_id, attendance_state_id, created_at) VALUES
  ('S00300001', 1, 1, NOW()),
  ('M00000001', 1, 1, NOW());

INSERT INTO progression_levels (stage_entity_id, name_en, name_ar, sort_order) VALUES
  (2, 'Tenderpad', 'الوسادة', 1),
  (2, 'Bronze', 'برونز', 2);

INSERT INTO progression_requirements (level_id, name_en, name_ar, sort_order, is_active)
SELECT id, 'Know the scout promise', 'اعرف الوعد', 1, 1
FROM progression_levels WHERE stage_entity_id = 2 AND sort_order = 1;
INSERT INTO progression_requirements (level_id, name_en, name_ar, sort_order, is_active)
SELECT id, 'Tie a reef knot', 'عقدة مسطحة', 2, 1
FROM progression_levels WHERE stage_entity_id = 2 AND sort_order = 1;
INSERT INTO progression_requirements (level_id, name_en, name_ar, sort_order, is_active)
SELECT id, 'Lead a game', 'قد لعبة', 1, 1
FROM progression_levels WHERE stage_entity_id = 2 AND sort_order = 2;

INSERT INTO member_progression_cards (member_id, team_entity_id, stage_entity_id, status, started_at)
VALUES ('M00000001', 22, 2, 'Active', NOW());

INSERT INTO member_progression_requirements (
  card_id, source_requirement_id, level_name_en, level_name_ar, level_sort_order, name_en, name_ar, sort_order
)
SELECT c.id, r.id, l.name_en, l.name_ar, l.sort_order, r.name_en, r.name_ar, r.sort_order
FROM member_progression_cards c
JOIN progression_levels l ON l.stage_entity_id = c.stage_entity_id
JOIN progression_requirements r ON r.level_id = l.id
WHERE c.member_id = 'M00000001' AND c.status = 'Active';

INSERT INTO member_progression_completions (
  card_id, snapshot_requirement_id, marked_by_member_id, marked_at, leader_name_en, leader_name_ar
)
SELECT s.card_id, s.id, 'S00300001', NOW(), 'Super User', 'المشرف'
FROM member_progression_requirements s
WHERE s.name_en = 'Know the scout promise'
LIMIT 1;
