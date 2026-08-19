from __future__ import annotations

from collections.abc import Mapping

from midden.db.repositories import Project
from midden.llm.base import PromptKind
from midden.llm.prompt_meta import header

SEPARATOR = " :: "
NONE_FOUND = "нет"

INSTRUCTIONS = f"""
Below is one frozen weekly digest of a small group's project. Extract the group's own vocabulary:
coinages, abbreviations and shorthand phrases that a stranger reading this a year from now would not
understand ("та прослойка", "второй контур", an invented product name).

Output one term per line, exactly in the form:
термин{SEPARATOR}краткое значение по-русски

Take only expressions this group actually uses as shorthand. Skip ordinary words, common technical
terms everyone knows, and anything you would have to guess the meaning of. If there is nothing worth
recording, output the single word "{NONE_FOUND}" and nothing else.
""".strip()


def build_terms_prompt(project: Project, compact_body: str, known: Mapping[str, str]) -> str:
    already = ", ".join(sorted(known)) if known else "(none yet)"
    return "\n\n".join(
        [
            header(PromptKind.TERMS),
            f"Project: {project.name}",
            f"Already recorded, do not repeat: {already}",
            INSTRUCTIONS,
            "=== WEEKLY DIGEST ===",
            compact_body,
        ]
    )


def parse_terms(answer: str) -> dict[str, str]:
    if answer.strip().casefold() == NONE_FOUND:
        return {}

    found: dict[str, str] = {}
    for line in answer.splitlines():
        stripped = line.strip().lstrip("-•* ").strip()
        if SEPARATOR not in stripped:
            continue
        term, _, meaning = stripped.partition(SEPARATOR)
        term = term.strip()
        meaning = meaning.strip()
        if term and meaning:
            found[term] = meaning
    return found
