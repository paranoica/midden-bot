from __future__ import annotations

from typing import Any, cast

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import TelegramMethod

from midden.bot.delivery import announce
from midden.bot.deps import Repositories
from midden.pipeline.capture import capture_text
from midden.pipeline.projects import (
    InvalidProjectNameError,
    ProjectDeletedError,
    ProjectNameTakenError,
    UnknownProjectError,
    archive_current,
    create_project,
    delete_by_name,
    restore_by_name,
    switch_by_name,
    switch_project,
    unarchive_by_name,
)

ALPHA = 111
BETA = 222


def test_new_project_becomes_the_creators_current_project(repositories: Repositories) -> None:
    result = create_project(repositories, ALPHA, "Мидден")

    assert result.project.name == "Мидден"
    assert repositories.current.get(ALPHA) == result.project.id


def test_new_project_does_not_touch_another_users_pointer(repositories: Repositories) -> None:
    first = create_project(repositories, ALPHA, "first").project
    create_project(repositories, BETA, "second")

    assert repositories.current.get(ALPHA) == first.id


def test_duplicate_name_is_refused_ignoring_case(repositories: Repositories) -> None:
    create_project(repositories, ALPHA, "Мидден")

    with pytest.raises(ProjectNameTakenError):
        create_project(repositories, BETA, "МИДДЕН")


def test_blank_name_is_refused(repositories: Repositories) -> None:
    with pytest.raises(InvalidProjectNameError, match="empty"):
        create_project(repositories, ALPHA, "   ")


def test_project_name_is_stored_trimmed(repositories: Repositories) -> None:
    result = create_project(repositories, ALPHA, "  midden  ")

    assert result.project.name == "midden"


def test_switching_to_an_unknown_project_is_refused(repositories: Repositories) -> None:
    with pytest.raises(UnknownProjectError):
        switch_project(repositories, ALPHA, 999)


def test_archiving_hides_the_project_from_the_picker_but_keeps_everything(
    repositories: Repositories,
) -> None:
    project = create_project(repositories, ALPHA, "dead end").project
    capture_text(repositories, ALPHA, "alpha", "мысль, которая никуда не пошла")

    archived = archive_current(repositories, ALPHA)

    assert archived is not None
    assert repositories.projects.list_active() == []
    assert repositories.projects.get(project.id) is not None
    assert len(repositories.messages.raw_log(project.id)) == 1


def test_archiving_clears_the_pointer_so_later_thoughts_are_held(
    repositories: Repositories,
) -> None:
    create_project(repositories, ALPHA, "dead end")
    archive_current(repositories, ALPHA)

    result = capture_text(repositories, ALPHA, "alpha", "новая мысль")

    assert result.held is True


def test_archiving_without_a_current_project_is_a_no_op(repositories: Repositories) -> None:
    assert archive_current(repositories, ALPHA) is None


def test_switching_back_to_an_archived_project_by_id_still_works(
    repositories: Repositories,
) -> None:
    project = create_project(repositories, ALPHA, "dead end").project
    archive_current(repositories, ALPHA)

    result = switch_project(repositories, ALPHA, project.id)

    assert result.project.id == project.id


def test_use_by_name_reaches_an_archived_project(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "dead end").project
    archive_current(repositories, ALPHA)

    result = switch_by_name(repositories, ALPHA, "DEAD END")

    assert result.project.id == project.id
    assert repositories.current.get(ALPHA) == project.id


def test_unarchive_brings_a_project_back_to_the_picker(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "dead end").project
    archive_current(repositories, ALPHA)

    result = unarchive_by_name(repositories, ALPHA, "dead end")

    assert result.project.id == project.id
    assert [p.id for p in repositories.projects.list_active()] == [project.id]
    assert repositories.current.get(ALPHA) == project.id


def test_archiving_is_reversible_and_loses_nothing(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "dead end").project
    capture_text(repositories, ALPHA, "мито", "мысль до архива")
    archive_current(repositories, ALPHA)

    unarchive_by_name(repositories, ALPHA, "dead end")

    assert [m.text for m in repositories.messages.raw_log(project.id)] == ["мысль до архива"]


def test_unknown_name_is_refused(repositories: Repositories) -> None:
    with pytest.raises(UnknownProjectError):
        switch_by_name(repositories, ALPHA, "такого нет")
    with pytest.raises(UnknownProjectError):
        unarchive_by_name(repositories, ALPHA, "такого нет")


