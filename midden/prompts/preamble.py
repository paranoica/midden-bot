from __future__ import annotations

from collections.abc import Mapping

from midden.llm.base import PromptKind
from midden.llm.prompt_meta import header

NO_TERMS = "(no project vocabulary recorded yet)"
SPEECH_NOTE = (
    "A line starting with [расшифровка голосового] was recognised from speech, not typed. "
    "Recognition errors are possible in it: use it as evidence of what was said, but do not "
    "present its exact wording as a verbatim quotation."
)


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
            "",
            SPEECH_NOTE,
        ]
    )
