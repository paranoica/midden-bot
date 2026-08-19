from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from midden.bot.deps import Repositories
from midden.config import ENV_AUTHORS, ENV_BOT_TOKEN, load_config
from midden.db.repositories import Project
from midden.llm.registry import DriverRegistry
from midden.pipeline.diff import diff_latest
from midden.pipeline.export import export_project
from midden.pipeline.gaps import find_gaps
from midden.pipeline.projects import create_project
from midden.pipeline.summary import produce_summary
from midden.pipeline.views import produce_view
from midden.prompts.views import View
from tools.gen_corpus import AUTHORS

CORPUS = Path(__file__).resolve().parent / "fixtures" / "corpus" / "corpus.json"
CONFIG = load_config({ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "1:alpha,2:beta,3:gamma"})
NOW = datetime(2026, 6, 15, tzinfo=UTC)
ALPHA = 1


@pytest.fixture
def registry() -> DriverRegistry:
    return DriverRegistry(CONFIG)


@pytest.fixture
def loaded_project(repositories: Repositories) -> Project:
    project = create_project(repositories, ALPHA, "склад по фоткам").project
    author_ids = {name: index for index, name in enumerate(AUTHORS, start=1)}
    for entry in json.loads(CORPUS.read_text(encoding="utf-8")):
        repositories.messages.add(
            project_id=project.id,
            author=entry["author"],
            author_id=author_ids[entry["author"]],
            text=entry["text"],
            ts=entry["ts"],
        )
    return project


async def test_three_months_of_log_compacts_into_weekly_digests(
    repositories: Repositories, registry: DriverRegistry, loaded_project: Project
) -> None:
    result = await produce_summary(repositories, registry, loaded_project, ALPHA, now=NOW)

    compacts = repositories.compacts.for_project(loaded_project.id)
    assert result.summary is not None
    assert 10 <= len(compacts) <= 16
    assert len({compact.period_start for compact in compacts}) == len(compacts)


async def test_the_second_summary_reuses_every_frozen_compact(
    repositories: Repositories, registry: DriverRegistry, loaded_project: Project
) -> None:
    first = await produce_summary(repositories, registry, loaded_project, ALPHA, now=NOW)
    bodies = {
        compact.id: compact.body for compact in repositories.compacts.for_project(loaded_project.id)
    }

    second = await produce_summary(repositories, registry, loaded_project, ALPHA, now=NOW)

    after = {
        compact.id: compact.body for compact in repositories.compacts.for_project(loaded_project.id)
    }
    assert first.compacted_weeks > 0
    assert second.compacted_weeks == 0
    assert after == bodies


async def test_the_whole_command_surface_runs_on_a_real_sized_log(
    repositories: Repositories, registry: DriverRegistry, loaded_project: Project, tmp_path: Path
) -> None:
    await produce_summary(repositories, registry, loaded_project, ALPHA, now=NOW)
    await produce_summary(repositories, registry, loaded_project, ALPHA, now=NOW)

    gaps = await find_gaps(repositories, registry, loaded_project, ALPHA, now=NOW)
    pitch = await produce_view(repositories, registry, loaded_project, View.PITCH, ALPHA, now=NOW)
    difference = diff_latest(repositories, loaded_project.id)
    bundle = export_project(repositories, loaded_project, tmp_path).bundle

    assert gaps.body is not None
    assert pitch.body is not None
    assert difference.not_enough_versions is False
    assert bundle.log_path.is_file()
    assert "своём железе" in bundle.log


async def test_the_lexicon_grows_from_the_corpus_and_reaches_the_export(
    repositories: Repositories, registry: DriverRegistry, loaded_project: Project, tmp_path: Path
) -> None:
    await produce_summary(repositories, registry, loaded_project, ALPHA, now=NOW)

    lexicon = repositories.terms.lexicon(loaded_project.id)
    bundle = export_project(repositories, loaded_project, tmp_path).bundle

    assert lexicon != {}
    assert next(iter(lexicon)) in bundle.log


async def test_the_raw_log_is_untouched_by_every_derivative(
    repositories: Repositories, registry: DriverRegistry, loaded_project: Project
) -> None:
    before = [
        (m.id, m.text, m.author, m.ts) for m in repositories.messages.raw_log(loaded_project.id)
    ]

    await produce_summary(repositories, registry, loaded_project, ALPHA, now=NOW)
    await find_gaps(repositories, registry, loaded_project, ALPHA, now=NOW)

    after = [
        (m.id, m.text, m.author, m.ts) for m in repositories.messages.raw_log(loaded_project.id)
    ]
    assert after == before
