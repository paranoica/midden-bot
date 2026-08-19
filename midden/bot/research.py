from __future__ import annotations

import asyncio
from urllib.parse import urlparse

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from midden.bot import texts
from midden.bot.deps import Repositories
from midden.db.repositories import ResearchFinding

SEPARATOR = "|"
MANUAL_SOURCE = "человек"


def parse_fact(raw: str) -> tuple[str, str, str] | None:
    parts = [part.strip() for part in raw.split(SEPARATOR)]
    if len(parts) < 3:
        return None

    url, title, snippet = parts[0], parts[1], SEPARATOR.join(parts[2:]).strip()
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None
    if not title or not snippet:
        return None
    return url, title, snippet


def build_router() -> Router:
    router = Router(name="research")

    @router.message(Command("fact"))
    async def handle_fact(
        message: Message, command: CommandObject, author_id: int, repos: Repositories
    ) -> None:
        project_id = repos.current.get(author_id)
        project = repos.projects.get(project_id) if project_id is not None else None
        if project is None:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        parsed = parse_fact(command.args or "")
        if parsed is None:
            await message.answer(texts.FACT_USAGE)
            return

        url, title, snippet = parsed
        finding: ResearchFinding = await asyncio.to_thread(
            repos.research.add,
            project.id,
            title,
            title,
            url,
            snippet,
            MANUAL_SOURCE,
            author_id,
        )
        await message.answer(texts.FACT_STORED.format(number=finding.id, title=finding.title))

    @router.message(Command("facts"))
    async def handle_facts(message: Message, author_id: int, repos: Repositories) -> None:
        project_id = repos.current.get(author_id)
        project = repos.projects.get(project_id) if project_id is not None else None
        if project is None:
            await message.answer(texts.NO_CURRENT_PROJECT)
            return

        findings = await asyncio.to_thread(repos.research.for_project, project.id)
        if not findings:
            await message.answer(texts.FACTS_EMPTY)
            return

        lines = [
            f"{finding.id}. {finding.title}\n{finding.url}\n"
            f"(источник: {finding.source}, получено {finding.retrieved_at[:10]})"
            for finding in findings
        ]
        await message.answer(texts.FACTS_HEADER + "\n\n" + "\n\n".join(lines))

    return router
