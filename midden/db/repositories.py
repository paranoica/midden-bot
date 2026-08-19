from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from midden.db.connection import Database


class ProjectExistsError(RuntimeError):
    pass


class ProjectStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class MessageSource(StrEnum):
    TEXT = "text"
    VOICE = "voice"


@dataclass(frozen=True, slots=True)
class Project:
    id: int
    name: str
    created_at: str
    status: ProjectStatus


@dataclass(frozen=True, slots=True)
class Message:
    id: int
    project_id: int
    author: str
    author_id: int
    ts: str
    text: str
    source: MessageSource
    raw_audio_path: str | None
    hidden: bool


@dataclass(frozen=True, slots=True)
class Transcript:
    message_id: int
    text: str
    model: str
    created_at: str


@dataclass(frozen=True, slots=True)
class LinkPreview:
    id: int
    message_id: int
    url: str
    title: str | None
    excerpt: str | None
    error: str | None


@dataclass(frozen=True, slots=True)
class ProjectTerm:
    id: int
    project_id: int
    term: str
    meaning: str
    first_seen_msg_id: int


@dataclass(frozen=True, slots=True)
class ResearchFinding:
    id: int
    project_id: int
    query: str
    title: str
    url: str
    snippet: str
    source: str
    retrieved_at: str


@dataclass(frozen=True, slots=True)
class Compact:
    id: int
    project_id: int
    period_start: str
    period_end: str
    body: str
    msg_id_from: int
    msg_id_to: int
    frozen: bool
    model: str


@dataclass(frozen=True, slots=True)
class Summary:
    id: int
    project_id: int
    created_at: str
    body: str
    based_on_compacts: str
    based_on_msg_to: int | None
    model: str


@dataclass(frozen=True, slots=True)
class ManualRequest:
    seq: int
    project_id: int | None
    requester_id: int
    kind: str
    tier: str
    prompt: str
    prompt_hash: str
    pin_msg_id_to: int
    pin_compact_ids: str
    pin_research_id_to: int
    status: str
    response: str | None
    model: str | None


@dataclass(frozen=True, slots=True)
class PendingCapture:
    id: int
    user_id: int
    author: str
    text: str
    source: MessageSource
    raw_audio_path: str | None
    ts: str


SEARCH_LIMIT = 200


def fts_query(needle: str) -> str:
    """Build a prefix MATCH query, quoting each token so punctuation cannot become syntax."""
    tokens = [token for token in re.split(r"\W+", needle, flags=re.UNICODE) if token]
    if not tokens:
        return ""
    return " ".join(f'"{token}"*' for token in tokens)


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _project(row: sqlite3.Row) -> Project:
    return Project(
        id=int(row["id"]),
        name=str(row["name"]),
        created_at=str(row["created_at"]),
        status=ProjectStatus(str(row["status"])),
    )


def _message(row: sqlite3.Row) -> Message:
    audio = row["raw_audio_path"]
    return Message(
        id=int(row["id"]),
        project_id=int(row["project_id"]),
        author=str(row["author"]),
        author_id=int(row["author_id"]),
        ts=str(row["ts"]),
        text=str(row["text"]),
        source=MessageSource(str(row["source"])),
        raw_audio_path=None if audio is None else str(audio),
        hidden=bool(row["hidden"]),
    )


def _transcript(row: sqlite3.Row) -> Transcript:
    return Transcript(
        message_id=int(row["message_id"]),
        text=str(row["text"]),
        model=str(row["model"]),
        created_at=str(row["created_at"]),
    )


def _link_preview(row: sqlite3.Row) -> LinkPreview:
    title = row["title"]
    excerpt = row["excerpt"]
    error = row["error"]
    return LinkPreview(
        id=int(row["id"]),
        message_id=int(row["message_id"]),
        url=str(row["url"]),
        title=None if title is None else str(title),
        excerpt=None if excerpt is None else str(excerpt),
        error=None if error is None else str(error),
    )


def _project_term(row: sqlite3.Row) -> ProjectTerm:
    return ProjectTerm(
        id=int(row["id"]),
        project_id=int(row["project_id"]),
        term=str(row["term"]),
        meaning=str(row["meaning"]),
        first_seen_msg_id=int(row["first_seen_msg_id"]),
    )


def _research(row: sqlite3.Row) -> ResearchFinding:
    return ResearchFinding(
        id=int(row["id"]),
        project_id=int(row["project_id"]),
        query=str(row["query"]),
        title=str(row["title"]),
        url=str(row["url"]),
        snippet=str(row["snippet"]),
        source=str(row["source"]),
        retrieved_at=str(row["retrieved_at"]),
    )


