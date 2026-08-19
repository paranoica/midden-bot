from __future__ import annotations

import hashlib

from midden.llm.base import PromptKind

HEADER_PREFIX = "MIDDEN-PROMPT:"


def header(kind: PromptKind) -> str:
    return f"{HEADER_PREFIX} {kind.value}"


def kind_of(prompt: str) -> PromptKind | None:
    first_line = prompt.split("\n", 1)[0].strip()
    if not first_line.startswith(HEADER_PREFIX):
        return None

    raw = first_line.removeprefix(HEADER_PREFIX).strip()
    try:
        return PromptKind(raw)
    except ValueError:
        return None


def fingerprint(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()
