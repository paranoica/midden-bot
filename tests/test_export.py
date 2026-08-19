from __future__ import annotations

from pathlib import Path

import pytest

from midden.bot.delivery import TELEGRAM_MESSAGE_LIMIT, split_for_messages
from midden.bot.deps import Repositories
from midden.db.repositories import MessageSource, Project
from midden.export.markdown import NO_SUMMARY, NO_TERMS
from midden.pipeline.capture import capture_text
from midden.pipeline.export import export_project
from midden.pipeline.projects import create_project

ALPHA = 111


def test_export_writes_the_bundle_to_the_project_path(
    repositories: Repositories, tmp_path: Path
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "первая мысль")

    result = export_project(repositories, project, tmp_path)

    assert result.bundle.log_path == tmp_path / "midden" / "log.md"
    assert result.bundle.summary_path == tmp_path / "midden" / "summary.md"
    assert result.bundle.log_path.read_text(encoding="utf-8") == result.bundle.log


def test_log_document_keeps_authors_and_dates(repositories: Repositories, tmp_path: Path) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    repositories.messages.add(project.id, "мито", ALPHA, "мысль", ts="2026-08-19T10:00:00+00:00")

    result = export_project(repositories, project, tmp_path)

    assert "2026-08-19 · мито" in result.bundle.log
    assert "мысль" in result.bundle.log


def test_hidden_messages_are_excluded_from_the_bundle(
    repositories: Repositories, tmp_path: Path
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    kept = capture_text(repositories, ALPHA, "мито", "оставляем")
    dropped = capture_text(repositories, ALPHA, "мито", "не туда")
    assert dropped.message is not None and kept.message is not None
    repositories.messages.hide(dropped.message.id)

    result = export_project(repositories, project, tmp_path)

    assert "оставляем" in result.bundle.log
    assert "не туда" not in result.bundle.log


def test_export_is_byte_identical_when_nothing_changed(
    repositories: Repositories, tmp_path: Path
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "мысль")

    first = export_project(repositories, project, tmp_path).bundle.log
    second = export_project(repositories, project, tmp_path).bundle.log

    assert first == second


def test_bundle_includes_transcripts_links_and_the_lexicon(
    repositories: Repositories, tmp_path: Path
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    message = repositories.messages.add(
        project.id, "мито", ALPHA, "смотри ссылку", ts="2026-08-19T10:00:00+00:00"
    )
    repositories.links.add(
        message.id, "https://example.invalid/a", title="Заголовок", excerpt="Первый абзац"
    )
    repositories.terms.add(project.id, "мидден", "свалка идей", message.id)

    result = export_project(repositories, project, tmp_path)

    assert "Заголовок" in result.bundle.log
    assert "Первый абзац" in result.bundle.log
    assert "**мидден** — свалка идей" in result.bundle.log


def test_voice_without_a_transcript_is_marked_not_transcribed(
    repositories: Repositories, tmp_path: Path
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    repositories.messages.add(
        project.id,
        "мито",
        ALPHA,
        "",
        ts="2026-08-19T10:00:00+00:00",
        source=MessageSource.VOICE,
        raw_audio_path="audio/1.ogg",
    )

    result = export_project(repositories, project, tmp_path)

    assert "не расшифровано" in result.bundle.log


def test_summary_document_states_when_there_is_none(
    repositories: Repositories, tmp_path: Path
) -> None:
    project = create_project(repositories, ALPHA, "empty").project

    result = export_project(repositories, project, tmp_path)

    assert NO_SUMMARY in result.bundle.summary
    assert NO_TERMS in result.bundle.log


def test_summary_document_records_model_and_boundary(
    repositories: Repositories, tmp_path: Path
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    repositories.summaries.add(project.id, "## 1. Суть\nтекст", "[]", 42, "sonnet-class")

    result = export_project(repositories, project, tmp_path)

    assert "sonnet-class" in result.bundle.summary
    assert "№42" in result.bundle.summary


def test_export_refuses_a_name_that_escapes_the_directory(
    repositories: Repositories, tmp_path: Path
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    escaping = Project(
        id=project.id, name="../escaped", created_at=project.created_at, status=project.status
    )

    with pytest.raises(ValueError, match="escapes the export directory"):
        export_project(repositories, escaping, tmp_path / "projects")

    assert not (tmp_path / "escaped").exists()


def test_a_long_document_is_split_on_paragraph_boundaries() -> None:
    text = "\n\n".join(f"## {number}. Раздел\n{'мысль ' * 400}" for number in range(1, 10))

    parts = split_for_messages(text)

    assert len(parts) > 1
    assert all(len(part) <= TELEGRAM_MESSAGE_LIMIT for part in parts)
    assert all(part.lstrip().startswith("## ") for part in parts)


def test_a_short_document_stays_one_message() -> None:
    assert split_for_messages("коротко") == ["коротко"]


def test_a_single_block_longer_than_the_limit_is_cut_rather_than_lost() -> None:
    parts = split_for_messages("а" * (TELEGRAM_MESSAGE_LIMIT * 2 + 10))

    assert len(parts) == 3
    assert sum(len(part) for part in parts) == TELEGRAM_MESSAGE_LIMIT * 2 + 10
