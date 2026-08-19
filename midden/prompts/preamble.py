from __future__ import annotations

from collections.abc import Mapping

from midden.llm.base import PromptKind
from midden.llm.prompt_meta import header

NO_TERMS = "(no project vocabulary recorded yet)"


def lexicon(terms: Mapping[str, str]) -> str:
    if not terms:
        return NO_TERMS
    return "\n".join(f"- {term}: {meaning}" for term, meaning in sorted(terms.items()))


def preamble(kind: PromptKind, project_name: str, terms: Mapping[str, str]) -> str:
    return "\n".join(
        [
            header(kind),
            f"Project: {project_name}",
            "",
            "The group's own vocabulary, use it as they use it:",
            lexicon(terms),
        ]
    )
