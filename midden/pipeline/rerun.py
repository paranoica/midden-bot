from __future__ import annotations

from dataclasses import dataclass

from midden.bot.deps import Repositories
from midden.db.repositories import ManualRequest
from midden.llm.base import PromptKind
from midden.llm.registry import DriverRegistry
from midden.pipeline.summary import produce_summary


@dataclass(frozen=True, slots=True)
class RerunResult:
    requester_id: int
    body: str | None
    project_name: str | None


class UnsupportedRerunError(RuntimeError):
    pass


async def rerun(
    repositories: Repositories, registry: DriverRegistry, request: ManualRequest
) -> RerunResult:
    if request.kind != PromptKind.SUMMARY.value:
        raise UnsupportedRerunError(request.kind)
    if request.project_id is None:
        raise UnsupportedRerunError("request has no project")

    project = repositories.projects.get(request.project_id)
    if project is None:
        raise UnsupportedRerunError("project is gone")

    result = await produce_summary(
        repositories,
        registry,
        project,
        requester_id=request.requester_id,
        up_to_id=request.pin_msg_id_to,
    )
    body = result.summary.body if result.summary is not None else None
    return RerunResult(requester_id=request.requester_id, body=body, project_name=project.name)
