from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from midden.bot.deps import Repositories
from midden.db.repositories import ManualRequest, Project
from midden.llm.base import PromptKind
from midden.llm.registry import DriverRegistry
from midden.pipeline.gaps import find_gaps
from midden.pipeline.summary import produce_summary
from midden.pipeline.terms import extract_pending_terms
from midden.pipeline.views import produce_view
from midden.prompts.views import View
from midden.research.base import Researcher


@dataclass(frozen=True, slots=True)
class RerunResult:
    requester_id: int
    body: str | None
    project_name: str | None
    kind: str


class UnsupportedRerunError(RuntimeError):
    pass


async def _rerun_summary(
    repositories: Repositories,
    registry: DriverRegistry,
    project: Project,
    request: ManualRequest,
    researcher: Researcher | None,
) -> str | None:
    result = await produce_summary(
        repositories,
        registry,
        project,
        requester_id=request.requester_id,
        up_to_id=request.pin_msg_id_to or None,
        research_up_to_id=request.pin_research_id_to,
        researcher=researcher,
    )
    return result.summary.body if result.summary is not None else None


async def _rerun_gaps(
    repositories: Repositories,
    registry: DriverRegistry,
    project: Project,
    request: ManualRequest,
    _researcher: Researcher | None,
) -> str | None:
    result = await find_gaps(
        repositories,
        registry,
        project,
        requester_id=request.requester_id,
        up_to_id=request.pin_msg_id_to or None,
        research_up_to_id=request.pin_research_id_to,
    )
    return result.body


async def _rerun_view(
    repositories: Repositories,
    registry: DriverRegistry,
    project: Project,
    request: ManualRequest,
    _researcher: Researcher | None,
) -> str | None:
    _, _, variant = request.kind.partition(":")
    try:
        view = View(variant)
    except ValueError as error:
        raise UnsupportedRerunError(request.kind) from error

    result = await produce_view(
        repositories,
        registry,
        project,
        view,
        requester_id=request.requester_id,
        up_to_id=request.pin_msg_id_to or None,
        research_up_to_id=request.pin_research_id_to,
    )
    return result.body


async def _rerun_compact(
    repositories: Repositories,
    registry: DriverRegistry,
    project: Project,
    request: ManualRequest,
    researcher: Researcher | None,
) -> str | None:
    await produce_summary(
        repositories,
        registry,
        project,
        requester_id=request.requester_id,
        up_to_id=request.pin_msg_id_to or None,
        research_up_to_id=request.pin_research_id_to,
        researcher=researcher,
    )
    return None


async def _rerun_terms(
    repositories: Repositories,
    registry: DriverRegistry,
    project: Project,
    request: ManualRequest,
    _researcher: Researcher | None,
) -> str | None:
    await extract_pending_terms(repositories, registry, project, request.requester_id)
    return None


Rerunner = Callable[
    [Repositories, DriverRegistry, Project, ManualRequest, "Researcher | None"],
    Awaitable[str | None],
]

RERUNNERS: dict[str, Rerunner] = {
    PromptKind.SUMMARY.value: _rerun_summary,
    PromptKind.COMPACT.value: _rerun_compact,
    PromptKind.GAPS.value: _rerun_gaps,
    PromptKind.VIEW.value: _rerun_view,
    PromptKind.TERMS.value: _rerun_terms,
    PromptKind.RESEARCH.value: _rerun_summary,
}


def rerunner_for(kind: str) -> Rerunner | None:
    base, _, _ = kind.partition(":")
    return RERUNNERS.get(base)


async def rerun(
    repositories: Repositories,
    registry: DriverRegistry,
    request: ManualRequest,
    researcher: Researcher | None = None,
) -> RerunResult:
    runner = rerunner_for(request.kind)
    if runner is None:
        raise UnsupportedRerunError(request.kind)
    if request.project_id is None:
        raise UnsupportedRerunError("request has no project")

    project = repositories.projects.get(request.project_id)
    if project is None:
        raise UnsupportedRerunError("project is gone")

    body = await runner(repositories, registry, project, request, researcher)
    return RerunResult(
        requester_id=request.requester_id,
        body=body,
        project_name=project.name,
        kind=request.kind,
    )
