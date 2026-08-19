CREATE TABLE project_deletions (
    project_id INTEGER PRIMARY KEY REFERENCES projects (id),
    deleted_by INTEGER NOT NULL,
    deleted_at TEXT NOT NULL
);
