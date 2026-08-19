from __future__ import annotations

from dataclasses import dataclass

from midden.bot.deps import Repositories
from midden.db.repositories import Compact, Project
from midden.llm.base import PromptKind, Tier
from midden.llm.manual import CallContext
from midden.llm.registry import DriverRegistry
from midden.prompts.terms import build_terms_prompt, parse_terms


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    compacts_processed: int
    terms_added: int


def compacts_awaiting_terms(repositories: Repositories, project: Project) -> list[Compact]:
    done = repositories.terms.extracted_compacts(project.id)
    return [
        compact
        for compact in repositories.compacts.for_project(project.id)
        if compact.id not in done
    ]


async def extract_pending_terms(
    repositories: Repositories,
    registry: DriverRegistry,
    project: Project,
    requester_id: int,
) -> ExtractionResult:
    processed = 0
    added = 0
    for compact in compacts_awaiting_terms(repositories, project):
        known = repositories.terms.lexicon(project.id)
        prompt = build_terms_prompt(project, compact.body, known)
        context = CallContext(
            requester_id=requester_id,
            kind=PromptKind.TERMS,
            project_id=project.id,
        )
        driver = registry.for_tier(Tier.CHEAP, context)
        found = parse_terms(await driver.complete(prompt))

        for term, meaning in found.items():
            if term in known:
                continue
            repositories.terms.add(project.id, term, meaning, compact.msg_id_from)
            added += 1

        repositories.terms.mark_extracted(compact.id, driver.model, len(found))
        processed += 1

    return ExtractionResult(compacts_processed=processed, terms_added=added)
