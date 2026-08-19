from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping
from time import monotonic

from aiohttp import ClientError, ClientSession, ClientTimeout, ServerTimeoutError

from midden.config import DEFAULT_API_BASE_URL, DEFAULT_MAX_TOKENS
from midden.llm.base import LLMError

ANTHROPIC_VERSION = "2023-06-01"
MESSAGES_PATH = "/v1/messages"
ATTEMPT_TIMEOUT_SECONDS = 600.0
CALL_BUDGET_SECONDS = 900.0
MAX_ATTEMPTS = 4
BACKOFF_SECONDS = 5.0
RETRIABLE_STATUSES = frozenset({408, 409, 425, 429, 500, 502, 503, 504, 529})
RETRY_AFTER_CAP_SECONDS = 120.0
EXCERPT_LIMIT = 200

Transport = Callable[[str, Mapping[str, str], str], Awaitable[tuple[int, Mapping[str, str], str]]]
Sleeper = Callable[[float], Awaitable[None]]


class ProviderError(LLMError):
    pass


async def post_json(
    url: str, headers: Mapping[str, str], body: str
) -> tuple[int, Mapping[str, str], str]:
    timeout = ClientTimeout(total=ATTEMPT_TIMEOUT_SECONDS)
    async with (
        ClientSession(timeout=timeout) as session,
        session.post(url, headers=dict(headers), data=body.encode("utf-8")) as response,
    ):
        return response.status, dict(response.headers), await response.text()


class ProviderLLM:
    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str = DEFAULT_API_BASE_URL,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        transport: Transport = post_json,
        sleeper: Sleeper = asyncio.sleep,
        budget_seconds: float = CALL_BUDGET_SECONDS,
    ) -> None:
        self._model = model
        self._api_key = api_key
        self._url = f"{base_url.rstrip('/')}{MESSAGES_PATH}"
        self._max_tokens = max_tokens
        self._transport = transport
        self._sleeper = sleeper
        self._budget = budget_seconds

    @property
    def model(self) -> str:
        return self._model

    @property
    def _headers(self) -> Mapping[str, str]:
        return {
            "x-api-key": self._api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "content-type": "application/json",
        }

    def _body(self, prompt: str) -> str:
        return json.dumps(
            {
                "model": self._model,
                "max_tokens": self._max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            },
            ensure_ascii=False,
        )

    def _pause(self, headers: Mapping[str, str], attempt: int) -> float:
        raw = headers.get("retry-after") or headers.get("Retry-After") or ""
        try:
            asked = float(raw)
        except ValueError:
            return BACKOFF_SECONDS * attempt
        return min(max(asked, 0.0), RETRY_AFTER_CAP_SECONDS)

    async def complete(self, prompt: str) -> str:
        body = self._body(prompt)
        deadline = monotonic() + self._budget

        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                status, headers, payload = await self._transport(self._url, self._headers, body)
            except ServerTimeoutError as error:
                if attempt == MAX_ATTEMPTS or monotonic() >= deadline:
                    raise ProviderError(f"{self._model} is unreachable: {error}") from error
                await self._sleeper(BACKOFF_SECONDS * attempt)
                continue
            except TimeoutError as error:
                raise ProviderError(
                    f"{self._model} did not answer within {ATTEMPT_TIMEOUT_SECONDS:.0f}s; "
                    "the generation is already paid for, so it is not repeated"
                ) from error
            except ClientError as error:
                if attempt == MAX_ATTEMPTS or monotonic() >= deadline:
                    raise ProviderError(f"{self._model} is unreachable: {error}") from error
                await self._sleeper(BACKOFF_SECONDS * attempt)
                continue

            if status == 200:
                return self._answer(payload)

            pause = self._pause(headers, attempt)
            retriable = status in RETRIABLE_STATUSES and attempt < MAX_ATTEMPTS
            if retriable and monotonic() + pause < deadline:
                await self._sleeper(pause)
                continue
            raise ProviderError(f"{self._model} answered {status}: {payload[:EXCERPT_LIMIT]}")

        raise ProviderError(f"{self._model} gave no answer in {MAX_ATTEMPTS} attempts")

    def _answer(self, payload: str) -> str:
        try:
            data = json.loads(payload)
        except json.JSONDecodeError as error:
            raise ProviderError(f"{self._model} returned malformed JSON") from error

        blocks = data.get("content") or []
        text = "".join(
            str(block.get("text", "")) for block in blocks if block.get("type") == "text"
        ).strip()
        stop_reason = str(data.get("stop_reason", "unknown"))

        if stop_reason == "max_tokens":
            raise ProviderError(
                f"{self._model} ran out of output tokens before finishing the answer; "
                f"raise the token ceiling above {self._max_tokens}"
            )
        if not text:
            raise ProviderError(f"{self._model} returned no text, stop reason {stop_reason}")
        return text
