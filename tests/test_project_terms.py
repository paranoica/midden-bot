from __future__ import annotations

from datetime import UTC, datetime

import pytest

from midden.bot.deps import Repositories
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config
from midden.db.repositories import Project
from midden.llm.registry import DriverRegistry
from midden.pipeline.compaction import compact_pending_weeks
from midden.pipeline.projects import create_project
from midden.pipeline.terms import compacts_awaiting_terms, extract_pending_terms
from midden.prompts.terms import NONE_FOUND, SEPARATOR, build_terms_prompt, parse_terms

ALPHA = 111
CONFIG = load_config({ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "111:мито"})
NOW = datetime(2026, 8, 19, tzinfo=UTC)


@pytest.fixture
def registry() -> DriverRegistry:
    return DriverRegistry(CONFIG)


async def _seed_with_compacts(repositories: Repositories, registry: DriverRegistry) -> Project:
    project = create_project(repositories, ALPHA, "midden").project
    for day, text in [
        ("2026-08-03", "та самая прослойка опять течёт"),
        ("2026-08-11", "второй контур надо переделать"),
    ]:
        repositories.messages.add(project.id, "мито", ALPHA, text, ts=f"{day}T10:00:00+00:00")
    await compact_pending_weeks(repositories, registry, project, ALPHA, now=NOW)
    return project


def test_terms_are_parsed_from_the_agreed_line_format() -> None:
    answer = (
        f"прослойка{SEPARATOR}слой между складом и отчётом\n"
        f"- второй контур{SEPARATOR}резервный поток"
    )

    parsed = parse_terms(answer)

    assert parsed == {
        "прослойка": "слой между складом и отчётом",
        "второй контур": "резервный поток",
    }


def test_an_empty_answer_yields_no_terms() -> None:
    assert parse_terms(NONE_FOUND) == {}
    assert parse_terms("что-то без разделителя") == {}


def test_prompt_lists_already_known_terms_so_they_are_not_repeated(
    repositories: Repositories,
) -> None:
    project = create_project(repositories, ALPHA, "midden").project

    prompt = build_terms_prompt(project, "тело компакта", {"прослойка": "слой"})

    assert "do not repeat: прослойка" in prompt
    assert "one term per line" in prompt


async def test_extraction_runs_for_compacts_that_have_none_yet(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = await _seed_with_compacts(repositories, registry)

    assert len(compacts_awaiting_terms(repositories, project)) == 2

    result = await extract_pending_terms(repositories, registry, project, ALPHA)

    assert result.compacts_processed == 2
    assert compacts_awaiting_terms(repositories, project) == []


async def test_extraction_is_not_repeated_for_an_already_processed_compact(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = await _seed_with_compacts(repositories, registry)
    await extract_pending_terms(repositories, registry, project, ALPHA)

    again = await extract_pending_terms(repositories, registry, project, ALPHA)

    assert again.compacts_processed == 0


async def test_a_term_is_not_duplicated_and_keeps_its_first_sighting(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = await _seed_with_compacts(repositories, registry)
    await extract_pending_terms(repositories, registry, project, ALPHA)
    first = repositories.terms.for_project(project.id)

    repositories.terms.add(project.id, first[0].term, "переписанное значение", 999)
    stored = repositories.terms.for_project(project.id)

    assert len(stored) == len(first)
    assert stored[0].first_seen_msg_id == first[0].first_seen_msg_id
    assert stored[0].meaning == "переписанное значение"


async def test_extraction_uses_the_cheap_tier(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = await _seed_with_compacts(repositories, registry)

    await extract_pending_terms(repositories, registry, project, ALPHA)

    extracted = repositories.terms.extracted_compacts(project.id)
    assert extracted
    with repositories.messages.database.connect() as connection:
        models = connection.execute("SELECT DISTINCT model FROM term_extractions").fetchall()
    assert {str(row["model"]) for row in models} == {"fake:cheap"}


async def test_extracted_terms_reach_the_project_lexicon(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    project = await _seed_with_compacts(repositories, registry)

    await extract_pending_terms(repositories, registry, project, ALPHA)

    assert repositories.terms.lexicon(project.id) != {}


async def test_summary_prompt_carries_terms_extracted_from_earlier_weeks(
    repositories: Repositories, registry: DriverRegistry
) -> None:
    from midden.pipeline.summary import produce_summary
    from midden.prompts.summary import build_summary_prompt

    project = await _seed_with_compacts(repositories, registry)
    await produce_summary(repositories, registry, project, ALPHA, now=NOW)

    lexicon = repositories.terms.lexicon(project.id)
    prompt, _ = build_summary_prompt(project, [], [], {}, lexicon)

    assert lexicon != {}
    assert next(iter(lexicon)) in prompt
