from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class Finding:
    query: str
    title: str
    url: str
    snippet: str
    source: str


class ResearchError(RuntimeError):
    pass


@runtime_checkable
class Researcher(Protocol):
    @property
    def source(self) -> str: ...

    async def search(self, query: str) -> list[Finding]: ...


class NullResearcher:
    """The default: Midden looks nothing up, so external questions stay questions."""

    @property
    def source(self) -> str:
        return "none"

    async def search(self, query: str) -> list[Finding]:
        return []
