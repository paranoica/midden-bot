CREATE TABLE research_findings (
    id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES projects (id),
    query TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    snippet TEXT NOT NULL,
    source TEXT NOT NULL,
    retrieved_at TEXT NOT NULL,
    added_by INTEGER NOT NULL
);

CREATE INDEX idx_research_project ON research_findings (project_id, id);

ALTER TABLE manual_requests ADD COLUMN pin_research_id_to INTEGER NOT NULL DEFAULT 0;
