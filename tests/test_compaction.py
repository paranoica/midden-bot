from __future__ import annotations

import sqlite3
from datetime import UTC, datetime

import pytest

from midden.bot.deps import Repositories
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config
from midden.db.repositories import Project
from midden.llm.registry import DriverRegistry
from midden.pipeline.compaction import compact_pending_weeks, weeks_awaiting_compaction
from midden.pipeline.projects import archive_current, create_project
from midden.pipeline.weeks import week_of
from midden.prompts.compact import build_compact_prompt

ALPHA = 111
CONFIG = load_config({ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "111:мито"})
NOW = datetime(2026, 8, 19, tzinfo=UTC)


@pytest.fixture
def registry() -> DriverRegistry:
    return DriverRegistry(CONFIG)


def _seed(repositories: Repositories, name: str = "midden") -> Project:
    project = create_project(repositories, ALPHA, name).project
    for day, text in [
        ("2026-08-03", "первая неделя, решили на своём железе"),
        ("2026-08-05", "первая неделя, отбросили мобилку"),
        ("2026-08-11", "вторая неделя, бюджет 200 баксов"),
        ("2026-08-18", "текущая неделя, ещё идёт"),
    ]:
        repositories.messages.add(project.id, "мито", ALPHA, text, ts=f"{day}T10:00:00+00:00")
    return project


def test_weeks_are_grouped_by_iso_week_and_the_current_one_is_skipped(
    repositories: Repositories,
) -> None:
    project = _seed(repositories)

    pending = weeks_awaiting_compaction(repositories, project, now=NOW)

    assert [week.week.start for week in pending] == ["2026-08-03", "2026-08-10"]
    assert all(week.week.start != "2026-08-17" for week in pending)


def test_week_boundaries_are_monday_to_sunday() -> None:
    week = week_of("2026-08-19T10:00:00+00:00")

    assert week.start == "2026-08-17"
    assert week.end == "2026-08-23"


async def test_compaction_writes_one_frozen_compact_per_week(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)

    written = await compact_pending_weeks(repositories, registry, project, ALPHA, now=NOW)

    assert [compact.period_start for compact in written] == ["2026-08-03", "2026-08-10"]
    assert all(compact.frozen for compact in written)
    assert written[0].msg_id_from < written[0].msg_id_to


async def test_compaction_is_not_repeated_for_a_week_already_compacted(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)
    await compact_pending_weeks(repositories, registry, project, ALPHA, now=NOW)

    again = await compact_pending_weeks(repositories, registry, project, ALPHA, now=NOW)

    assert again == []
    assert len(repositories.compacts.for_project(project.id)) == 2


async def test_a_frozen_compact_cannot_be_rewritten(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)
    written = await compact_pending_weeks(repositories, registry, project, ALPHA, now=NOW)
    compact = written[0]

    with pytest.raises(sqlite3.IntegrityError), repositories.messages.database.transaction() as c:
        c.execute("UPDATE compacts SET body = 'rewritten' WHERE id = ?", (compact.id,))

    stored = repositories.compacts.for_project(project.id)[0]
    assert stored.body == compact.body


async def test_archived_projects_are_skipped_by_compaction(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)
    archive_current(repositories, ALPHA)
    archived = repositories.projects.get(project.id)
    assert archived is not None

    written = await compact_pending_weeks(repositories, registry, archived, ALPHA, now=NOW)

    assert written == []


def test_compact_prompt_asks_for_decisions_and_forks_not_a_retelling(
    repositories: Repositories,
) -> None:
    project = _seed(repositories)
    messages = repositories.messages.raw_log(project.id)

    prompt, pin = build_compact_prompt(project, "2026-08-03", "2026-08-09", messages, {}, {})

    assert "Решения" in prompt
    assert "Развилки" in prompt
    assert "Отброшено" in prompt
    assert "not a retelling" in prompt
    assert "frozen once written" in prompt
    assert pin.msg_id_to == messages[-1].id
