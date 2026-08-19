from __future__ import annotations

from datetime import UTC, datetime

import pytest

from midden.bot.deps import Repositories
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config
from midden.db.repositories import Project
from midden.llm.base import PromptKind
from midden.llm.prompt_meta import kind_of
from midden.llm.registry import DriverRegistry
from midden.pipeline.projects import create_project
from midden.pipeline.views import produce_view
from midden.prompts.views import EMPTY_MARKER, View, build_view_prompt

ALPHA = 111
CONFIG = load_config({ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "111:мито"})
NOW = datetime(2026, 8, 19, tzinfo=UTC)


@pytest.fixture
def registry() -> DriverRegistry:
    return DriverRegistry(CONFIG)


def _seed(repositories: Repositories) -> Project:
    project = create_project(repositories, ALPHA, "midden").project
    for day, text in [
        ("2026-08-03", "нужен человек в продажи"),
        ("2026-08-05", "непонятно где хостимся"),
        ("2026-08-18", "хвост"),
    ]:
        repositories.messages.add(project.id, "мито", ALPHA, text, ts=f"{day}T10:00:00+00:00")
    return project


def test_questions_view_asks_who_raised_each_and_forbids_invention(
    repositories: Repositories,
) -> None:
    project = _seed(repositories)
    messages = repositories.messages.raw_log(project.id)

    prompt, _ = build_view_prompt(View.QUESTIONS, project, [], messages, {}, {})

    assert kind_of(prompt) is PromptKind.VIEW
    assert "name who raised it and when" in prompt
    assert "Add nothing" in prompt


def test_team_view_derives_roles_from_the_described_scope(repositories: Repositories) -> None:
    project = _seed(repositories)
    messages = repositories.messages.raw_log(project.id)

    prompt, _ = build_view_prompt(View.TEAM, project, [], messages, {}, {})

    assert "roles the work implies" in prompt
    assert "do not pad with roles a generic startup would list" in prompt


def test_pitch_view_names_its_five_parts_and_refuses_to_invent(
    repositories: Repositories,
) -> None:
    project = _seed(repositories)
    messages = repositories.messages.raw_log(project.id)

    prompt, _ = build_view_prompt(View.PITCH, project, [], messages, {}, {})

    for part in ("Суть", "Проблема и для кого", "Решение", "Деньги", "Что ещё открыто"):
        assert part in prompt
    assert "Never invent a number" in prompt
    assert EMPTY_MARKER in prompt


async def test_views_reuse_the_two_tier_input(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)

    result = await produce_view(repositories, registry, project, View.QUESTIONS, ALPHA, now=NOW)

    assert result.empty is False
    assert repositories.compacts.for_project(project.id) != []


async def test_views_on_an_empty_project_call_no_model(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = create_project(repositories, ALPHA, "пустой").project

    result = await produce_view(repositories, registry, project, View.PITCH, ALPHA, now=NOW)

    assert result.empty is True
    assert result.body is None


def test_views_carry_the_project_lexicon(repositories: Repositories) -> None:
    project = _seed(repositories)
    message = repositories.messages.raw_log(project.id)[0]
    repositories.terms.add(
        project.id, "прослойка", "промежуточный слой между складом и отчётом", message.id
    )

    prompt, _ = build_view_prompt(
        View.TEAM,
        project,
        [],
        repositories.messages.raw_log(project.id),
        {},
        repositories.terms.lexicon(project.id),
    )

    assert "прослойка: промежуточный слой" in prompt


async def test_fake_driver_answers_each_view_in_its_own_shape(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = _seed(repositories)

    questions = await produce_view(repositories, registry, project, View.QUESTIONS, ALPHA, now=NOW)
    team = await produce_view(repositories, registry, project, View.TEAM, ALPHA, now=NOW)
    pitch = await produce_view(repositories, registry, project, View.PITCH, ALPHA, now=NOW)

    assert questions.body is not None and "Открытые вопросы" in questions.body
    assert team.body is not None and "Кого не хватает" in team.body
    assert pitch.body is not None and "Что ещё открыто" in pitch.body
    assert "Противоречия и нестыковки" not in (questions.body + team.body + pitch.body)
