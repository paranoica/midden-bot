from __future__ import annotations

from pathlib import Path

import pytest

from midden.llm.fixtures import FixtureStore, key_for
from midden.llm.replay import MissingFixtureError, ReplayLLM


@pytest.fixture
def store(tmp_path: Path) -> FixtureStore:
    return FixtureStore(tmp_path / "fixtures")


async def test_recorded_fixture_is_replayed_without_a_network_call(store: FixtureStore) -> None:
    store.record("МIDDEN-PROMPT: summary\nлог", "sonnet-class", "готовое саммари")
    driver = ReplayLLM(store, model="sonnet-class")

    assert await driver.complete("МIDDEN-PROMPT: summary\nлог") == "готовое саммари"


async def test_a_prompt_differing_by_one_byte_is_a_miss(store: FixtureStore) -> None:
    store.record("промпт", "sonnet-class", "ответ")
    driver = ReplayLLM(store, model="sonnet-class")

    with pytest.raises(MissingFixtureError):
        await driver.complete("промпт ")


async def test_a_missing_fixture_fails_loudly_instead_of_fabricating(store: FixtureStore) -> None:
    driver = ReplayLLM(store, model="sonnet-class")

    with pytest.raises(MissingFixtureError, match="no fixture"):
        await driver.complete("никем не отвеченный промпт")


async def test_two_models_answering_one_prompt_do_not_collide(store: FixtureStore) -> None:
    store.record("один промпт", "sonnet-class", "ответ первой модели")
    store.record("один промпт", "gemini-pro-class", "ответ второй модели")

    first = ReplayLLM(store, model="sonnet-class")
    second = ReplayLLM(store, model="gemini-pro-class")

    assert await first.complete("один промпт") == "ответ первой модели"
    assert await second.complete("один промпт") == "ответ второй модели"
    assert store.models() == {"sonnet-class", "gemini-pro-class"}


def test_key_combines_prompt_and_model() -> None:
    assert key_for("p", "a") != key_for("p", "b")
    assert key_for("p", "a") == key_for("p", "a")


def test_fixture_round_trip_preserves_the_prompt(store: FixtureStore) -> None:
    store.record("промпт с кириллицей", "sonnet-class", "ответ")

    fixture = store.get("промпт с кириллицей", "sonnet-class")

    assert fixture is not None
    assert fixture.prompt == "промпт с кириллицей"
    assert fixture.response == "ответ"
