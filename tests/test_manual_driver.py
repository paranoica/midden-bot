from __future__ import annotations

from pathlib import Path

import pytest

from midden.bot.deps import Repositories
from midden.config import (
    ENV_AUTHORS,
    ENV_BOT_TOKEN,
    ENV_FIXTURES_DIR,
    ENV_LLM_DRIVER,
    ENV_PROMPTS_DIR,
    Config,
    load_config,
)
from midden.llm.base import Tier
from midden.llm.manual import ManualPending, prompt_filename
from midden.llm.registry import DriverRegistry
from midden.pipeline.capture import capture_text
from midden.pipeline.projects import create_project
from midden.pipeline.rerun import rerun
from midden.pipeline.summary import produce_summary

ALPHA = 111
BETA = 222


@pytest.fixture
def manual_config(tmp_path: Path) -> Config:
    return load_config(
        {
            ENV_BOT_TOKEN: "1:token",
            ENV_AUTHORS: "111:мито,222:клоун",
            ENV_LLM_DRIVER: "manual",
            ENV_PROMPTS_DIR: str(tmp_path / "prompts"),
            ENV_FIXTURES_DIR: str(tmp_path / "fixtures"),
        }
    )


@pytest.fixture
def manual_registry(manual_config: Config, repositories: Repositories) -> DriverRegistry:
    return DriverRegistry(manual_config, repositories.manual)


async def test_first_request_writes_the_prompt_to_disk_and_raises_pending(
    repositories: Repositories, manual_registry: DriverRegistry, manual_config: Config
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "делаем на своём железе")

    with pytest.raises(ManualPending) as raised:
        await produce_summary(repositories, manual_registry, project, requester_id=ALPHA)

    pending = raised.value
    assert pending.path == manual_config.prompts_dir / prompt_filename(pending.request.seq)
    assert pending.path.read_text(encoding="utf-8") == pending.request.prompt
    assert pending.request.requester_id == ALPHA
    assert pending.request.status == "pending"


async def test_pending_request_records_the_input_pin(
    repositories: Repositories, manual_registry: DriverRegistry
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    last = capture_text(repositories, ALPHA, "мито", "мысль")

    with pytest.raises(ManualPending) as raised:
        await produce_summary(repositories, manual_registry, project, requester_id=ALPHA)

    assert last.message is not None
    assert raised.value.request.pin_msg_id_to == last.message.id


async def test_repeating_the_same_command_reuses_the_same_pending_request(
    repositories: Repositories, manual_registry: DriverRegistry
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "мысль")

    with pytest.raises(ManualPending) as first:
        await produce_summary(repositories, manual_registry, project, requester_id=ALPHA)
    with pytest.raises(ManualPending) as second:
        await produce_summary(repositories, manual_registry, project, requester_id=ALPHA)

    assert first.value.request.seq == second.value.request.seq


async def test_answered_prompt_is_returned_from_storage_on_rerun(
    repositories: Repositories, manual_registry: DriverRegistry
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "мысль")
    with pytest.raises(ManualPending) as raised:
        await produce_summary(repositories, manual_registry, project, requester_id=ALPHA)
    request = raised.value.request
    repositories.manual.answer(request.seq, "## 1. Суть\nживой ответ модели", "sonnet-class")

    answered = repositories.manual.get(request.seq)
    assert answered is not None
    result = await rerun(repositories, manual_registry, answered)

    assert result.body == "## 1. Суть\nживой ответ модели"
    assert result.requester_id == ALPHA


async def test_rerun_is_byte_identical_even_if_the_project_grew_meanwhile(
    repositories: Repositories, manual_registry: DriverRegistry
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "первая мысль")
    with pytest.raises(ManualPending) as raised:
        await produce_summary(repositories, manual_registry, project, requester_id=ALPHA)
    request = raised.value.request
    repositories.manual.answer(request.seq, "ответ", "sonnet-class")

    capture_text(repositories, BETA, "клоун", "мысль, пришедшая пока ждали ответа")
    answered = repositories.manual.get(request.seq)
    assert answered is not None
    result = await rerun(repositories, manual_registry, answered)

    assert result.body == "ответ"


async def test_result_goes_to_whoever_asked_not_to_the_operator(
    repositories: Repositories, manual_registry: DriverRegistry
) -> None:
    project = create_project(repositories, BETA, "midden").project
    capture_text(repositories, BETA, "клоун", "мысль")
    with pytest.raises(ManualPending) as raised:
        await produce_summary(repositories, manual_registry, project, requester_id=BETA)
    request = raised.value.request
    repositories.manual.answer(request.seq, "ответ", "sonnet-class")

    answered = repositories.manual.get(request.seq)
    assert answered is not None
    result = await rerun(repositories, manual_registry, answered)

    assert result.requester_id == BETA


async def test_manual_driver_needs_a_call_context(manual_registry: DriverRegistry) -> None:
    with pytest.raises(Exception, match="call context"):
        manual_registry.for_tier(Tier.ANALYTIC)


async def test_pending_request_survives_a_restart(
    repositories: Repositories, manual_registry: DriverRegistry, manual_config: Config
) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "мысль")
    with pytest.raises(ManualPending) as raised:
        await produce_summary(repositories, manual_registry, project, requester_id=ALPHA)
    seq = raised.value.request.seq

    restarted = DriverRegistry(manual_config, repositories.manual)
    restored = repositories.manual.get(seq)

    assert restored is not None
    assert restored.status == "pending"
    assert restarted.config.driver.value == "manual"
