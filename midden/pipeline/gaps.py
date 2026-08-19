from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime

from midden.bot.deps import Repositories
from midden.db.repositories import Project
from midden.llm.base import PromptKind, Tier
from midden.llm.manual import CallContext
from midden.llm.registry import DriverRegistry
from midden.pipeline.compaction import compact_pending_weeks, weeks_awaiting_compaction
from midden.pipeline.terms import extract_pending_terms
from midden.prompts.gaps import build_gaps_prompt


@dataclass(frozen=True, slots=True)
class GapsResult:
    body: str | None
    empty: bool


async def find_gaps(
    repositories: Repositories,
    registry: DriverRegistry,
    project: Project,
    requester_id: int,
    terms: Mapping[str, str] | None = None,
    now: datetime | None = None,
    up_to_id: int | None = None,
    research_up_to_id: int | None = None,
    on_compaction: Callable[[int], Awaitable[None]] | None = None,
    on_week: Callable[[int, int], Awaitable[None]] | None = None,
) -> GapsResult:
    if repositories.messages.max_id(project.id) == 0:
        return GapsResult(body=None, empty=True)

    lexicon = dict(terms) if terms is not None else repositories.terms.lexicon(project.id)
    if on_compaction is not None:
        awaiting = weeks_awaiting_compaction(repositories, project, now)
        if awaiting:
            await on_compaction(len(awaiting))
    await compact_pending_weeks(
        repositories, registry, project, requester_id, now=now, terms=lexicon, on_week=on_week
    )
    await extract_pending_terms(repositories, registry, project, requester_id)
    lexicon = dict(terms) if terms is not None else repositories.terms.lexicon(project.id)

    findings = repositories.research.for_project(project.id, up_to_id=research_up_to_id)
    compacts = repositories.compacts.for_project(project.id)
    tail_from = repositories.compacts.highest_covered_message(project.id)
    messages = await asyncio.to_thread(
        repositories.messages.raw_log, project.id, tail_from, up_to_id
    )

    prompt, pin = build_gaps_prompt(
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
        kind=PromptKind.GAPS,
        project_id=project.id,
        pin=pin,
    )
    driver = registry.for_tier(Tier.ANALYTIC, context)
    return GapsResult(body=await driver.complete(prompt), empty=False)
