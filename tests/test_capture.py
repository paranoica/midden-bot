from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from unittest.mock import patch

import pytest

from midden.bot.deps import Repositories
from midden.db.repositories import MessageRepository, MessageSource, PendingCapture
from midden.pipeline.capture import capture_text, file_pending
from midden.pipeline.projects import create_project, switch_project

ALPHA = 111
BETA = 222


def test_plain_text_lands_in_the_current_project_verbatim(repositories: Repositories) -> None:
    create_project(repositories, ALPHA, "midden")

    result = capture_text(repositories, ALPHA, "alpha", "  нужен агент, чтобы идеи скидывать  ")

    assert result.held is False
    assert result.message is not None
    assert result.message.text == "  нужен агент, чтобы идеи скидывать  "
    assert result.message.author == "alpha"
    assert result.message.source is MessageSource.TEXT


def test_capture_touches_no_model_and_needs_no_driver(repositories: Repositories) -> None:
    create_project(repositories, ALPHA, "midden")

    result = capture_text(repositories, ALPHA, "alpha", "мысль")

    assert result.message is not None
    assert repositories.messages.raw_log(result.message.project_id) == [result.message]


def test_message_without_a_current_project_is_held_not_dropped(
    repositories: Repositories,
) -> None:
    result = capture_text(repositories, ALPHA, "alpha", "первая мысль до всякого проекта")

    assert result.held is True
    assert result.message is None
    held = repositories.pending.list_for(ALPHA)
    assert [item.text for item in held] == ["первая мысль до всякого проекта"]


def test_held_messages_are_filed_on_first_project_with_original_timestamps(
    repositories: Repositories,
) -> None:
    capture_text(repositories, ALPHA, "alpha", "первая")
    capture_text(repositories, ALPHA, "alpha", "вторая")
    held = repositories.pending.list_for(ALPHA)

    result = create_project(repositories, ALPHA, "midden")

    assert result.filed == 2
    log = repositories.messages.raw_log(result.project.id)
    assert [message.text for message in log] == ["первая", "вторая"]
    assert [message.ts for message in log] == [item.ts for item in held]
    assert repositories.pending.list_for(ALPHA) == []


def test_holding_is_per_user(repositories: Repositories) -> None:
    capture_text(repositories, ALPHA, "alpha", "мысль альфы")
    capture_text(repositories, BETA, "beta", "мысль беты")

    result = create_project(repositories, ALPHA, "midden")

    assert result.filed == 1
    assert [item.text for item in repositories.pending.list_for(BETA)] == ["мысль беты"]


def test_filing_is_idempotent_after_a_second_switch(repositories: Repositories) -> None:
    capture_text(repositories, ALPHA, "alpha", "одна")
    first = create_project(repositories, ALPHA, "first")
    second = create_project(repositories, ALPHA, "second")

    assert first.filed == 1
    assert second.filed == 0
    assert len(repositories.messages.raw_log(first.project.id)) == 1
    assert repositories.messages.raw_log(second.project.id) == []


def test_two_users_write_into_independent_current_projects(repositories: Repositories) -> None:
    alpha_project = create_project(repositories, ALPHA, "alpha project").project
    beta_project = create_project(repositories, BETA, "beta project").project

    capture_text(repositories, ALPHA, "alpha", "в проект альфы")
    capture_text(repositories, BETA, "beta", "в проект беты")

    assert [m.text for m in repositories.messages.raw_log(alpha_project.id)] == ["в проект альфы"]
    assert [m.text for m in repositories.messages.raw_log(beta_project.id)] == ["в проект беты"]


def test_switching_projects_redirects_later_captures(repositories: Repositories) -> None:
    first = create_project(repositories, ALPHA, "first").project
    second = create_project(repositories, ALPHA, "second").project

    capture_text(repositories, ALPHA, "alpha", "во второй")
    switch_project(repositories, ALPHA, first.id)
    capture_text(repositories, ALPHA, "alpha", "снова в первый")

    assert [m.text for m in repositories.messages.raw_log(second.id)] == ["во второй"]
    assert [m.text for m in repositories.messages.raw_log(first.id)] == ["снова в первый"]


def test_file_pending_returns_zero_when_nothing_is_held(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "midden").project

    assert file_pending(repositories, ALPHA, project.id) == 0


def test_voice_arriving_before_any_project_is_held_with_its_audio(
    repositories: Repositories,
) -> None:
    result = capture_text(
        repositories,
        ALPHA,
        "alpha",
        "",
        source=MessageSource.VOICE,
        raw_audio_path="audio/1.ogg",
    )

    assert result.held is True
    held = repositories.pending.list_for(ALPHA)
    assert [(item.source, item.raw_audio_path) for item in held] == [
        (MessageSource.VOICE, "audio/1.ogg")
    ]


def test_held_voice_is_filed_as_voice(repositories: Repositories) -> None:
    capture_text(
        repositories,
        ALPHA,
        "alpha",
        "",
        source=MessageSource.VOICE,
        raw_audio_path="audio/1.ogg",
    )

    result = create_project(repositories, ALPHA, "midden")
    log = repositories.messages.raw_log(result.project.id)

    assert [(m.source, m.raw_audio_path) for m in log] == [(MessageSource.VOICE, "audio/1.ogg")]


def test_filing_held_captures_is_all_or_nothing(repositories: Repositories) -> None:
    capture_text(repositories, ALPHA, "alpha", "одна")
    capture_text(repositories, ALPHA, "alpha", "вторая")
    project = repositories.projects.create("target")

    with (
        patch.object(MessageRepository, "add_many", side_effect=sqlite3.OperationalError("locked")),
        pytest.raises(sqlite3.OperationalError),
    ):
        file_pending(repositories, ALPHA, project.id)

    assert len(repositories.pending.list_for(ALPHA)) == 2
    assert repositories.messages.raw_log(project.id) == []


def test_a_failure_midway_leaves_no_partial_messages(repositories: Repositories) -> None:
    capture_text(repositories, ALPHA, "alpha", "одна")
    capture_text(repositories, ALPHA, "alpha", "вторая")
    project = repositories.projects.create("target")
    original = MessageRepository.add_many

    def explode_after_insert(
        self: MessageRepository, project_id: int, items: Sequence[PendingCapture]
    ) -> int:
        original(self, project_id, items)
        raise sqlite3.OperationalError("died after writing")

    with (
        patch.object(MessageRepository, "add_many", explode_after_insert),
        pytest.raises(sqlite3.OperationalError),
    ):
        file_pending(repositories, ALPHA, project.id)

    filed = repositories.messages.raw_log(project.id)
    assert len(filed) == 2
    assert repositories.pending.list_for(ALPHA) == []
