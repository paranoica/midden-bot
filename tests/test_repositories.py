from __future__ import annotations

import sqlite3

import pytest

from midden.db.repositories import (
    SEARCH_LIMIT,
    CurrentProjectRepository,
    MessageRepository,
    ProjectExistsError,
    ProjectRepository,
    ProjectStatus,
)


def test_creating_a_project_makes_it_findable_and_active(projects: ProjectRepository) -> None:
    created = projects.create("Мидден")

    assert created.status is ProjectStatus.ACTIVE
    assert projects.get(created.id) == created
    assert projects.find_by_name("мидден") == created


def test_duplicate_project_name_is_rejected_ignoring_case(projects: ProjectRepository) -> None:
    projects.create("Мидден")

    with pytest.raises(ProjectExistsError):
        projects.create("МИДДЕН")


def test_archived_projects_leave_the_active_list(projects: ProjectRepository) -> None:
    kept = projects.create("kept")
    dropped = projects.create("dropped")

    projects.archive(dropped.id)

    assert projects.list_active() == [kept]
    assert projects.get(dropped.id) is not None


def test_raw_log_is_ordered_and_excludes_hidden(
    projects: ProjectRepository, messages: MessageRepository
) -> None:
    project = projects.create("midden")
    first = messages.add(project.id, "alpha", 111, "first")
    second = messages.add(project.id, "beta", 222, "second")
    third = messages.add(project.id, "alpha", 111, "third")

    messages.hide(second.id)
    log = messages.raw_log(project.id)

    assert [message.id for message in log] == [first.id, third.id]
    assert [message.text for message in log] == ["first", "third"]


def test_raw_log_can_start_after_a_message_id(
    projects: ProjectRepository, messages: MessageRepository
) -> None:
    project = projects.create("midden")
    first = messages.add(project.id, "alpha", 111, "first")
    second = messages.add(project.id, "beta", 222, "second")

    assert [message.id for message in messages.raw_log(project.id, after_id=first.id)] == [
        second.id
    ]


def test_messages_cannot_be_rewritten_through_the_repository() -> None:
    assert not hasattr(MessageRepository, "update")
    assert not hasattr(MessageRepository, "delete")


def test_hidden_message_row_survives(
    projects: ProjectRepository, messages: MessageRepository
) -> None:
    project = projects.create("midden")
    message = messages.add(project.id, "alpha", 111, "typo")

    messages.hide(message.id)

    assert messages.raw_log(project.id) == []
    assert messages.max_id(project.id) == message.id


def test_search_and_recent_ignore_hidden_and_keep_order(
    projects: ProjectRepository, messages: MessageRepository
) -> None:
    project = projects.create("midden")
    messages.add(project.id, "alpha", 111, "нужен агент для идей")
    noise = messages.add(project.id, "beta", 222, "нужен обед")
    messages.add(project.id, "alpha", 111, "агент должен пережёвывать")
    messages.hide(noise.id)

    found = messages.search(project.id, "АГЕНТ")
    recent = messages.recent(project.id, 2)

    assert [message.text for message in found] == [
        "нужен агент для идей",
        "агент должен пережёвывать",
    ]
    assert [message.text for message in recent] == [
        "нужен агент для идей",
        "агент должен пережёвывать",
    ]


def test_last_by_author_is_scoped_to_that_author(
    projects: ProjectRepository, messages: MessageRepository
) -> None:
    project = projects.create("midden")
    messages.add(project.id, "alpha", 111, "alpha first")
    beta = messages.add(project.id, "beta", 222, "beta only")
    alpha_last = messages.add(project.id, "alpha", 111, "alpha last")

    assert messages.last_by_author(project.id, 111) == alpha_last
    assert messages.last_by_author(project.id, 222) == beta
    assert messages.last_by_author(project.id, 333) is None


def test_current_project_pointer_is_per_user(
    projects: ProjectRepository, current_projects: CurrentProjectRepository
) -> None:
    first = projects.create("first")
    second = projects.create("second")

    current_projects.set(111, first.id)
    current_projects.set(222, second.id)
    current_projects.set(111, second.id)

    assert current_projects.get(111) == second.id
    assert current_projects.get(222) == second.id
    assert current_projects.get(333) is None


def test_pointer_cannot_reference_a_missing_project(
    current_projects: CurrentProjectRepository,
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        current_projects.set(111, 999)


def test_search_matches_cyrillic_case_insensitively_through_the_index(
    projects: ProjectRepository, messages: MessageRepository
) -> None:
    project = projects.create("midden")
    messages.add(project.id, "мито", 111, "Нужен АГЕНТ для идей")

    assert [m.text for m in messages.search(project.id, "агент")] == ["Нужен АГЕНТ для идей"]
    assert [m.text for m in messages.search(project.id, "АГЕНТ")] == ["Нужен АГЕНТ для идей"]
    assert messages.search(project.id, "робот") == []


@pytest.mark.parametrize("needle", ['кавычка" внутри', "звёздочка*", "минус-слово", "  "])
def test_search_never_lets_punctuation_become_query_syntax(
    projects: ProjectRepository, messages: MessageRepository, needle: str
) -> None:
    project = projects.create("midden")
    messages.add(project.id, "мито", 111, "обычная запись без ничего особенного")

    assert messages.search(project.id, needle) == []


def test_search_matches_by_prefix(projects: ProjectRepository, messages: MessageRepository) -> None:
    project = projects.create("midden")
    messages.add(project.id, "мито", 111, "нужен агент для идей")

    assert len(messages.search(project.id, "аген")) == 1
    assert messages.search(project.id, "гент") == []


def test_search_is_scoped_to_the_project(
    projects: ProjectRepository, messages: MessageRepository
) -> None:
    first = projects.create("first")
    second = projects.create("second")
    messages.add(first.id, "мито", 111, "общее слово тут")
    messages.add(second.id, "мито", 111, "общее слово там")

    assert [m.text for m in messages.search(first.id, "общее")] == ["общее слово тут"]


def test_search_is_bounded(projects: ProjectRepository, messages: MessageRepository) -> None:
    project = projects.create("midden")
    for index in range(SEARCH_LIMIT + 20):
        messages.add(project.id, "мито", 111, f"повторяющееся слово запись {index}")

    assert len(messages.search(project.id, "повторяющееся")) == SEARCH_LIMIT
    assert len(messages.search(project.id, "повторяющееся", limit=5)) == 5
