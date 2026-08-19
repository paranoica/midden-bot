from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path

import pytest

from midden.config import (
    ENV_API_KEY,
    ENV_AUTHORS,
    ENV_BOT_TOKEN,
    ENV_LLM_DRIVER,
    ENV_MODEL_ANALYTIC,
    load_config,
)
from midden.llm.base import LLM, LLMError, PromptKind, Tier
from midden.llm.fake import FakeLLM
from midden.llm.prompt_meta import header
from midden.llm.provider import ProviderLLM
from midden.llm.registry import DriverRegistry

BASE_ENV = {ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "111:alpha"}
PROVIDER_ENV = {
    **BASE_ENV,
    ENV_LLM_DRIVER: "provider",
    ENV_MODEL_ANALYTIC: "strong",
    ENV_API_KEY: "key-placeholder",
}
REPO_ROOT = Path(__file__).resolve().parent.parent
PROVIDER_MODULES = {"anthropic", "openai", "google", "cohere", "mistralai", "ollama", "httpx"}


def test_fake_driver_satisfies_the_protocol() -> None:
    assert isinstance(FakeLLM(), LLM)


async def test_fake_driver_is_deterministic() -> None:
    driver = FakeLLM()
    prompt = f"{header(PromptKind.COMPACT)}\nнеделя разговоров"

    assert await driver.complete(prompt) == await driver.complete(prompt)


async def test_fake_driver_distinguishes_prompts() -> None:
    driver = FakeLLM()

    first = await driver.complete(f"{header(PromptKind.COMPACT)}\nодно")
    second = await driver.complete(f"{header(PromptKind.COMPACT)}\nдругое")

    assert first != second


async def test_fake_driver_returns_all_nine_sections_for_a_summary() -> None:
    driver = FakeLLM()

    answer = await driver.complete(f"{header(PromptKind.SUMMARY)}\nвесь лог")

    for number in range(1, 10):
        assert f"## {number}." in answer


def test_registry_returns_a_driver_per_tier_and_caches_it() -> None:
    registry = DriverRegistry(load_config(BASE_ENV))

    analytic = registry.for_tier(Tier.ANALYTIC)
    cheap = registry.for_tier(Tier.CHEAP)

    assert analytic is registry.for_tier(Tier.ANALYTIC)
    assert analytic is not cheap
    assert analytic.model != cheap.model


def test_tiers_are_configured_independently() -> None:
    registry = DriverRegistry(load_config({**BASE_ENV, ENV_MODEL_ANALYTIC: "strong-model"}))

    assert registry.model_for(Tier.ANALYTIC) == "strong-model"
    assert registry.model_for(Tier.CHEAP) == "strong-model"


def test_the_provider_kind_builds_the_provider_driver() -> None:
    config = load_config(PROVIDER_ENV)
    registry = DriverRegistry(config)

    driver = registry.for_tier(Tier.ANALYTIC)

    assert isinstance(driver, ProviderLLM)
    assert driver.model == "strong"


def test_a_provider_without_a_key_fails_loudly_rather_than_falling_back() -> None:
    registry = DriverRegistry(replace(load_config(PROVIDER_ENV), api_key=None))

    with pytest.raises(LLMError, match="api key"):
        registry.for_tier(Tier.ANALYTIC)


def test_no_module_outside_midden_llm_imports_a_provider_sdk() -> None:
    offenders: list[str] = []
    for path in (REPO_ROOT / "midden").rglob("*.py"):
        if path.parent.name == "llm":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [(node.module or "").split(".")[0]]
            else:
                continue
            if PROVIDER_MODULES.intersection(names):
                offenders.append(str(path.relative_to(REPO_ROOT)))

    assert offenders == []
