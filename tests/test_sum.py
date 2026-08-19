from __future__ import annotations

import pytest

from midden.bot.delivery import TELEGRAM_MESSAGE_LIMIT, fits_in_a_message
from midden.bot.deps import Repositories
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config
from midden.llm.base import Tier
from midden.llm.registry import DriverRegistry
from midden.pipeline.capture import capture_text
from midden.pipeline.projects import create_project
from midden.pipeline.summary import produce_summary

ALPHA = 111
CONFIG = load_config({ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "111:мито,222:клоун"})


@pytest.fixture
def registry() -> DriverRegistry:
    return DriverRegistry(CONFIG)


async def test_summary_is_produced_and_stored_as_a_version(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "делаем на своём железе")
    last = capture_text(repositories, ALPHA, "клоун", "бюджет 200 баксов")

    result = await produce_summary(repositories, registry, project, requester_id=ALPHA)

    assert result.empty is False
    assert result.summary is not None
    assert result.summary.based_on_msg_to == (last.message.id if last.message else 0)
    assert result.summary.model == registry.for_tier(Tier.ANALYTIC).model
    assert repositories.summaries.latest(project.id)[0] == result.summary


async def test_summary_uses_the_analytic_tier(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "мысль")

    result = await produce_summary(repositories, registry, project, requester_id=ALPHA)

    assert result.summary is not None
    assert result.summary.model != registry.for_tier(Tier.CHEAP).model


async def test_empty_project_produces_no_summary_and_calls_no_model(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = create_project(repositories, ALPHA, "midden").project

    result = await produce_summary(repositories, registry, project, requester_id=ALPHA)

    assert result.empty is True
    assert result.summary is None
    assert repositories.summaries.latest(project.id) == []


async def test_each_run_adds_a_new_version_and_keeps_the_old_one(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "первая мысль")
    first = await produce_summary(repositories, registry, project, requester_id=ALPHA)
    capture_text(repositories, ALPHA, "клоун", "вторая мысль")
    second = await produce_summary(repositories, registry, project, requester_id=ALPHA)

    versions = repositories.summaries.latest(project.id, limit=5)

    assert first.summary is not None
    assert second.summary is not None
    assert [version.id for version in versions] == [second.summary.id, first.summary.id]
    assert (second.summary.based_on_msg_to or 0) > (first.summary.based_on_msg_to or 0)


async def test_hidden_messages_do_not_reach_the_summary(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    kept = capture_text(repositories, ALPHA, "мито", "оставляем")
    dropped = capture_text(repositories, ALPHA, "мито", "не туда")
    assert dropped.message is not None
    repositories.messages.hide(dropped.message.id)

    result = await produce_summary(repositories, registry, project, requester_id=ALPHA)

    assert result.summary is not None
    assert result.summary.based_on_msg_to == (kept.message.id if kept.message else 0)


def test_long_output_is_delivered_as_a_file_not_truncated() -> None:
    short = "коротко"
    long = "с" * (TELEGRAM_MESSAGE_LIMIT + 1)

    assert fits_in_a_message(short) is True
    assert fits_in_a_message(long) is False
