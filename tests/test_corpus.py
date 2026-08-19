from __future__ import annotations

import json
from pathlib import Path

import pytest

from midden.bot.deps import Repositories
from midden.pipeline.projects import create_project
from tools.gen_corpus import AUTHORS, DEFAULT_SEED, DEFAULT_TOTAL, build

CORPUS_DIR = Path(__file__).resolve().parent / "fixtures" / "corpus"
ALPHA = 111


@pytest.fixture
def corpus() -> list[dict[str, str]]:
    loaded: list[dict[str, str]] = json.loads(
        (CORPUS_DIR / "corpus.json").read_text(encoding="utf-8")
    )
    return loaded


@pytest.fixture
def manifest() -> dict[str, object]:
    loaded: dict[str, object] = json.loads(
        (CORPUS_DIR / "manifest.json").read_text(encoding="utf-8")
    )
    return loaded


def test_corpus_spans_three_months_from_three_invented_authors(
    corpus: list[dict[str, str]],
) -> None:
    days = {entry["ts"][:10] for entry in corpus}
    authors = {entry["author"] for entry in corpus}

    assert len(corpus) == DEFAULT_TOTAL
    assert authors == set(AUTHORS)
    assert min(days) < "2026-03-10" < "2026-05-01" < max(days)


def test_generation_is_deterministic_for_a_seed() -> None:
    first_messages, first_manifest = build(DEFAULT_TOTAL, DEFAULT_SEED)
    second_messages, second_manifest = build(DEFAULT_TOTAL, DEFAULT_SEED)

    assert first_messages == second_messages
    assert first_manifest == second_manifest


def test_a_different_seed_gives_a_different_corpus() -> None:
    baseline, _ = build(DEFAULT_TOTAL, DEFAULT_SEED)
    other, _ = build(DEFAULT_TOTAL, DEFAULT_SEED + 1)

    assert baseline != other


def test_manifest_points_at_real_contradicting_messages(
    corpus: list[dict[str, str]], manifest: dict[str, object]
) -> None:
    contradictions = manifest["contradictions"]
    assert isinstance(contradictions, list)
    assert len(contradictions) >= 4

    for planted in contradictions:
        left = corpus[int(planted["left_position"]) - 1]
        right = corpus[int(planted["right_position"]) - 1]
        assert left["text"] != right["text"]
        assert left["ts"] <= right["ts"]


def test_manifest_points_at_real_discarded_options(
    corpus: list[dict[str, str]], manifest: dict[str, object]
) -> None:
    discarded = manifest["discarded"]
    assert isinstance(discarded, list)

    for planted in discarded:
        entry = corpus[int(planted["position"]) - 1]
        assert "отбрас" in entry["text"] or "отказал" in entry["text"]


def test_corpus_contains_noise_and_abandoned_threads(corpus: list[dict[str, str]]) -> None:
    texts = [entry["text"] for entry in corpus]

    assert any("обед" in text for text in texts)
    assert any("дроны" in text for text in texts)


def test_corpus_loads_into_a_project_like_any_other_log(
    repositories: Repositories, corpus: list[dict[str, str]]
) -> None:
    project = create_project(repositories, ALPHA, "corpus").project
    author_ids = {name: index for index, name in enumerate(AUTHORS, start=1)}

    for entry in corpus:
        repositories.messages.add(
            project_id=project.id,
            author=entry["author"],
            author_id=author_ids[entry["author"]],
            text=entry["text"],
            ts=entry["ts"],
        )

    log = repositories.messages.raw_log(project.id)
    assert len(log) == len(corpus)
    assert [message.ts for message in log] == sorted(message.ts for message in log)


def test_corpus_carries_no_real_identity(corpus: list[dict[str, str]]) -> None:
    for entry in corpus:
        assert entry["author"] in AUTHORS
        assert "@" not in entry["text"]
