from __future__ import annotations

from collections.abc import Mapping, Sequence

from midden.db.repositories import Message, Project
from midden.llm.base import PromptKind
from midden.prompts.pin import InputPin
from midden.prompts.preamble import preamble
from midden.prompts.render import render_log

SUMMARY_SECTIONS: tuple[str, ...] = (
    "Суть",
    "Проблема и для кого",
    "Решение и как оно работает",
    "Стек и что ещё не выбрано",
    "Деньги",
    "Команда: кто закрыт и кого не хватает",
    "Открытые вопросы",
    "Противоречия и нестыковки",
    "Что отбросили и почему",
)

EMPTY_SECTION_MARKER = "по этому пока ничего"

INSTRUCTIONS = f"""
You are given the raw idea log of a small group, plus frozen digests of earlier weeks.
Produce one document in RUSSIAN with exactly nine sections, in this order, each as a
"## N. Title" heading using these exact titles:

{chr(10).join(f"{index}. {title}" for index, title in enumerate(SUMMARY_SECTIONS, start=1))}

Rules that decide whether this document is useful at all:
- Never drop a section. If there is no material for one, emit the heading and the single
  line "{EMPTY_SECTION_MARKER}" so section numbering stays comparable across versions.
- Section 8 is the point of the whole exercise. Report every pair of statements that cannot
  both be true. Quote BOTH sides verbatim with their dates and authors, never paraphrase
  them, and say plainly what does not add up. If nothing contradicts, say so — do not invent.
- Section 9 records approaches the group considered and dropped, each with the reason it was
  dropped, because a year later the reason is what is lost, not the idea.
- Attribute proposals to the author who made them where it matters.
- Do not invent facts, numbers or decisions that are not in the material.
- Write for people who wrote this log: dense, concrete, no filler and no restating the task.
""".strip()


def build_summary_prompt(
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
            preamble(PromptKind.SUMMARY, project.name, terms),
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
