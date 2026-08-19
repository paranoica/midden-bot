ALTER TABLE messages ADD COLUMN text_folded TEXT NOT NULL DEFAULT '';

UPDATE messages SET text_folded = lower(text);

CREATE INDEX idx_messages_search ON messages (project_id, text_folded);
