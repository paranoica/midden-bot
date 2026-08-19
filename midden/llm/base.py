from __future__ import annotations

from enum import StrEnum
from typing import Protocol, runtime_checkable


class Tier(StrEnum):
    CHEAP = "cheap"
    ANALYTIC = "analytic"


class PromptKind(StrEnum):
    SUMMARY = "summary"
    COMPACT = "compact"
    GAPS = "gaps"
    TERMS = "terms"
    VIEW = "view"
    RESEARCH = "research"


class LLMError(RuntimeError):
    pass


@runtime_checkable
class LLM(Protocol):
    @property
    def model(self) -> str: ...

    async def complete(self, prompt: str) -> str: ...
