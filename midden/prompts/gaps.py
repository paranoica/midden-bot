from __future__ import annotations

from collections.abc import Mapping, Sequence

from midden.db.repositories import Message, Project
from midden.llm.base import PromptKind
from midden.prompts.pin import InputPin
from midden.prompts.preamble import preamble
from midden.prompts.render import render_log

NOTHING_FOUND = "нестыковок не нашлось"

INSTRUCTIONS = f"""
You are given a small group's idea log: frozen weekly digests plus the raw tail since the last one.
Report, in RUSSIAN, only what does not add up. Nothing else — no summary, no praise, no restating
the idea.

Report three things, each as its own section:
1. Противоречия — pairs of statements that cannot both hold. Quote BOTH sides verbatim with their
   dates and authors, then state in one line what does not add up.
2. Дыры — questions the group has raised and never answered, and decisions it keeps circling back
   to without settling.
3. Невысказанные допущения — things the plan silently depends on that nobody has stated or checked.

Hard rules: quote, never paraphrase, when reporting a contradiction. Do not manufacture a
contradiction to look thorough — if there genuinely is none, write exactly "{NOTHING_FOUND}" under
that section. A polite recap with an empty first section is a failed answer.
""".strip()


def build_gaps_prompt(
    project: Project,
    compacts: Sequence[str],
    messages: Sequence[Message],
    transcripts: Mapping[int, str],
    terms: Mapping[str, str],
    compact_ids: Sequence[int] = (),
) -> tuple[str, InputPin]:
    digests = "\n\n".join(compacts) if compacts else "(no frozen weekly digests yet)"
    prompt = "\n\n".join(
        [
            preamble(PromptKind.GAPS, project.name, terms),
            INSTRUCTIONS,
            "=== FROZEN WEEKLY DIGESTS ===",
            digests,
            "=== RAW LOG SINCE THE LAST DIGEST ===",
            render_log(messages, transcripts),
        ]
    )
    pin = InputPin.of(
        project_id=project.id,
        msg_id_to=messages[-1].id if messages else 0,
        compact_ids=compact_ids,
    )
    return prompt, pin
