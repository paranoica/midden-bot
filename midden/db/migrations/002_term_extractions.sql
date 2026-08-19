CREATE TABLE term_extractions (
    compact_id INTEGER PRIMARY KEY REFERENCES compacts (id),
    created_at TEXT NOT NULL,
    model TEXT NOT NULL,
    found INTEGER NOT NULL DEFAULT 0
);
