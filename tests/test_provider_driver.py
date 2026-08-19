from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

import pytest
from aiohttp import ClientError, ServerTimeoutError

from midden.bot.failures import failure_text
from midden.config import (
    ENV_API_BASE_URL,
    ENV_API_KEY,
    ENV_AUTHORS,
    ENV_BOT_TOKEN,
    ENV_LLM_DRIVER,
    ENV_MODEL_ANALYTIC,
    ENV_MODEL_CHEAP,
    ConfigError,
    load_config,
)
from midden.llm.base import LLM, Tier
from midden.llm.provider import (
    MESSAGES_PATH,
    ProviderError,
    ProviderLLM,
    classify,
)
from midden.llm.registry import DriverRegistry

BASE_ENV = {ENV_BOT_TOKEN: "1:token", ENV_AUTHORS: "111:alpha"}
PROVIDER_ENV = {
    **BASE_ENV,
    ENV_LLM_DRIVER: "provider",
    ENV_MODEL_ANALYTIC: "analytic-model",
    ENV_API_KEY: "key-placeholder",
}
KEY = "key-placeholder"

Answer = tuple[int, Mapping[str, str], str]


def reply(text: str, stop_reason: str = "end_turn", thinking: str = "") -> Answer:
    blocks: list[dict[str, str]] = []
    if thinking:
        blocks.append({"type": "thinking", "thinking": thinking})
    if text:
        blocks.append({"type": "text", "text": text})
    body = json.dumps({"content": blocks, "stop_reason": stop_reason}, ensure_ascii=False)
    return 200, {}, body


def refusal(status: int, body: str, headers: Mapping[str, str] | None = None) -> Answer:
    return status, dict(headers or {}), body


class Recorder:
    def __init__(self, responses: Sequence[Answer]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, Mapping[str, str], str]] = []
        self.delays: list[float] = []

    async def __call__(self, url: str, headers: Mapping[str, str], body: str) -> Answer:
        self.calls.append((url, dict(headers), body))
        if not self.responses:
            raise AssertionError("the driver asked for more responses than the test prepared")
        return self.responses.pop(0)

    async def sleep(self, delay: float) -> None:
        self.delays.append(delay)


class Exploding:
    def __init__(self, error: Exception) -> None:
        self.error = error
        self.calls = 0

    async def __call__(self, _url: str, _headers: Mapping[str, str], _body: str) -> Answer:
        self.calls += 1
        raise self.error

    async def sleep(self, _delay: float) -> None:
        return None


def driver(
    transport: Recorder | Exploding,
    base_url: str = "https://api.example.test",
    budget_seconds: float = 900.0,
) -> ProviderLLM:
    return ProviderLLM(
        model="analytic-model",
        api_key=KEY,
        base_url=base_url,
        max_tokens=32000,
        transport=transport,
        sleeper=transport.sleep,
        budget_seconds=budget_seconds,
    )


def test_the_provider_driver_satisfies_the_protocol() -> None:
    assert isinstance(driver(Recorder([])), LLM)


async def test_the_prompt_reaches_the_configured_endpoint_and_model() -> None:
    recorder = Recorder([reply("готово")])

    answer = await driver(recorder).complete("промпт")

    url, headers, body = recorder.calls[0]
    sent = json.loads(body)
    assert answer == "готово"
    assert url == f"https://api.example.test{MESSAGES_PATH}"
    assert headers["x-api-key"] == KEY
    assert headers["anthropic-version"] == "2023-06-01"
    assert sent["model"] == "analytic-model"
    assert sent["max_tokens"] == 32000
    assert sent["messages"] == [{"role": "user", "content": "промпт"}]


async def test_a_trailing_slash_in_the_base_url_does_not_double_the_path() -> None:
    recorder = Recorder([reply("готово")])

    await driver(recorder, base_url="https://api.example.test/anthropic/").complete("промпт")

    assert recorder.calls[0][0] == f"https://api.example.test/anthropic{MESSAGES_PATH}"


async def test_only_text_blocks_become_the_answer() -> None:
    recorder = Recorder([reply("ответ", thinking="долгие размышления")])

    assert await driver(recorder).complete("промпт") == "ответ"


async def test_a_rate_limited_call_is_retried_and_then_succeeds() -> None:
    recorder = Recorder([refusal(429, "slow down"), reply("ответ")])

    assert await driver(recorder).complete("промпт") == "ответ"
    assert len(recorder.calls) == 2
    assert recorder.delays != []


async def test_the_wait_the_provider_asked_for_is_honoured() -> None:
    recorder = Recorder([refusal(429, "slow down", {"retry-after": "7"}), reply("ответ")])

    await driver(recorder).complete("промпт")

    assert recorder.delays == [7.0]


async def test_an_absurd_retry_after_is_capped() -> None:
    recorder = Recorder([refusal(429, "slow down", {"retry-after": "99999"}), reply("ответ")])

    await driver(recorder).complete("промпт")

    assert recorder.delays == [120.0]


async def test_a_failure_that_never_clears_is_raised_rather_than_answered() -> None:
    recorder = Recorder([refusal(503, "unavailable")] * 4)

    with pytest.raises(ProviderError) as failure:
        await driver(recorder).complete("промпт")

    assert "503" in str(failure.value)
    assert len(recorder.calls) == 4


