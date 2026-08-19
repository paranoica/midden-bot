from __future__ import annotations

from collections.abc import Mapping, Sequence

from midden.db.repositories import Message, Project
from midden.llm.base import PromptKind
from midden.prompts.pin import InputPin
from midden.prompts.preamble import preamble
from midden.prompts.render import render_log

INSTRUCTIONS = """
You are given one week of a small group's raw idea log. Produce a dense RUSSIAN digest of that
week, written to be read a year from now by someone who has forgotten the context.

Record, in this order and only what the week actually contains:
- Решения: what was decided, by whom, and what it commits the group to.
- Развилки: choices that were opened and where they stand.
- Отброшено: options considered and dropped, each with the reason it was dropped.
- Открыто: questions raised and left unanswered.
- Цифры и обязательства: any number, price, budget, date or promise stated, quoted exactly.

This is not a retelling. Skip small talk, scheduling and noise. Keep the wording of decisive
statements verbatim where it carries a commitment, and attribute it to its author, because a later
reader must be able to see who said what and when. Do not add anything not present in the week.
This digest is frozen once written and will never be regenerated, so state what is true of this week
alone, without speculating about what comes next. Because it is frozen, an invented detail here is
permanent and will be read a year from now as fact: when unsure whether something was decided or
merely floated, write that it was floated. You have no internet and no knowledge outside this week.
""".strip()


def build_compact_prompt(
    project: Project,
    period_start: str,
    period_end: str,
    messages: Sequence[Message],
    transcripts: Mapping[int, str],
    terms: Mapping[str, str],
) -> tuple[str, InputPin]:
    prompt = "\n\n".join(
        [
            preamble(PromptKind.COMPACT, project.name, terms),
            f"Week: {period_start} .. {period_end}",
            INSTRUCTIONS,
            "=== RAW LOG FOR THIS WEEK ===",
            render_log(messages, transcripts),
        ]
    )
    pin = InputPin.of(
        project_id=project.id,
        msg_id_to=messages[-1].id if messages else 0,
        compact_ids=(),
    )
    return prompt, pin
