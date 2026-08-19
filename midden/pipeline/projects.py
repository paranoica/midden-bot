from __future__ import annotations

import re
from dataclasses import dataclass

from midden.bot.deps import Repositories
from midden.db.repositories import Project, ProjectExistsError
from midden.pipeline.capture import file_pending


@dataclass(frozen=True, slots=True)
class SwitchResult:
    project: Project
    filed: int


MAX_NAME_LENGTH = 64
FORBIDDEN_NAME_PATTERN = re.compile(r"[/\\\x00-\x1f\x7f]")
RESERVED_NAMES = frozenset({".", ".."})


class ProjectNameTakenError(RuntimeError):
    pass


class ProjectDeletedError(RuntimeError):
    pass


class InvalidProjectNameError(ValueError):
    pass


def validate_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not cleaned:
        raise InvalidProjectNameError("project name must not be empty")
    if len(cleaned) > MAX_NAME_LENGTH:
        raise InvalidProjectNameError(f"project name must be at most {MAX_NAME_LENGTH} characters")
    if FORBIDDEN_NAME_PATTERN.search(cleaned):
        raise InvalidProjectNameError(
            "project name must not contain path separators or control characters"
        )
    if cleaned in RESERVED_NAMES:
        raise InvalidProjectNameError("project name is reserved")
    return cleaned


class UnknownProjectError(RuntimeError):
    pass


def create_project(repositories: Repositories, user_id: int, name: str) -> SwitchResult:
    cleaned = validate_name(name)

    try:
        project = repositories.projects.create(cleaned)
    except ProjectExistsError as error:
        clashing = repositories.projects.find_by_name(cleaned)
        if clashing is not None and repositories.projects.is_deleted(clashing.id):
            raise ProjectDeletedError(cleaned) from error
        raise ProjectNameTakenError(cleaned) from error

    return _switch_to(repositories, user_id, project)


def switch_project(repositories: Repositories, user_id: int, project_id: int) -> SwitchResult:
    project = repositories.projects.get(project_id)
    if project is None or repositories.projects.is_deleted(project.id):
        raise UnknownProjectError(str(project_id))

    return _switch_to(repositories, user_id, project)


def switch_by_name(repositories: Repositories, user_id: int, name: str) -> SwitchResult:
    project = _living(repositories, name)
    return _switch_to(repositories, user_id, project)


def unarchive_by_name(repositories: Repositories, user_id: int, name: str) -> SwitchResult:
    project = _living(repositories, name)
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


def delete_by_name(repositories: Repositories, user_id: int, name: str) -> Project:
    project = _living(repositories, name)

    repositories.projects.delete(project.id, user_id)
    repositories.current.clear_for_project(project.id)
    return project


def restore_by_name(repositories: Repositories, user_id: int, name: str) -> SwitchResult:
    project = repositories.projects.find_by_name(name.strip())
    if project is None or not repositories.projects.is_deleted(project.id):
        raise UnknownProjectError(name)

    repositories.projects.restore(project.id)
    restored = repositories.projects.get(project.id)
    if restored is None:
        raise UnknownProjectError(name)

    return _switch_to(repositories, user_id, restored)


def _living(repositories: Repositories, name: str) -> Project:
    project = repositories.projects.find_by_name(name.strip())
    if project is None or repositories.projects.is_deleted(project.id):
        raise UnknownProjectError(name)

    return project


def _switch_to(repositories: Repositories, user_id: int, project: Project) -> SwitchResult:
    repositories.current.set(user_id, project.id)
    filed = file_pending(repositories, user_id, project.id)
    return SwitchResult(project=project, filed=filed)