@pytest.mark.parametrize(
    "name",
    ["../../escape", "..", ".", "a/b", "a\\b", "back\x00door", "x" * 65],
)
def test_dangerous_project_names_are_refused(repositories: Repositories, name: str) -> None:
    with pytest.raises(InvalidProjectNameError):
        create_project(repositories, ALPHA, name)


def test_whitespace_inside_a_name_is_collapsed(repositories: Repositories) -> None:
    result = create_project(repositories, ALPHA, "  склад   по   фоткам  ")

    assert result.project.name == "склад по фоткам"


def test_a_newline_in_a_name_collapses_instead_of_reaching_a_filename(
    repositories: Repositories,
) -> None:
    result = create_project(repositories, ALPHA, "склад\nпо фоткам")

    assert result.project.name == "склад по фоткам"


def test_deleting_a_project_hides_it_from_everyone(repositories: Repositories) -> None:
    create_project(repositories, ALPHA, "мусор")
    found = repositories.projects.find_by_name("мусор")
    assert found is not None
    repositories.current.set(BETA, found.id)

    deleted = delete_by_name(repositories, ALPHA, "мусор")

    assert deleted.name == "мусор"
    assert repositories.projects.list_active() == []
    assert repositories.current.get(ALPHA) is None
    assert repositories.current.get(BETA) is None


def test_a_deleted_project_keeps_every_row(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "мусор").project
    repositories.messages.add(project.id, "мито", ALPHA, "мысль")

    delete_by_name(repositories, ALPHA, "мусор")

    assert len(repositories.messages.raw_log(project.id)) == 1
    assert repositories.projects.get(project.id) is not None


def test_a_deleted_project_cannot_be_selected_or_unarchived(repositories: Repositories) -> None:
    create_project(repositories, ALPHA, "мусор")
    delete_by_name(repositories, ALPHA, "мусор")

    with pytest.raises(UnknownProjectError):
        switch_by_name(repositories, BETA, "мусор")
    with pytest.raises(UnknownProjectError):
        unarchive_by_name(repositories, BETA, "мусор")


def test_a_deleted_name_is_not_quietly_reusable(repositories: Repositories) -> None:
    create_project(repositories, ALPHA, "мусор")
    delete_by_name(repositories, ALPHA, "мусор")

    with pytest.raises(ProjectDeletedError):
        create_project(repositories, ALPHA, "мусор")


def test_undelete_brings_the_project_back_with_its_log(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "мусор").project
    repositories.messages.add(project.id, "мито", ALPHA, "мысль")
    delete_by_name(repositories, ALPHA, "мусор")

    result = restore_by_name(repositories, BETA, "мусор")

    assert result.project.id == project.id
    assert repositories.projects.list_active() == [result.project]
    assert repositories.current.get(BETA) == project.id
    assert len(repositories.messages.raw_log(project.id)) == 1


def test_undelete_refuses_a_project_that_was_never_deleted(repositories: Repositories) -> None:
    create_project(repositories, ALPHA, "живой")

    with pytest.raises(UnknownProjectError):
        restore_by_name(repositories, ALPHA, "живой")


def test_undelete_does_not_quietly_unarchive(repositories: Repositories) -> None:
    create_project(repositories, ALPHA, "мусор")
    archive_current(repositories, ALPHA)
    delete_by_name(repositories, ALPHA, "мусор")

    restored = restore_by_name(repositories, ALPHA, "мусор").project

    assert repositories.projects.get(restored.id) is not None
    assert repositories.projects.list_active() == []
    assert switch_by_name(repositories, BETA, "мусор").project.id == restored.id


class Recorder:
    def __init__(self, refusing: set[int] | None = None) -> None:
        self.sent: list[tuple[int, str]] = []
        self.refusing = refusing or set()

    async def send_message(self, chat_id: int, text: str) -> None:
        if chat_id in self.refusing:
            raise TelegramNetworkError(method=cast(TelegramMethod[Any], None), message="no chat")
        self.sent.append((chat_id, text))


async def test_a_deletion_is_announced_to_everyone_but_the_one_who_did_it() -> None:
    bot = Recorder()

    reached = await announce(
        cast(Bot, bot), {ALPHA: "мито", BETA: "клоун", 333: "третий"}, ALPHA, "убрал"
    )

    assert reached == 2
    assert [chat for chat, _ in bot.sent] == [BETA, 333]


async def test_an_author_the_bot_cannot_reach_does_not_break_the_announcement() -> None:
    bot = Recorder(refusing={BETA})

    reached = await announce(
        cast(Bot, bot), {ALPHA: "мито", BETA: "клоун", 333: "третий"}, ALPHA, "убрал"
    )

    assert reached == 1
    assert [chat for chat, _ in bot.sent] == [333]
