from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urlparse

from midden.bot.deps import Repositories
from midden.db.repositories import LinkPreview, Message

logger = logging.getLogger("midden.links")

URL_PATTERN = re.compile(r"https?://[^\s<>\"'\)\]]+", re.IGNORECASE)
ALLOWED_SCHEMES = frozenset({"http", "https"})
MAX_BYTES = 512_000
TIMEOUT_SECONDS = 8
EXCERPT_LIMIT = 500


@dataclass(frozen=True, slots=True)
class LinkContent:
    title: str | None
    excerpt: str | None


class _TitleAndFirstParagraph(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: str | None = None
        self.excerpt: str | None = None
        self._in_title = False
        self._in_paragraph = False
        self._buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "title" and self.title is None:
            self._in_title = True
        elif tag == "p" and self.excerpt is None:
            self._in_paragraph = True
            self._buffer = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "title" and self._in_title:
            self._in_title = False
        elif tag == "p" and self._in_paragraph:
            self._in_paragraph = False
            text = " ".join("".join(self._buffer).split())
            if text:
                self.excerpt = text[:EXCERPT_LIMIT]

    def handle_data(self, data: str) -> None:
        if self._in_title and self.title is None:
            cleaned = " ".join(data.split())
            if cleaned:
                self.title = cleaned
        elif self._in_paragraph:
            self._buffer.append(data)


def extract_urls(text: str) -> list[str]:
    found: list[str] = []
    for candidate in URL_PATTERN.findall(text):
        url = candidate.rstrip(".,;:!?")
        if urlparse(url).scheme.lower() in ALLOWED_SCHEMES and url not in found:
            found.append(url)
    return found


def parse_content(html: str) -> LinkContent:
    parser = _TitleAndFirstParagraph()
    parser.feed(html)
    parser.close()
    return LinkContent(title=parser.title, excerpt=parser.excerpt)


async def fetch_content(url: str) -> LinkContent:
    import aiohttp

    timeout = aiohttp.ClientTimeout(total=TIMEOUT_SECONDS)
    async with aiohttp.ClientSession(timeout=timeout) as session, session.get(url) as response:
        response.raise_for_status()
        payload = await response.content.read(MAX_BYTES)
    return parse_content(payload.decode("utf-8", errors="replace"))


async def enrich_message(
    repositories: Repositories,
    message: Message,
    fetcher: object | None = None,
) -> list[LinkPreview]:
    urls = extract_urls(message.text)
    if not urls:
        return []

    fetch = fetcher if callable(fetcher) else fetch_content
    stored: list[LinkPreview] = []
    for url in urls:
        try:
            content = await fetch(url)
        except Exception as error:
            logger.warning("link fetch failed for %s: %s", url, error)
            stored.append(repositories.links.add(message.id, url, error=str(error)[:200]))
            continue

        stored.append(
            repositories.links.add(message.id, url, title=content.title, excerpt=content.excerpt)
        )
    return stored
