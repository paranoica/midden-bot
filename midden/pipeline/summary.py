from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from midden.bot.deps import Repositories
from midden.db.repositories import Project, Summary
from midden.llm.base import PromptKind, Tier
from midden.llm.manual import CallContext
from midden.llm.registry import DriverRegistry
from midden.prompts.summary import build_summary_prompt


@dataclass(frozen=True, slots=True)
class SummaryResult:
    summary: Summary | None
    empty: bool


async def produce_summary(
    repositories: Repositories,
    registry: DriverRegistry,
    project: Project,
    requester_id: int,
    up_to_id: int | None = None,
    terms: Mapping[str, str] | None = None,
) -> SummaryResult:
    messages = repositories.messages.raw_log(project.id, up_to_id=up_to_id)
    if not messages:
        return SummaryResult(summary=None, empty=True)

    prompt, pin = build_summary_prompt(
        project=project,
        compacts=[],
        messages=messages,
        transcripts={},
        terms=terms or {},
    )
    context = CallContext(
        requester_id=requester_id,
        kind=PromptKind.SUMMARY,
        project_id=project.id,
        pin=pin,
    )
    driver = registry.for_tier(Tier.ANALYTIC, context)
    body = await driver.complete(prompt)

    summary = repositories.summaries.add(
        project_id=project.id,
        body=body,
        based_on_compacts=pin.encode(),
        based_on_msg_to=pin.msg_id_to,
        model=driver.model,
    )
    return SummaryResult(summary=summary, empty=False)
