CREATE TABLE projects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    name_folded TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived'))
);

CREATE TABLE messages (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects (id),
    author TEXT NOT NULL,
    author_id INTEGER NOT NULL,
    ts TEXT NOT NULL,
    text TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'text' CHECK (source IN ('text', 'voice')),
    raw_audio_path TEXT,
    hidden INTEGER NOT NULL DEFAULT 0 CHECK (hidden IN (0, 1)),
    CHECK (source = 'voice' OR raw_audio_path IS NULL)
);

CREATE INDEX idx_messages_project ON messages (project_id, id);

CREATE TRIGGER messages_forbid_delete BEFORE DELETE ON messages
BEGIN
    SELECT RAISE(ABORT, 'messages is append-only: use hidden instead of delete');
END;

CREATE TRIGGER messages_forbid_rewrite BEFORE UPDATE OF
    project_id, author, author_id, ts, text, source, raw_audio_path ON messages
BEGIN
    SELECT RAISE(ABORT, 'messages is append-only: only hidden may change after insert');
END;

CREATE TABLE compacts (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects (id),
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    body TEXT NOT NULL,
    msg_id_from INTEGER NOT NULL,
    msg_id_to INTEGER NOT NULL,
    frozen INTEGER NOT NULL DEFAULT 1 CHECK (frozen IN (0, 1)),
    created_at TEXT NOT NULL,
    model TEXT NOT NULL,
    UNIQUE (project_id, period_start)
);

CREATE TRIGGER compacts_forbid_update BEFORE UPDATE ON compacts
WHEN OLD.frozen = 1
BEGIN
    SELECT RAISE(ABORT, 'a frozen compact is immutable');
END;

CREATE TRIGGER compacts_forbid_delete BEFORE DELETE ON compacts
WHEN OLD.frozen = 1
BEGIN
    SELECT RAISE(ABORT, 'a frozen compact is immutable');
END;

CREATE TABLE summaries (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects (id),
    created_at TEXT NOT NULL,
    body TEXT NOT NULL,
    based_on_compacts TEXT NOT NULL,
    based_on_msg_to INTEGER,
    model TEXT NOT NULL
);

CREATE INDEX idx_summaries_project ON summaries (project_id, created_at);

CREATE TABLE project_terms (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects (id),
    term TEXT NOT NULL,
    term_folded TEXT NOT NULL,
    meaning TEXT NOT NULL,
    first_seen_msg_id INTEGER NOT NULL REFERENCES messages (id),
    UNIQUE (project_id, term_folded)
);

CREATE TABLE current_projects (
    user_id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects (id),
    updated_at TEXT NOT NULL
);

CREATE TABLE manual_requests (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER REFERENCES projects (id),
    requester_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    tier TEXT NOT NULL CHECK (tier IN ('cheap', 'analytic')),
    prompt TEXT NOT NULL,
    prompt_hash TEXT NOT NULL,
    pin_msg_id_to INTEGER NOT NULL DEFAULT 0,
    pin_compact_ids TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'answered')),
    response TEXT,
    model TEXT,
    created_at TEXT NOT NULL,
    answered_at TEXT,
    CHECK (status = 'pending' OR response IS NOT NULL),
    CHECK (status = 'pending' OR model IS NOT NULL)
);

CREATE INDEX idx_manual_requests_hash ON manual_requests (prompt_hash);

CREATE TABLE transcripts (
    message_id INTEGER PRIMARY KEY REFERENCES messages (id),
    text TEXT NOT NULL,
    model TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE link_previews (
    id INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES messages (id),
    url TEXT NOT NULL,
    title TEXT,
    excerpt TEXT,
    fetched_at TEXT NOT NULL,
    error TEXT,
    UNIQUE (message_id, url)
);

CREATE TABLE pending_captures (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    author TEXT NOT NULL,
    text TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'text' CHECK (source IN ('text', 'voice')),
    raw_audio_path TEXT,
    ts TEXT NOT NULL,
    CHECK (source = 'voice' OR raw_audio_path IS NULL)
);

CREATE INDEX idx_pending_captures_user ON pending_captures (user_id, id);
