DROP INDEX IF EXISTS idx_messages_search;

ALTER TABLE messages DROP COLUMN text_folded;
