from __future__ import annotations

import pytest

from midden.bot.deps import Repositories
from midden.bot.research import parse_fact
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config
from midden.llm.registry import DriverRegistry
from midden.pipeline.capture import capture_text
from midden.pipeline.projects import create_project
from midden.prompts.research import NO_RESEARCH, research_block
from midden.prompts.summary import build_summary_prompt
from midden.research.base import NullResearcher, Researcher

ALPHA = 111
CONFIG = load_config({ENV_BOT_TOKEN: "1:t", ENV_AUTHORS: "111:mito"})


@pytest.mark.parametrize(
    "raw",
    [
        "нет разделителей",
        "https://example.invalid/x | только заголовок",
        "не-ссылка | заголовок | текст",
        "ftp://example.invalid/x | заголовок | текст",
        " | заголовок | текст",
        "https://example.invalid/x |  | текст",
        "https://example.invalid/x | заголовок |  ",
    ],
)
def test_a_fact_without_a_usable_source_is_refused(raw: str) -> None:
    assert parse_fact(raw) is None


def test_a_well_formed_fact_is_parsed() -> None:
    parsed = parse_fact("https://example.invalid/rules | Требования к монтажу | Нужен допуск")

    assert parsed == ("https://example.invalid/rules", "Требования к монтажу", "Нужен допуск")


async def test_the_default_researcher_looks_nothing_up() -> None:
    researcher = NullResearcher()

    assert isinstance(researcher, Researcher)
    assert await researcher.search("что угодно") == []
    assert researcher.source == "none"


def test_without_findings_the_prompt_says_so() -> None:
    assert NO_RESEARCH in research_block([])


def test_findings_reach_the_prompt_fenced_and_labelled(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "mito", "берём электрика")
    repositories.research.add(
        project.id,
        "требования к монтажу",
        "Правила для самодельной автоматики",
        "https://example.invalid/rules",
        "Нужен допуск и акт скрытых работ.",
        "человек",
        ALPHA,
    )
    findings = repositories.research.for_project(project.id)

    prompt, pin = build_summary_prompt(
        project, [], repositories.messages.raw_log(project.id), {}, {}, findings=findings
    )

    assert "EXTERNAL MATERIAL — NOT SAID BY THE GROUP" in prompt
    assert "It is unverified" in prompt
    assert "https://example.invalid/rules" in prompt
    assert "Never cite anything from here without its source" in prompt
    assert pin.research_id_to == findings[-1].id


def test_the_research_pin_makes_a_rebuild_byte_identical(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "mito", "мысль")
    repositories.research.add(
        project.id, "q", "Первый", "https://example.invalid/1", "текст", "человек", ALPHA
    )
    pinned = repositories.research.for_project(project.id)
    messages = repositories.messages.raw_log(project.id)

    first, pin = build_summary_prompt(project, [], messages, {}, {}, findings=pinned)

    repositories.research.add(
        project.id, "q", "Второй", "https://example.invalid/2", "текст", "человек", ALPHA
    )
    replayed = repositories.research.for_project(project.id, up_to_id=pin.research_id_to)
    rebuilt, rebuilt_pin = build_summary_prompt(project, [], messages, {}, {}, findings=replayed)

    assert rebuilt == first
    assert rebuilt_pin == pin
    assert "Второй" not in rebuilt


async def test_a_summary_run_carries_the_findings(repositories: Repositories) -> None:
    from midden.pipeline.summary import produce_summary

    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "mito", "мысль")
    repositories.research.add(
        project.id, "q", "Внешнее", "https://example.invalid/x", "текст", "человек", ALPHA
    )

    result = await produce_summary(repositories, DriverRegistry(CONFIG), project, ALPHA)

    assert result.summary is not None
