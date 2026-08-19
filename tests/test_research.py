from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from midden.bot.deps import Repositories
from midden.bot.research import parse_fact
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config
from midden.db.repositories import Project
from midden.llm.registry import DriverRegistry
from midden.pipeline.capture import capture_text
from midden.pipeline.projects import create_project
from midden.pipeline.summary import produce_summary
from midden.prompts.research import NO_RESEARCH, research_block
from midden.prompts.summary import build_summary_prompt
from midden.research.base import Finding, NullResearcher, Researcher
from midden.research.provider import ProviderResearcher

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


class ScriptedResearcher:
    def __init__(self, findings: dict[str, list[Finding]]) -> None:
        self.findings = findings
        self.asked: list[str] = []

    @property
    def source(self) -> str:
        return "web:test"

    async def search(self, query: str) -> list[Finding]:
        self.asked.append(query)
        return self.findings.get(query, [])


def seeded(repositories: Repositories) -> Project:
    project = create_project(repositories, ALPHA, "проверка").project
    for text in ("аренда стоит копейки", "распознавание берём готовое"):
        capture_text(repositories, ALPHA, "мито", text)
    return project


async def test_a_summary_without_a_researcher_looks_nothing_up(
    repositories: Repositories,
) -> None:
    project = seeded(repositories)
    registry = DriverRegistry(CONFIG)

    result = await produce_summary(repositories, registry, project, ALPHA)

    assert result.summary is not None
    assert repositories.research.for_project(project.id) == []
    assert "Источники" not in result.summary.body


async def test_the_summary_ends_with_the_sources_it_actually_used(
    repositories: Repositories,
) -> None:
    project = seeded(repositories)
    registry = DriverRegistry(CONFIG)
    finding = Finding(
        query="аренда vps цена",
        title="Hetzner Cloud",
        url="https://www.hetzner.com/cloud",
        snippet="самый дешёвый тариф стоит 3.79 евро в месяц",
        source="web:test",
    )
    researcher = ScriptedResearcher({"аренда vps цена": [finding]})

    with patch("midden.pipeline.investigate.parse_queries", return_value=["аренда vps цена"]):
        result = await produce_summary(
            repositories, registry, project, ALPHA, researcher=researcher
        )

    assert result.summary is not None
    body = result.summary.body
    assert "Источники" in body
    assert "https://www.hetzner.com/cloud" in body
    assert "самый дешёвый тариф стоит 3.79 евро в месяц" in body
    assert "получено" in body


async def test_research_never_runs_again_when_a_prompt_is_rebuilt_from_its_pin(
    repositories: Repositories,
) -> None:
    project = seeded(repositories)
    registry = DriverRegistry(CONFIG)
    researcher = ScriptedResearcher({})

    with patch("midden.pipeline.investigate.parse_queries", return_value=["что-нибудь"]):
        await produce_summary(
            repositories, registry, project, ALPHA, researcher=researcher, research_up_to_id=7
        )

    assert researcher.asked == []


async def test_the_same_question_is_not_asked_twice(repositories: Repositories) -> None:
    project = seeded(repositories)
    registry = DriverRegistry(CONFIG)
    researcher = ScriptedResearcher({"аренда vps цена": []})
    repositories.research.add(
        project_id=project.id,
        query="аренда vps цена",
        title="уже приносили",
        url="https://example.test/a",
        snippet="старый факт",
        source="human",
        added_by=ALPHA,
    )

    with patch("midden.pipeline.investigate.parse_queries", return_value=["аренда vps цена"]):
        await produce_summary(repositories, registry, project, ALPHA, researcher=researcher)

    assert researcher.asked == []


def test_a_claim_pointing_at_a_page_that_was_never_opened_is_dropped() -> None:
    payload = json.dumps(
        {
            "content": [
                {
                    "type": "web_search_tool_result",
                    "content": [
                        {
                            "type": "web_search_result",
                            "title": "Hetzner Cloud",
                            "url": "https://www.hetzner.com/cloud",
                        }
                    ],
                },
                {
                    "type": "text",
                    "text": (
                        "самый дешёвый тариф 3.79 евро | https://www.hetzner.com/cloud\n"
                        "выдуманный факт | https://invented.test/page"
                    ),
                },
            ]
        }
    )
    researcher = ProviderResearcher("model", "key-placeholder", "https://api.example.test")

    findings = researcher._findings("аренда vps цена", payload)

    assert [finding.url for finding in findings] == ["https://www.hetzner.com/cloud"]
    assert findings[0].title == "Hetzner Cloud"


async def test_a_rerun_with_no_findings_at_pin_time_still_refuses_to_search(
    repositories: Repositories,
) -> None:
    project = seeded(repositories)
    registry = DriverRegistry(CONFIG)
    researcher = ScriptedResearcher({})

    with patch("midden.pipeline.investigate.parse_queries", return_value=["что-нибудь"]):
        await produce_summary(
            repositories, registry, project, ALPHA, researcher=researcher, research_up_to_id=0
        )

    assert researcher.asked == []
    assert repositories.research.for_project(project.id, up_to_id=0) == []
