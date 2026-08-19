from __future__ import annotations

from datetime import UTC, datetime

import pytest

from midden.bot.deps import Repositories
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config
from midden.db.repositories import Project
from midden.llm.base import PromptKind
from midden.llm.prompt_meta import kind_of
from midden.llm.registry import DriverRegistry
from midden.pipeline.gaps import find_gaps
from midden.pipeline.projects import create_project
from midden.prompts.gaps import NOTHING_FOUND, build_gaps_prompt

ALPHA = 111
CONFIG = load_config({ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "111:мито,222:клоун"})
NOW = datetime(2026, 8, 19, tzinfo=UTC)


@pytest.fixture
def registry() -> DriverRegistry:
    return DriverRegistry(CONFIG)


def _seed(repositories: Repositories) -> Project:
    project = create_project(repositories, ALPHA, "midden").project
    for day, author, text in [
        ("2026-08-03", "мито", "крутим на своём железе"),
        ("2026-08-05", "клоун", "бюджет 200 баксов в месяц на облако"),
        ("2026-08-18", "мито", "хвост недели"),
    ]:
        repositories.messages.add(project.id, author, ALPHA, text, ts=f"{day}T10:00:00+00:00")
    return project


def test_gaps_prompt_demands_quotes_and_forbids_inventing(repositories: Repositories) -> None:
    project = _seed(repositories)
    messages = repositories.messages.raw_log(project.id)

    prompt, _ = build_gaps_prompt(project, [], messages, {}, {})

    assert kind_of(prompt) is PromptKind.GAPS
    assert "Quote BOTH sides verbatim" in prompt
    assert "Do not manufacture a" in prompt
    assert NOTHING_FOUND in prompt


def test_gaps_prompt_asks_only_for_contradictions_holes_and_assumptions(
    repositories: Repositories,
) -> None:
    project = _seed(repositories)
    messages = repositories.messages.raw_log(project.id)

    prompt, _ = build_gaps_prompt(project, [], messages, {}, {})

    assert "Противоречия" in prompt
    assert "Дыры" in prompt
    assert "Невысказанные допущения" in prompt
    assert "no summary" in prompt


async def test_gaps_reuses_the_two_tier_input_rather_than_the_whole_log(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)

    result = await find_gaps(repositories, registry, project, ALPHA, now=NOW)

    assert result.empty is False
    assert repositories.compacts.for_project(project.id) != []


async def test_gaps_on_an_empty_project_calls_no_model(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = create_project(repositories, ALPHA, "пустой").project

    result = await find_gaps(repositories, registry, project, ALPHA, now=NOW)

    assert result.empty is True
    assert result.body is None


async def test_gaps_pins_its_input(repositories: Repositories) -> None:
    project = _seed(repositories)
    messages = repositories.messages.raw_log(project.id)

    _, pin = build_gaps_prompt(project, [], messages, {}, {}, compact_ids=[4])

    assert pin.msg_id_to == messages[-1].id
    assert pin.compact_ids == (4,)
