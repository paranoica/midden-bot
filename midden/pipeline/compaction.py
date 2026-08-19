from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from midden.bot.deps import Repositories
from midden.db.repositories import Compact, Message, Project, ProjectStatus
from midden.llm.base import PromptKind, Tier
from midden.llm.manual import CallContext
from midden.llm.registry import DriverRegistry
from midden.pipeline.weeks import Week, current_week, week_of
from midden.prompts.compact import build_compact_prompt


@dataclass(frozen=True, slots=True)
class PendingWeek:
    week: Week
    messages: tuple[Message, ...]


def weeks_awaiting_compaction(
    repositories: Repositories, project: Project, now: datetime | None = None
) -> list[PendingWeek]:
    if project.status is ProjectStatus.ARCHIVED:
        return []

    already = repositories.compacts.periods(project.id)
    incomplete = current_week(now)
    grouped: dict[str, list[Message]] = {}
    for message in repositories.messages.raw_log(project.id):
        week = week_of(message.ts)
        if week.start == incomplete.start or week.start in already:
            continue
        grouped.setdefault(week.start, []).append(message)

    return [
        PendingWeek(week=week_of(f"{start}T00:00:00+00:00"), messages=tuple(messages))
        for start, messages in sorted(grouped.items())
    ]


async def compact_week(
    repositories: Repositories,
    registry: DriverRegistry,
    project: Project,
    pending: PendingWeek,
    requester_id: int,
    terms: Mapping[str, str] | None = None,
) -> Compact:
    prompt, pin = build_compact_prompt(
        project=project,
        period_start=pending.week.start,
        period_end=pending.week.end,
        messages=pending.messages,
        transcripts=repositories.transcripts.for_project(project.id),
        terms=terms or {},
    )
    context = CallContext(
        requester_id=requester_id,
        kind=PromptKind.COMPACT,
        project_id=project.id,
        pin=pin,
    )
    driver = registry.for_tier(Tier.ANALYTIC, context)
    body = await driver.complete(prompt)

    return repositories.compacts.add(
        project_id=project.id,
        period_start=pending.week.start,
        period_end=pending.week.end,
        body=body,
        msg_id_from=pending.messages[0].id,
        msg_id_to=pending.messages[-1].id,
        model=driver.model,
    )


async def compact_pending_weeks(
    repositories: Repositories,
    registry: DriverRegistry,
    project: Project,
    requester_id: int,
    now: datetime | None = None,
    terms: Mapping[str, str] | None = None,
    on_week: Callable[[int, int], Awaitable[None]] | None = None,
) -> Sequence[Compact]:
    awaiting = await asyncio.to_thread(weeks_awaiting_compaction, repositories, project, now)
    written: list[Compact] = []
    for index, pending in enumerate(awaiting, start=1):
        if on_week is not None:
            await on_week(index, len(awaiting))
        written.append(
            await compact_week(repositories, registry, project, pending, requester_id, terms)
        )
    return written
