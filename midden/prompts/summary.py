from __future__ import annotations

from collections.abc import Mapping, Sequence

from midden.db.repositories import Message, Project, ResearchFinding
from midden.llm.base import PromptKind
from midden.prompts.pin import InputPin
from midden.prompts.preamble import preamble
from midden.prompts.render import render_log
from midden.prompts.research import research_block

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

Honesty rules, which matter more than sounding useful:
- Separate what the group SAID from what you INFER. An inference is marked "вывод:" and never
  presented as something they decided. If you cannot tell which it is, treat it as an inference.
- Never invent a fact, a number, a date, a customer or a commitment. If section 5 has no figures in
  the log, say there are none — an invented budget is worse than an empty section.
- Do not smooth over gaps to make the document read well. A thin idea must look thin here: that is
  the signal the group needs.
- Where a conclusion rests on one offhand remark, say so ("сказано один раз, вскользь"). Where the
  group repeated and built on something, say that too. Weight is information.
- You have no access to the internet and no knowledge of what happened after this log. Do not
  supply market data, competitor names, prices or trends from your own memory — if the group needs
  an external fact, list it in section 7 as something to check, not as an answer.
- Write for people who wrote this log: dense, concrete, no filler and no restating the task.
""".strip()


def build_summary_prompt(
    project: Project,
    compacts: Sequence[str],
    messages: Sequence[Message],
    transcripts: Mapping[int, str],
    terms: Mapping[str, str],
    compact_ids: Sequence[int] = (),
    findings: Sequence[ResearchFinding] = (),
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
            research_block(findings),
        ]
    )
    pin = InputPin.of(
        project_id=project.id,
        msg_id_to=messages[-1].id if messages else 0,
        compact_ids=compact_ids,
        research_id_to=findings[-1].id if findings else 0,
    )
    return prompt, pin