def _compact(row: sqlite3.Row) -> Compact:
    return Compact(
        id=int(row["id"]),
        project_id=int(row["project_id"]),
        period_start=str(row["period_start"]),
        period_end=str(row["period_end"]),
        body=str(row["body"]),
        msg_id_from=int(row["msg_id_from"]),
        msg_id_to=int(row["msg_id_to"]),
        frozen=bool(row["frozen"]),
        model=str(row["model"]),
    )


def _summary(row: sqlite3.Row) -> Summary:
    based_on = row["based_on_msg_to"]
    return Summary(
        id=int(row["id"]),
        project_id=int(row["project_id"]),
        created_at=str(row["created_at"]),
        body=str(row["body"]),
        based_on_compacts=str(row["based_on_compacts"]),
        based_on_msg_to=None if based_on is None else int(based_on),
        model=str(row["model"]),
    )


def _manual_request(row: sqlite3.Row) -> ManualRequest:
    project_id = row["project_id"]
    response = row["response"]
    model = row["model"]
    return ManualRequest(
        seq=int(row["seq"]),
        project_id=None if project_id is None else int(project_id),
        requester_id=int(row["requester_id"]),
        kind=str(row["kind"]),
        tier=str(row["tier"]),
        prompt=str(row["prompt"]),
        prompt_hash=str(row["prompt_hash"]),
        pin_msg_id_to=int(row["pin_msg_id_to"]),
        pin_compact_ids=str(row["pin_compact_ids"]),
        pin_research_id_to=int(row["pin_research_id_to"]),
        status=str(row["status"]),
        response=None if response is None else str(response),
        model=None if model is None else str(model),
    )


def _pending(row: sqlite3.Row) -> PendingCapture:
    audio = row["raw_audio_path"]
    return PendingCapture(
        id=int(row["id"]),
        user_id=int(row["user_id"]),
        author=str(row["author"]),
        text=str(row["text"]),
        source=MessageSource(str(row["source"])),
        raw_audio_path=None if audio is None else str(audio),
        ts=str(row["ts"]),
    )


class ProjectRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def create(self, name: str) -> Project:
        folded = name.casefold()
        with self.database.transaction() as connection:
            existing = connection.execute(
                "SELECT id FROM projects WHERE name_folded = ?", (folded,)
            ).fetchone()
            if existing is not None:
                raise ProjectExistsError(name)
            cursor = connection.execute(
                "INSERT INTO projects (name, name_folded, created_at, status) VALUES (?, ?, ?, ?)",
                (name, folded, utc_now(), ProjectStatus.ACTIVE.value),
            )
            row = connection.execute(
                "SELECT * FROM projects WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _project(row)

    def get(self, project_id: int) -> Project | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM projects WHERE id = ?", (project_id,)
            ).fetchone()
        return None if row is None else _project(row)

    def find_by_name(self, name: str) -> Project | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM projects WHERE name_folded = ?", (name.casefold(),)
            ).fetchone()
        return None if row is None else _project(row)

    def list_active(self) -> list[Project]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT p.* FROM projects p "
                "LEFT JOIN project_deletions d ON d.project_id = p.id "
                "WHERE p.status = ? AND d.project_id IS NULL ORDER BY p.created_at, p.id",
                (ProjectStatus.ACTIVE.value,),
            ).fetchall()
        return [_project(row) for row in rows]

    def delete(self, project_id: int, deleted_by: int) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO project_deletions (project_id, deleted_by, deleted_at) "
                "VALUES (?, ?, ?) ON CONFLICT (project_id) DO NOTHING",
                (project_id, deleted_by, utc_now()),
            )

    def restore(self, project_id: int) -> None:
        with self.database.transaction() as connection:
            connection.execute("DELETE FROM project_deletions WHERE project_id = ?", (project_id,))

    def is_deleted(self, project_id: int) -> bool:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM project_deletions WHERE project_id = ?", (project_id,)
            ).fetchone()
        return row is not None

    def archive(self, project_id: int) -> None:
        self._set_status(project_id, ProjectStatus.ARCHIVED)

    def activate(self, project_id: int) -> None:
        self._set_status(project_id, ProjectStatus.ACTIVE)

    def _set_status(self, project_id: int, status: ProjectStatus) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                "UPDATE projects SET status = ? WHERE id = ?", (status.value, project_id)
            )


class MessageRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def add(
        self,
        project_id: int,
        author: str,
        author_id: int,
        text: str,
        ts: str | None = None,
        source: MessageSource = MessageSource.TEXT,
        raw_audio_path: str | None = None,
    ) -> Message:
        with self.database.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO messages (project_id, author, author_id, ts, text, source, "
                "raw_audio_path) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    project_id,
                    author,
                    author_id,
                    ts or utc_now(),
                    text,
                    source.value,
                    raw_audio_path,
                ),
            )
            row = connection.execute(
                "SELECT * FROM messages WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _message(row)

    def raw_log(
        self, project_id: int, after_id: int = 0, up_to_id: int | None = None
    ) -> list[Message]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM messages WHERE project_id = ? AND hidden = 0 AND id > ? "
                "AND id <= COALESCE(?, (SELECT COALESCE(MAX(id), 0) FROM messages "
                "WHERE project_id = ?)) ORDER BY id",
                (project_id, after_id, up_to_id, project_id),
            ).fetchall()
        return [_message(row) for row in rows]

    def recent(self, project_id: int, limit: int) -> list[Message]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM messages WHERE project_id = ? AND hidden = 0 "
                "ORDER BY id DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        return [_message(row) for row in reversed(rows)]

    def search(self, project_id: int, needle: str, limit: int = SEARCH_LIMIT) -> list[Message]:
        query = fts_query(needle)
        if not query:
            return []

        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT m.* FROM messages m JOIN messages_fts f ON f.rowid = m.id "
                "WHERE messages_fts MATCH ? AND m.project_id = ? AND m.hidden = 0 "
                "ORDER BY m.id LIMIT ?",
                (query, project_id, limit),
            ).fetchall()
        return [_message(row) for row in rows]

    def last_by_author(self, project_id: int, author_id: int) -> Message | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM messages WHERE project_id = ? AND author_id = ? AND hidden = 0 "
                "ORDER BY id DESC LIMIT 1",
                (project_id, author_id),
            ).fetchone()
        return None if row is None else _message(row)

    def hide(self, message_id: int) -> None:
        with self.database.transaction() as connection:
            connection.execute("UPDATE messages SET hidden = 1 WHERE id = ?", (message_id,))

    def file_pending(self, project_id: int, user_id: int) -> int:
        with self.database.transaction() as connection:
            held = connection.execute(
                "SELECT * FROM pending_captures WHERE user_id = ? ORDER BY id", (user_id,)
            ).fetchall()
            if not held:
                return 0

            for row in held:
                item = _pending(row)
                connection.execute(
                    "INSERT INTO messages (project_id, author, author_id, ts, text, source, "
                    "raw_audio_path) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        project_id,
                        item.author,
                        item.user_id,
                        item.ts,
                        item.text,
                        item.source.value,
                        item.raw_audio_path,
                    ),
                )
            connection.execute("DELETE FROM pending_captures WHERE user_id = ?", (user_id,))
        return len(held)

    def max_id(self, project_id: int) -> int:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(id), 0) AS top FROM messages WHERE project_id = ?",
                (project_id,),
            ).fetchone()
        return int(row["top"])


class CurrentProjectRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def get(self, user_id: int) -> int | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT project_id FROM current_projects WHERE user_id = ?", (user_id,)
            ).fetchone()
        return None if row is None else int(row["project_id"])

    def set(self, user_id: int, project_id: int) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO current_projects (user_id, project_id, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT (user_id) DO UPDATE SET project_id = excluded.project_id, "
                "updated_at = excluded.updated_at",
                (user_id, project_id, utc_now()),
            )

    def clear_for_project(self, project_id: int) -> None:
        with self.database.transaction() as connection:
            connection.execute("DELETE FROM current_projects WHERE project_id = ?", (project_id,))


class TranscriptRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def add(self, message_id: int, text: str, model: str) -> Transcript:
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO transcripts (message_id, text, model, created_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (message_id) DO NOTHING",
                (message_id, text, model, utc_now()),
            )
            row = connection.execute(
                "SELECT * FROM transcripts WHERE message_id = ?", (message_id,)
            ).fetchone()
        return _transcript(row)

    def get(self, message_id: int) -> Transcript | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM transcripts WHERE message_id = ?", (message_id,)
            ).fetchone()
        return _transcript(row) if row is not None else None

    def for_project(self, project_id: int) -> dict[int, str]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT t.* FROM transcripts t JOIN messages m ON m.id = t.message_id "
                "WHERE m.project_id = ? ORDER BY t.message_id",
                (project_id,),
            ).fetchall()
        return {int(row["message_id"]): str(row["text"]) for row in rows}

    def awaiting(self, limit: int = 20) -> list[Message]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT m.* FROM messages m LEFT JOIN transcripts t ON t.message_id = m.id "
                "WHERE m.source = ? AND m.raw_audio_path IS NOT NULL AND t.message_id IS NULL "
                "ORDER BY m.id LIMIT ?",
                (MessageSource.VOICE.value, limit),
            ).fetchall()
        return [_message(row) for row in rows]


class LinkPreviewRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def add(
        self,
        message_id: int,
        url: str,
        title: str | None = None,
        excerpt: str | None = None,
        error: str | None = None,
    ) -> LinkPreview:
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO link_previews (message_id, url, title, excerpt, fetched_at, error) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (message_id, url) DO UPDATE SET "
                "title = excluded.title, excerpt = excluded.excerpt, error = excluded.error, "
                "fetched_at = excluded.fetched_at",
                (message_id, url, title, excerpt, utc_now(), error),
            )
            row = connection.execute(
                "SELECT * FROM link_previews WHERE message_id = ? AND url = ?", (message_id, url)
            ).fetchone()
        return _link_preview(row)

    def for_project(self, project_id: int) -> dict[int, list[LinkPreview]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT p.* FROM link_previews p JOIN messages m ON m.id = p.message_id "
                "WHERE m.project_id = ? ORDER BY p.id",
                (project_id,),
            ).fetchall()

        grouped: dict[int, list[LinkPreview]] = {}
        for row in rows:
            preview = _link_preview(row)
            grouped.setdefault(preview.message_id, []).append(preview)
        return grouped


class ProjectTermRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def add(self, project_id: int, term: str, meaning: str, first_seen_msg_id: int) -> ProjectTerm:
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO project_terms (project_id, term, term_folded, meaning, "
                "first_seen_msg_id) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT (project_id, term_folded) DO UPDATE SET meaning = excluded.meaning",
                (project_id, term, term.casefold(), meaning, first_seen_msg_id),
            )
            row = connection.execute(
                "SELECT * FROM project_terms WHERE project_id = ? AND term_folded = ?",
                (project_id, term.casefold()),
            ).fetchone()
        return _project_term(row)

    def for_project(self, project_id: int) -> list[ProjectTerm]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM project_terms WHERE project_id = ? ORDER BY term_folded",
                (project_id,),
            ).fetchall()
        return [_project_term(row) for row in rows]

    def lexicon(self, project_id: int) -> dict[str, str]:
        return {term.term: term.meaning for term in self.for_project(project_id)}

    def mark_extracted(self, compact_id: int, model: str, found: int) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO term_extractions (compact_id, created_at, model, found) "
                "VALUES (?, ?, ?, ?) ON CONFLICT (compact_id) DO NOTHING",
                (compact_id, utc_now(), model, found),
            )

    def extracted_compacts(self, project_id: int) -> set[int]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT e.compact_id FROM term_extractions e "
                "JOIN compacts c ON c.id = e.compact_id WHERE c.project_id = ?",
                (project_id,),
            ).fetchall()
        return {int(row["compact_id"]) for row in rows}


class ResearchRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def add(
        self,
        project_id: int,
        query: str,
        title: str,
        url: str,
        snippet: str,
        source: str,
        added_by: int,
        retrieved_at: str | None = None,
    ) -> ResearchFinding:
        with self.database.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO research_findings (project_id, query, title, url, snippet, source, "
                "retrieved_at, added_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    project_id,
                    query,
                    title,
                    url,
                    snippet,
                    source,
                    retrieved_at or utc_now(),
                    added_by,
                ),
            )
            row = connection.execute(
                "SELECT * FROM research_findings WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _research(row)

    def for_project(self, project_id: int, up_to_id: int | None = None) -> list[ResearchFinding]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM research_findings WHERE project_id = ? "
                "AND id <= COALESCE(?, (SELECT COALESCE(MAX(id), 0) FROM research_findings "
                "WHERE project_id = ?)) ORDER BY id",
                (project_id, up_to_id, project_id),
            ).fetchall()
        return [_research(row) for row in rows]

    def max_id(self, project_id: int) -> int:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(id), 0) AS top FROM research_findings WHERE project_id = ?",
                (project_id,),
            ).fetchone()
        return int(row["top"])


class CompactRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def add(
        self,
        project_id: int,
        period_start: str,
        period_end: str,
        body: str,
        msg_id_from: int,
        msg_id_to: int,
        model: str,
    ) -> Compact:
        with self.database.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO compacts (project_id, period_start, period_end, body, msg_id_from, "
                "msg_id_to, frozen, created_at, model) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)",
                (
                    project_id,
                    period_start,
                    period_end,
                    body,
                    msg_id_from,
                    msg_id_to,
                    utc_now(),
                    model,
                ),
            )
            row = connection.execute(
                "SELECT * FROM compacts WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _compact(row)

    def for_project(self, project_id: int) -> list[Compact]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM compacts WHERE project_id = ? ORDER BY period_start", (project_id,)
            ).fetchall()
        return [_compact(row) for row in rows]

    def periods(self, project_id: int) -> set[str]:
        return {compact.period_start for compact in self.for_project(project_id)}

    def highest_covered_message(self, project_id: int) -> int:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(msg_id_to), 0) AS top FROM compacts WHERE project_id = ?",
                (project_id,),
            ).fetchone()
        return int(row["top"])


class SummaryRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def add(
        self,
        project_id: int,
        body: str,
        based_on_compacts: str,
        based_on_msg_to: int | None,
        model: str,
    ) -> Summary:
        with self.database.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO summaries (project_id, created_at, body, based_on_compacts, "
                "based_on_msg_to, model) VALUES (?, ?, ?, ?, ?, ?)",
                (project_id, utc_now(), body, based_on_compacts, based_on_msg_to, model),
            )
            row = connection.execute(
                "SELECT * FROM summaries WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _summary(row)

    def latest(self, project_id: int, limit: int = 1) -> list[Summary]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM summaries WHERE project_id = ? ORDER BY id DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        return [_summary(row) for row in rows]


class ManualRequestRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def add(
        self,
        requester_id: int,
        project_id: int | None,
        kind: str,
        tier: str,
        prompt: str,
        prompt_hash: str,
        pin_msg_id_to: int,
        pin_compact_ids: str,
        pin_research_id_to: int = 0,
    ) -> ManualRequest:
        with self.database.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO manual_requests (project_id, requester_id, kind, tier, prompt, "
                "prompt_hash, pin_msg_id_to, pin_compact_ids, pin_research_id_to, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    project_id,
                    requester_id,
                    kind,
                    tier,
                    prompt,
                    prompt_hash,
                    pin_msg_id_to,
                    pin_compact_ids,
                    pin_research_id_to,
                    utc_now(),
                ),
            )
            row = connection.execute(
                "SELECT * FROM manual_requests WHERE seq = ?", (cursor.lastrowid,)
            ).fetchone()
        return _manual_request(row)

    def get(self, seq: int) -> ManualRequest | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM manual_requests WHERE seq = ?", (seq,)
            ).fetchone()
        return None if row is None else _manual_request(row)

    def answered_for(self, prompt_hash: str) -> ManualRequest | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM manual_requests WHERE prompt_hash = ? AND status = 'answered' "
                "ORDER BY seq DESC LIMIT 1",
                (prompt_hash,),
            ).fetchone()
        return None if row is None else _manual_request(row)

    def pending_for(self, prompt_hash: str) -> ManualRequest | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM manual_requests WHERE prompt_hash = ? AND status = 'pending' "
                "ORDER BY seq LIMIT 1",
                (prompt_hash,),
            ).fetchone()
        return None if row is None else _manual_request(row)

    def answer(self, seq: int, response: str, model: str) -> ManualRequest | None:
        with self.database.transaction() as connection:
            updated = connection.execute(
                "UPDATE manual_requests SET status = 'answered', response = ?, model = ?, "
                "answered_at = ? WHERE seq = ? AND status = 'pending'",
                (response, model, utc_now(), seq),
            )
            if updated.rowcount == 0:
                return None
            row = connection.execute(
                "SELECT * FROM manual_requests WHERE seq = ?", (seq,)
            ).fetchone()
        return _manual_request(row)


class PendingCaptureRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def add(
        self,
        user_id: int,
        author: str,
        text: str,
        ts: str | None = None,
        source: MessageSource = MessageSource.TEXT,
        raw_audio_path: str | None = None,
    ) -> PendingCapture:
        with self.database.transaction() as connection:
            cursor = connection.execute(
                "INSERT INTO pending_captures (user_id, author, text, source, raw_audio_path, ts) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, author, text, source.value, raw_audio_path, ts or utc_now()),
            )
            row = connection.execute(
                "SELECT * FROM pending_captures WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        return _pending(row)

    def list_for(self, user_id: int) -> list[PendingCapture]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM pending_captures WHERE user_id = ? ORDER BY id", (user_id,)
            ).fetchall()
        return [_pending(row) for row in rows]
