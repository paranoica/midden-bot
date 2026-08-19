from __future__ import annotations

from dataclasses import dataclass

from midden.bot.deps import Repositories
from midden.db.repositories import Project, ProjectExistsError
from midden.pipeline.capture import file_pending


@dataclass(frozen=True, slots=True)
class SwitchResult:
    project: Project
    filed: int


class ProjectNameTakenError(RuntimeError):
    pass


class UnknownProjectError(RuntimeError):
    pass


def create_project(repositories: Repositories, user_id: int, name: str) -> SwitchResult:
    cleaned = name.strip()
    if not cleaned:
        raise ValueError("project name must not be empty")

    try:
        project = repositories.projects.create(cleaned)
    except ProjectExistsError as error:
        raise ProjectNameTakenError(cleaned) from error

    return _switch_to(repositories, user_id, project)


def switch_project(repositories: Repositories, user_id: int, project_id: int) -> SwitchResult:
    project = repositories.projects.get(project_id)
    if project is None:
        raise UnknownProjectError(str(project_id))

    return _switch_to(repositories, user_id, project)


def switch_by_name(repositories: Repositories, user_id: int, name: str) -> SwitchResult:
    project = repositories.projects.find_by_name(name.strip())
    if project is None:
        raise UnknownProjectError(name)

    return _switch_to(repositories, user_id, project)


def unarchive_by_name(repositories: Repositories, user_id: int, name: str) -> SwitchResult:
    project = repositories.projects.find_by_name(name.strip())
    if project is None:
        raise UnknownProjectError(name)

    repositories.projects.activate(project.id)
    restored = repositories.projects.get(project.id)
    if restored is None:
        raise UnknownProjectError(name)

    return _switch_to(repositories, user_id, restored)


def archive_current(repositories: Repositories, user_id: int) -> Project | None:
    project_id = repositories.current.get(user_id)
    if project_id is None:
        return None

    project = repositories.projects.get(project_id)
    if project is None:
        return None

    repositories.projects.archive(project.id)
    repositories.current.clear_for_project(project.id)
    return project


def _switch_to(repositories: Repositories, user_id: int, project: Project) -> SwitchResult:
    repositories.current.set(user_id, project.id)
    filed = file_pending(repositories, user_id, project.id)
    return SwitchResult(project=project, filed=filed)
