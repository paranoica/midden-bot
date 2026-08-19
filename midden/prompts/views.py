from __future__ import annotations

from collections.abc import Mapping, Sequence
from enum import StrEnum

from midden.db.repositories import Message, Project, ResearchFinding
from midden.llm.base import PromptKind
from midden.prompts.pin import InputPin
from midden.prompts.preamble import preamble
from midden.prompts.render import render_log
from midden.prompts.research import research_block

EMPTY_MARKER = "по этому пока ничего"


class View(StrEnum):
    QUESTIONS = "q"
    TEAM = "team"
    PITCH = "pitch"


INSTRUCTIONS: dict[View, str] = {
    View.QUESTIONS: f"""
List, in RUSSIAN, every question this group has raised and left unanswered, and every decision it
keeps circling back to without settling. For each one name who raised it and when, quoting the
wording they used. Order by how much else depends on the answer, most blocking first. Add nothing
that was not asked. If nothing is open, write exactly "{EMPTY_MARKER}".
""".strip(),
    View.TEAM: f"""
Work out, in RUSSIAN, what this group's described scope actually requires in people.

List the roles the work implies, and for each say whether it is covered by someone already here —
name them and quote where they took it on — or missing. Then state plainly which missing role blocks
the most, and what a first hire would need to be able to do on day one. Base every role on work the
log actually describes; do not pad with roles a generic startup would list. If the scope is too thin
to tell, write exactly "{EMPTY_MARKER}".
""".strip(),
    View.PITCH: f"""
Produce, in RUSSIAN, a short pitch of this project, drawn only from what the log contains.

Five parts, in this order, each a heading:
1. Суть — one paragraph a stranger understands.
2. Проблема и для кого — whose problem it is and how it hurts today.
3. Решение — what is built and how it works.
4. Деньги — who pays, how much, what is already known about the numbers, quoted exactly.
5. Что ещё открыто — what is genuinely undecided; do not hide it, an honest gap reads better than a
   fabricated certainty.

Never invent a number, a customer or a commitment. If a part has no material, emit the heading and
the single line "{EMPTY_MARKER}". A pitch that reads well because you filled the gaps with plausible
invention is worthless — the reader will take it into a real conversation and be caught out.
You have no internet: no market sizes, no competitor names, no benchmarks from memory.
""".strip(),
}


def build_view_prompt(
    view: View,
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
            preamble(PromptKind.VIEW, project.name, terms),
            f"View: {view.value}",
            INSTRUCTIONS[view],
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
