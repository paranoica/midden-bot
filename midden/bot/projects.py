from __future__ import annotations

import asyncio

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from midden.bot import texts
from midden.bot.delivery import announce
from midden.bot.deps import Repositories
from midden.config import Config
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
from midden.pipeline.transcribe import transcribe_pending
from midden.transcribe.base import Transcriber

CALLBACK_PREFIX = "use:"


def _picker(repos: Repositories, current_id: int | None) -> InlineKeyboardMarkup | None:
    projects = repos.projects.list_active()
    if not projects:
        return None

    rows = [
        [
            InlineKeyboardButton(
                text=f"• {project.name}" if project.id == current_id else project.name,
                callback_data=f"{CALLBACK_PREFIX}{project.id}",
            )
        ]
        for project in projects
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _switched_text(name: str, filed: int) -> str:
    switched = texts.PROJECT_SWITCHED.format(name=name)
    if filed == 0:
        return switched
    return f"{switched}\n{texts.PENDING_FILED.format(count=filed)}"


def build_router() -> Router:
    router = Router(name="projects")

    @router.message(Command("new"))
    async def handle_new(
        message: Message,
        command: CommandObject,
        author_id: int,
        repos: Repositories,
        transcriber: Transcriber,
        config: Config,
    ) -> None:
        name = (command.args or "").strip()
        if not name:
            await message.answer(texts.PROJECT_NAME_REQUIRED)
            return

        try:
            result = await asyncio.to_thread(create_project, repos, author_id, name)
        except ProjectNameTakenError:
            await message.answer(texts.PROJECT_EXISTS.format(name=name))
            return
        except ProjectDeletedError:
            await message.answer(texts.PROJECT_ALREADY_DELETED.format(name=name))
            return
        except InvalidProjectNameError:
            await message.answer(texts.PROJECT_NAME_INVALID)
            return

        created = texts.PROJECT_CREATED.format(name=result.project.name)
        if result.filed:
            created = f"{created}\n{texts.PENDING_FILED.format(count=result.filed)}"
        await message.answer(created)
        if result.filed:
            await transcribe_pending(repos, transcriber, config.audio_dir)

    @router.message(Command("use"))
    async def handle_use(
        message: Message,
        command: CommandObject,
        author_id: int,
        repos: Repositories,
        transcriber: Transcriber,
        config: Config,
    ) -> None:
        name = (command.args or "").strip()
        if name:
            try:
                result = await asyncio.to_thread(switch_by_name, repos, author_id, name)
            except UnknownProjectError:
                await message.answer(texts.PROJECT_NOT_FOUND.format(name=name))
                return
            await message.answer(_switched_text(result.project.name, result.filed))
            if result.filed:
                await transcribe_pending(repos, transcriber, config.audio_dir)
            return

        current_id = repos.current.get(author_id)
        keyboard = _picker(repos, current_id)
        if keyboard is None:
            await message.answer(texts.NO_PROJECTS)
            return

        current = repos.projects.get(current_id) if current_id is not None else None
        prompt = (
            texts.PICK_PROJECT_CURRENT.format(name=current.name)
            if current is not None
            else texts.PICK_PROJECT
        )
        await message.answer(prompt, reply_markup=keyboard)

    @router.message(Command("unarchive"))
    async def handle_unarchive(
        message: Message, command: CommandObject, author_id: int, repos: Repositories
    ) -> None:
        name = (command.args or "").strip()
        if not name:
            await message.answer(texts.UNARCHIVE_USAGE)
            return

        try:
            result = await asyncio.to_thread(unarchive_by_name, repos, author_id, name)
        except UnknownProjectError:
            await message.answer(texts.PROJECT_NOT_FOUND.format(name=name))
            return

        await message.answer(texts.PROJECT_UNARCHIVED.format(name=result.project.name))

    @router.message(Command("delete"))
    async def handle_delete(
        message: Message,
        command: CommandObject,
        author: str,
        author_id: int,
        repos: Repositories,
        config: Config,
    ) -> None:
        name = (command.args or "").strip()
        if not name:
            await message.answer(texts.DELETE_USAGE)
            return

        try:
            project = await asyncio.to_thread(delete_by_name, repos, author_id, name)
        except UnknownProjectError:
            await message.answer(texts.PROJECT_NOT_FOUND.format(name=name))
            return

        await message.answer(texts.PROJECT_DELETED.format(name=project.name))

        if message.bot is not None:
            await announce(
                message.bot,
                config.authors,
                author_id,
                texts.PROJECT_DELETED_BY_OTHER.format(author=author, name=project.name),
            )

    @router.message(Command("undelete"))
    async def handle_undelete(
        message: Message,
        command: CommandObject,
        author_id: int,
        repos: Repositories,
        transcriber: Transcriber,
        config: Config,
    ) -> None:
        name = (command.args or "").strip()
        if not name:
            await message.answer(texts.UNDELETE_USAGE)
            return

        try:
            result = await asyncio.to_thread(restore_by_name, repos, author_id, name)
        except UnknownProjectError:
            await message.answer(texts.UNDELETE_UNKNOWN.format(name=name))
            return

        await message.answer(texts.PROJECT_RESTORED.format(name=result.project.name))
        if result.filed:
            await transcribe_pending(repos, transcriber, config.audio_dir)

    @router.callback_query(F.data.startswith(CALLBACK_PREFIX))
    async def handle_pick(
        query: CallbackQuery,
        author_id: int,
        repos: Repositories,
        transcriber: Transcriber,
        config: Config,
    ) -> None:
        raw = (query.data or "").removeprefix(CALLBACK_PREFIX)
        try:
            result = await asyncio.to_thread(switch_project, repos, author_id, int(raw))
        except ValueError, UnknownProjectError:
            await query.answer()
            return

        if isinstance(query.message, Message):
            await query.message.answer(_switched_text(result.project.name, result.filed))
        if result.filed:
            await transcribe_pending(repos, transcriber, config.audio_dir)
        await query.answer()

    @router.message(Command("archive"))
    async def handle_archive(message: Message, author_id: int, repos: Repositories) -> None:
        project = await asyncio.to_thread(archive_current, repos, author_id)
        if project is None:
            await message.answer(texts.NO_PROJECTS)
            return

        await message.answer(texts.PROJECT_ARCHIVED.format(name=project.name))

    return router
