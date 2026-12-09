-- Hot-path indexes for entity attendance / event search fan-out
-- Safe to re-run only if these names are absent.
CREATE INDEX idx_attendance_event_id ON attendance (event_id);
CREATE INDEX idx_attendance_member_id ON attendance (member_id);
CREATE INDEX idx_attendance_event_member ON attendance (event_id, member_id);
CREATE INDEX idx_events_event_id ON events (event_id);
CREATE INDEX idx_events_organizing_entity ON events (organizing_entity_id);
CREATE INDEX idx_entity_members_entity_active ON entity_members (entity_id, date_to);
CREATE INDEX idx_entity_members_member ON entity_members (member_id);
