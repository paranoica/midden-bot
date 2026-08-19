from __future__ import annotations

from pathlib import Path

import pytest

from midden.bot.delivery import TELEGRAM_MESSAGE_LIMIT
from midden.bot.deps import Repositories
from midden.bot.paste import parse_arguments, parse_caption
from midden.config import (
    ENV_AUTHORS,
    ENV_BOT_TOKEN,
    ENV_FIXTURES_DIR,
    ENV_LLM_DRIVER,
    ENV_MANUAL_MODEL,
    ENV_PROMPTS_DIR,
    Config,
    load_config,
)
from midden.llm.fixtures import FixtureStore
from midden.llm.manual import ManualPending
from midden.llm.registry import DriverRegistry
from midden.pipeline.capture import capture_text
from midden.pipeline.projects import create_project
from midden.pipeline.summary import produce_summary

ALPHA = 111


@pytest.fixture
def manual_config(tmp_path: Path) -> Config:
    return load_config(
        {
            ENV_BOT_TOKEN: "1:token",
            ENV_AUTHORS: "111:мито",
            ENV_LLM_DRIVER: "manual",
            ENV_PROMPTS_DIR: str(tmp_path / "prompts"),
            ENV_FIXTURES_DIR: str(tmp_path / "fixtures"),
            ENV_MANUAL_MODEL: "sonnet-class",
        }
    )


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("7 готовый ответ", (7, "готовый ответ")),
        ("12   ответ с пробелами  ", (12, "ответ с пробелами")),
        ("3 многострочный\nответ", (3, "многострочный\nответ")),
    ],
)
def test_arguments_are_parsed(raw: str, expected: tuple[int, str]) -> None:
    assert parse_arguments(raw) == expected


@pytest.mark.parametrize("raw", ["", "7", "не-число ответ", "   "])
def test_malformed_arguments_are_refused(raw: str) -> None:
    assert parse_arguments(raw) is None


async def test_accepting_an_answer_records_a_fixture_and_marks_it_answered(
    repositories: Repositories, manual_config: Config
) -> None:
    registry = DriverRegistry(manual_config, repositories.manual)
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "мысль")
    with pytest.raises(ManualPending) as raised:
        await produce_summary(repositories, registry, project, requester_id=ALPHA)
    request = raised.value.request

    answered = repositories.manual.answer(request.seq, "живой ответ", manual_config.manual_model)
    assert answered is not None
    FixtureStore(manual_config.fixtures_dir).record(
        answered.prompt, manual_config.manual_model, "живой ответ"
    )

    stored = FixtureStore(manual_config.fixtures_dir).get(request.prompt, "sonnet-class")
    assert stored is not None
    assert stored.response == "живой ответ"
    assert answered.status == "answered"
    assert answered.model == "sonnet-class"


async def test_answering_twice_is_refused(
    repositories: Repositories, manual_config: Config
) -> None:
    registry = DriverRegistry(manual_config, repositories.manual)
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "мысль")
    with pytest.raises(ManualPending) as raised:
        await produce_summary(repositories, registry, project, requester_id=ALPHA)
    seq = raised.value.request.seq

    first = repositories.manual.answer(seq, "первый ответ", "sonnet-class")
    second = repositories.manual.answer(seq, "перезапись", "sonnet-class")

    assert first is not None
    assert second is None
    stored = repositories.manual.get(seq)
    assert stored is not None
    assert stored.response == "первый ответ"


def test_answering_an_unknown_sequence_number_is_refused(repositories: Repositories) -> None:
    assert repositories.manual.answer(999, "ответ", "sonnet-class") is None


@pytest.mark.parametrize(
    "caption,expected",
    [
        ("/paste 7", 7),
        ("  /paste   12  ", 12),
        ("/paste@midden_idea_bot 3", 3),
        ("/paste", None),
        ("/paste abc", None),
        ("/paste 7 и ещё текст", None),
        ("просто подпись", None),
    ],
)
def test_document_caption_is_parsed(caption: str, expected: int | None) -> None:
    assert parse_caption(caption) == expected


def test_a_long_answer_would_not_fit_a_telegram_message() -> None:
    long_answer = "секция\n" * 900

    assert len(long_answer) > TELEGRAM_MESSAGE_LIMIT
    assert parse_arguments(f"1 {long_answer}") is not None
