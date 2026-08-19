from __future__ import annotations

from datetime import UTC, datetime

import pytest

from midden.bot.deps import Repositories
from midden.bot.log_commands import DEFAULT_LOG_SIZE, MAX_LOG_SIZE, parse_count
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config
from midden.db.repositories import SEARCH_LIMIT
from midden.llm.registry import DriverRegistry
from midden.pipeline.compaction import compact_pending_weeks
from midden.pipeline.log_commands import search_log, undo_last
from midden.pipeline.projects import create_project

ALPHA = 111
BETA = 222
CONFIG = load_config({ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "111:мито,222:клоун"})
NOW = datetime(2026, 8, 19, tzinfo=UTC)


@pytest.mark.parametrize(
    "raw,expected",
    [("", DEFAULT_LOG_SIZE), ("5", 5), ("0", 1), ("9999", MAX_LOG_SIZE), ("абв", DEFAULT_LOG_SIZE)],
)
def test_log_count_is_parsed_and_bounded(raw: str, expected: int) -> None:
    assert parse_count(raw) == expected


def test_recent_returns_the_last_messages_in_order(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    for index in range(5):
        repositories.messages.add(project.id, "мито", ALPHA, f"мысль {index}")

    recent = repositories.messages.recent(project.id, 2)

    assert [message.text for message in recent] == ["мысль 3", "мысль 4"]


def test_search_is_case_insensitive_and_skips_hidden(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    repositories.messages.add(project.id, "мито", ALPHA, "Нужен АГЕНТ")
    noise = repositories.messages.add(project.id, "мито", ALPHA, "агент не нужен")
    repositories.messages.hide(noise.id)

    found = repositories.messages.search(project.id, "агент")

    assert [message.text for message in found] == ["Нужен АГЕНТ"]


def test_undo_hides_only_your_own_last_message(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    repositories.messages.add(project.id, "мито", ALPHA, "моя первая")
    repositories.messages.add(project.id, "клоун", BETA, "чужая последняя")

    result = undo_last(repositories, project.id, ALPHA)

    assert result.hidden is True
    assert result.message is not None
    assert result.message.text == "моя первая"
    assert [m.text for m in repositories.messages.raw_log(project.id)] == ["чужая последняя"]


def test_undo_keeps_the_row_in_the_database(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    message = repositories.messages.add(project.id, "мито", ALPHA, "опечатка")

    undo_last(repositories, project.id, ALPHA)

    assert repositories.messages.max_id(project.id) == message.id


def test_undo_without_any_message_of_yours_changes_nothing(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    repositories.messages.add(project.id, "клоун", BETA, "чужая")

    result = undo_last(repositories, project.id, ALPHA)

    assert result.message is None
    assert result.hidden is False


async def test_undo_is_refused_for_a_message_already_inside_a_frozen_compact(
    repositories: Repositories,
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    repositories.messages.add(project.id, "мито", ALPHA, "старое", ts="2026-08-03T10:00:00+00:00")
    registry = DriverRegistry(CONFIG)
    await compact_pending_weeks(repositories, registry, project, ALPHA, now=NOW)

    result = undo_last(repositories, project.id, ALPHA)

    assert result.hidden is False
    assert result.blocked_period == "2026-08-03"
    assert len(repositories.messages.raw_log(project.id)) == 1


async def test_undo_still_works_for_the_tail_after_the_last_compact(
    repositories: Repositories,
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    repositories.messages.add(project.id, "мито", ALPHA, "старое", ts="2026-08-03T10:00:00+00:00")
    registry = DriverRegistry(CONFIG)
    await compact_pending_weeks(repositories, registry, project, ALPHA, now=NOW)
    repositories.messages.add(project.id, "мито", ALPHA, "свежее", ts="2026-08-18T10:00:00+00:00")

    result = undo_last(repositories, project.id, ALPHA)

    assert result.hidden is True
    assert result.message is not None
    assert result.message.text == "свежее"


async def test_undo_window_uses_the_last_compact_boundary_not_id_ranges(
    repositories: Repositories,
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    repositories.messages.add(project.id, "мито", ALPHA, "старое", ts="2026-08-03T10:00:00+00:00")
    registry = DriverRegistry(CONFIG)
    await compact_pending_weeks(repositories, registry, project, ALPHA, now=NOW)

    late = repositories.messages.add(
        project.id, "мито", ALPHA, "досланное задним числом", ts="2026-08-04T10:00:00+00:00"
    )

    result = undo_last(repositories, project.id, ALPHA)

    assert result.message is not None
    assert result.message.id == late.id
    assert result.hidden is True


def test_truncation_is_reported_only_when_results_were_actually_cut(
    repositories: Repositories,
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    for index in range(SEARCH_LIMIT):
        repositories.messages.add(project.id, "мито", ALPHA, f"повторяющееся слово {index}")

    exact = search_log(repositories, project.id, "повторяющееся")
    assert len(exact.messages) == SEARCH_LIMIT
    assert exact.truncated is False

    repositories.messages.add(project.id, "мито", ALPHA, "повторяющееся слово ещё одно")
    over = search_log(repositories, project.id, "повторяющееся")
    assert len(over.messages) == SEARCH_LIMIT
    assert over.truncated is True