async def test_a_rejected_request_is_not_retried() -> None:
    recorder = Recorder([refusal(400, "bad request")])

    with pytest.raises(ProviderError):
        await driver(recorder).complete("промпт")

    assert len(recorder.calls) == 1


async def test_an_unreachable_provider_is_surfaced_as_a_driver_error() -> None:
    transport = Exploding(ClientError("connection reset"))

    with pytest.raises(ProviderError) as failure:
        await driver(transport).complete("промпт")

    assert "unreachable" in str(failure.value)
    assert transport.calls == 4


async def test_a_generation_that_timed_out_is_never_paid_for_twice() -> None:
    transport = Exploding(TimeoutError("total timeout"))

    with pytest.raises(ProviderError) as failure:
        await driver(transport).complete("промпт")

    assert transport.calls == 1
    assert "not repeated" in str(failure.value)


async def test_a_connection_timeout_is_still_retried() -> None:
    transport = Exploding(ServerTimeoutError("connect timeout"))

    with pytest.raises(ProviderError):
        await driver(transport).complete("промпт")

    assert transport.calls == 4


async def test_the_time_budget_stops_the_retries() -> None:
    transport = Exploding(ClientError("connection reset"))

    with pytest.raises(ProviderError):
        await driver(transport, budget_seconds=0.0).complete("промпт")

    assert transport.calls == 1


async def test_an_answer_cut_off_by_the_token_ceiling_fails_loudly() -> None:
    recorder = Recorder([reply("", stop_reason="max_tokens", thinking="думал и не дописал")])

    with pytest.raises(ProviderError) as failure:
        await driver(recorder).complete("промпт")

    assert "output tokens" in str(failure.value)


async def test_an_empty_answer_is_never_returned_as_a_derivative() -> None:
    recorder = Recorder([reply("", thinking="только размышления")])

    with pytest.raises(ProviderError):
        await driver(recorder).complete("промпт")


async def test_malformed_json_is_a_driver_error() -> None:
    recorder = Recorder([refusal(200, "not json at all")])

    with pytest.raises(ProviderError):
        await driver(recorder).complete("промпт")


def test_each_tier_reaches_the_model_configured_for_it() -> None:
    registry = DriverRegistry(load_config({**PROVIDER_ENV, ENV_MODEL_CHEAP: "cheap-model"}))

    assert registry.for_tier(Tier.ANALYTIC).model == "analytic-model"
    assert registry.for_tier(Tier.CHEAP).model == "cheap-model"


def test_the_cheap_tier_falls_back_to_the_analytic_model() -> None:
    registry = DriverRegistry(load_config(PROVIDER_ENV))

    assert registry.for_tier(Tier.CHEAP).model == "analytic-model"


def test_switching_the_driver_variable_is_the_only_change_needed() -> None:
    provider = DriverRegistry(load_config(PROVIDER_ENV)).for_tier(Tier.ANALYTIC)
    fake = DriverRegistry(load_config(BASE_ENV)).for_tier(Tier.ANALYTIC)

    assert isinstance(provider, ProviderLLM)
    assert not isinstance(fake, ProviderLLM)


def test_the_provider_driver_needs_an_api_key() -> None:
    env = {key: value for key, value in PROVIDER_ENV.items() if key != ENV_API_KEY}

    with pytest.raises(ConfigError) as failure:
        load_config(env)

    assert ENV_API_KEY in str(failure.value)


def test_no_secret_reaches_the_config_repr() -> None:
    config = load_config(PROVIDER_ENV)

    assert KEY not in repr(config)
    assert "1:token" not in repr(config)


def test_the_base_url_points_the_same_driver_at_another_provider() -> None:
    config = load_config({**PROVIDER_ENV, ENV_API_BASE_URL: "https://api.deepseek.com/anthropic"})

    assert config.api_base_url == "https://api.deepseek.com/anthropic"


@pytest.mark.parametrize(
    "status,body,expected",
    [
        (402, '{"error":{"message":"Insufficient Balance"}}', "no_money"),
        (400, '{"error":{"message":"Insufficient Balance"}}', "no_money"),
        (401, "Authentication Fails", "bad_key"),
        (429, "slow down", "rate_limited"),
        (503, "unavailable", "provider_down"),
        (400, "context length exceeded", "too_long"),
        (400, "bad request", "rejected"),
    ],
)
def test_a_failure_is_classified_so_the_bot_can_explain_it(
    status: int, body: str, expected: str
) -> None:
    assert classify(status, body) == expected


async def test_the_money_running_out_reaches_the_user_as_its_own_message() -> None:
    recorder = Recorder([refusal(402, '{"error":{"message":"Insufficient Balance"}}')])

    with pytest.raises(ProviderError) as failure:
        await driver(recorder).complete("промпт")

    assert failure.value.reason == "no_money"
    assert "кончились деньги" in failure_text(failure.value)


def test_an_unclassified_failure_still_says_something_useful() -> None:
    assert "Модель не ответила" in failure_text(RuntimeError("что-то пошло не так"))
