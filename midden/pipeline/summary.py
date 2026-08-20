from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from midden.bot.deps import Repositories
from midden.db.repositories import Compact, Message, Project, Summary
from midden.llm.base import PromptKind, Tier
from midden.llm.manual import CallContext
from midden.llm.registry import DriverRegistry
from midden.pipeline.compaction import compact_pending_weeks, weeks_awaiting_compaction
from midden.pipeline.diff import split_sections
from midden.pipeline.investigate import investigate
from midden.pipeline.terms import extract_pending_terms
from midden.prompts.render import render_log
from midden.prompts.research import sources_postscript
from midden.prompts.summary import build_summary_prompt
from midden.research.base import Researcher


@dataclass(frozen=True, slots=True)
class SummaryResult:
    summary: Summary | None
    empty: bool
    compacted_weeks: int = 0


async def produce_summary(
    repositories: Repositories,
    registry: DriverRegistry,
    project: Project,
    requester_id: int,
    up_to_id: int | None = None,
    research_up_to_id: int | None = None,
    terms: Mapping[str, str] | None = None,
    now: datetime | None = None,
    on_compaction: Callable[[int], Awaitable[None]] | None = None,
    on_week: Callable[[int, int], Awaitable[None]] | None = None,
    researcher: Researcher | None = None,
    on_research: Callable[[int], Awaitable[None]] | None = None,
) -> SummaryResult:
    if repositories.messages.max_id(project.id) == 0:
        return SummaryResult(summary=None, empty=True)

    lexicon = dict(terms) if terms is not None else repositories.terms.lexicon(project.id)
    if on_compaction is not None:
        awaiting = weeks_awaiting_compaction(repositories, project, now)
        if awaiting:
            await on_compaction(len(awaiting))
    written = await compact_pending_weeks(
        repositories, registry, project, requester_id, now=now, terms=lexicon, on_week=on_week
    )
    await extract_pending_terms(repositories, registry, project, requester_id)
    lexicon = dict(terms) if terms is not None else repositories.terms.lexicon(project.id)

    compacts = repositories.compacts.for_project(project.id)
    tail_from = repositories.compacts.highest_covered_message(project.id)
    messages = await asyncio.to_thread(
        repositories.messages.raw_log, project.id, tail_from, up_to_id
    )
    if not compacts and not messages:
        return SummaryResult(summary=None, empty=True, compacted_weeks=len(written))

    if researcher is not None and research_up_to_id is None:
        material = assembled_material(compacts, messages, repositories, project)
        if on_research is not None:
            await on_research(0)
        await investigate(
            repositories, registry, researcher, project, requester_id, material, lexicon
        )

    findings = repositories.research.for_project(project.id, up_to_id=research_up_to_id)

    prompt, pin = build_summary_prompt(
        project=project,
        compacts=[compact.body for compact in compacts],
        messages=messages,
        transcripts=repositories.transcripts.for_project(project.id),
        terms=lexicon,
        compact_ids=[compact.id for compact in compacts],
        findings=findings,
    )
    context = CallContext(
        requester_id=requester_id,
        kind=PromptKind.SUMMARY,
        project_id=project.id,
        pin=pin,
    )
    driver = registry.for_tier(Tier.ANALYTIC, context)
    body = await driver.complete(prompt)

    postscript = sources_postscript(findings)
    if postscript:
        body = f"{body.rstrip()}\n\n{postscript}\n"

    summary = repositories.summaries.add(
        project_id=project.id,
        body=body,
        based_on_compacts=pin.encode(),
        based_on_msg_to=max(pin.msg_id_to, tail_from),
        model=driver.model,
    )
    return SummaryResult(summary=summary, empty=False, compacted_weeks=len(written))


def assembled_material(
    compacts: Sequence[Compact],
    messages: Sequence[Message],
    repositories: Repositories,
    project: Project,
) -> str:
    digests = "\n\n".join(compact.body for compact in compacts)
    tail = render_log(messages, repositories.transcripts.for_project(project.id))
    return f"{digests}\n\n{tail}".strip()


CONTRADICTIONS_SECTION = 8
NO_PREVIEW = "Восьмой раздел не найден — смотри файл целиком."


def contradictions_preview(body: str) -> str:
    """Pull section 8 out of a summary: the one part that is worth reading immediately."""
    sections = split_sections(body)
    found = sections.get(CONTRADICTIONS_SECTION)
    if found is None:
        return NO_PREVIEW

    title, content = found
    if not content:
        return NO_PREVIEW
    return f"## {CONTRADICTIONS_SECTION}. {title}\n{content}"
