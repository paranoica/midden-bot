from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass

from midden.bot.deps import Repositories
from midden.db.repositories import Project, ResearchFinding
from midden.llm.base import PromptKind, Tier
from midden.llm.manual import CallContext
from midden.llm.registry import DriverRegistry
from midden.prompts.research import build_check_prompt, parse_queries
from midden.research.base import Researcher, ResearchError

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class InvestigationResult:
    queries: tuple[str, ...]
    findings: tuple[ResearchFinding, ...]


EMPTY = InvestigationResult(queries=(), findings=())


async def investigate(
    repositories: Repositories,
    registry: DriverRegistry,
    researcher: Researcher,
    project: Project,
    requester_id: int,
    material: str,
    terms: Mapping[str, str],
) -> InvestigationResult:
    if researcher.source == "none" or not material.strip():
        return EMPTY

    prompt = build_check_prompt(project, material, terms)
    context = CallContext(
        requester_id=requester_id, kind=PromptKind.RESEARCH, project_id=project.id
    )
    driver = registry.for_tier(Tier.CHEAP, context)
    queries = parse_queries(await driver.complete(prompt))

    asked = {finding.query for finding in repositories.research.for_project(project.id)}
    fresh = [query for query in queries if query not in asked]
    if not fresh:
        return InvestigationResult(queries=tuple(queries), findings=())

    written: list[ResearchFinding] = []
    for query in fresh:
        try:
            found = await researcher.search(query)
        except ResearchError as error:
            logger.warning("research for %r failed: %s", query, error)
            continue

        for finding in found:
            written.append(
                repositories.research.add(
                    project_id=project.id,
                    query=finding.query,
                    title=finding.title,
                    url=finding.url,
                    snippet=finding.snippet,
                    source=finding.source,
                    added_by=requester_id,
                )
            )

    return InvestigationResult(queries=tuple(queries), findings=tuple(written))
