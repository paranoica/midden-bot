from __future__ import annotations

from datetime import UTC, datetime

import pytest

from midden.bot.deps import Repositories
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config
from midden.db.repositories import Project
from midden.llm.registry import DriverRegistry
from midden.pipeline.projects import create_project
from midden.pipeline.summary import produce_summary

ALPHA = 111
CONFIG = load_config({ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "111:мито"})
NOW = datetime(2026, 8, 19, tzinfo=UTC)


@pytest.fixture
def registry() -> DriverRegistry:
    return DriverRegistry(CONFIG)


def _seed(repositories: Repositories) -> Project:
    project = create_project(repositories, ALPHA, "midden").project
    for day, text in [
        ("2026-08-03", "старая неделя"),
        ("2026-08-11", "прошлая неделя"),
        ("2026-08-18", "хвост этой недели"),
    ]:
        repositories.messages.add(project.id, "мито", ALPHA, text, ts=f"{day}T10:00:00+00:00")
    return project


async def test_summary_compacts_complete_weeks_first_oldest_first(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)

    result = await produce_summary(repositories, registry, project, ALPHA, now=NOW)

    compacts = repositories.compacts.for_project(project.id)
    assert result.compacted_weeks == 2
    assert [compact.period_start for compact in compacts] == ["2026-08-03", "2026-08-10"]


async def test_summary_input_is_compacts_plus_only_the_uncompacted_tail(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)

    result = await produce_summary(repositories, registry, project, ALPHA, now=NOW)

    assert result.summary is not None
    compacts = repositories.compacts.for_project(project.id)
    assert result.summary.based_on_compacts == f"[{compacts[0].id}, {compacts[1].id}]".replace(
        ", ", ","
    )


async def test_second_summary_reuses_frozen_compacts_and_adds_none(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)
    await produce_summary(repositories, registry, project, ALPHA, now=NOW)

    second = await produce_summary(repositories, registry, project, ALPHA, now=NOW)

    assert second.compacted_weeks == 0
    assert len(repositories.compacts.for_project(project.id)) == 2


async def test_a_project_never_summarised_is_never_compacted(
    repositories: Repositories,
) -> None:
    project = _seed(repositories)

    assert repositories.compacts.for_project(project.id) == []


async def test_summary_records_which_compacts_it_was_based_on(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)

    result = await produce_summary(repositories, registry, project, ALPHA, now=NOW)

    assert result.summary is not None
    compact_ids = [compact.id for compact in repositories.compacts.for_project(project.id)]
    assert str(compact_ids[0]) in result.summary.based_on_compacts


async def test_messages_inside_compacted_weeks_are_not_sent_twice(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)

    await produce_summary(repositories, registry, project, ALPHA, now=NOW)

    covered = repositories.compacts.highest_covered_message(project.id)
    tail = repositories.messages.raw_log(project.id, after_id=covered)
    assert [message.text for message in tail] == ["хвост этой недели"]


async def test_progress_is_reported_for_every_week_being_compacted(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)
    seen: list[tuple[int, int]] = []

    async def on_week(done: int, total: int) -> None:
        seen.append((done, total))

    await produce_summary(repositories, registry, project, ALPHA, now=NOW, on_week=on_week)

    assert seen != []
    assert seen == [(index, len(seen)) for index in range(1, len(seen) + 1)]
