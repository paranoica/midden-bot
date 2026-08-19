from __future__ import annotations

import ipaddress
import logging
import re
import socket
from collections.abc import Awaitable, Callable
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
MAX_URLS_PER_MESSAGE = 5
MAX_REDIRECTS = 3


class UnsafeUrlError(ValueError):
    pass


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


def _reject_non_public(host: str) -> None:
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError as error:
        raise UnsafeUrlError(f"cannot resolve {host}") from error

    for info in infos:
        address = ipaddress.ip_address(str(info[4][0]))
        if (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
            or address.is_multicast
            or address.is_unspecified
        ):
            raise UnsafeUrlError(f"refusing to fetch a non-public address: {address}")


def ensure_public(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise UnsafeUrlError(f"unsupported scheme: {parsed.scheme!r}")
    if not parsed.hostname:
        raise UnsafeUrlError("url has no host")

    _reject_non_public(parsed.hostname)
    return url


def parse_content(html: str) -> LinkContent:
    parser = _TitleAndFirstParagraph()
    parser.feed(html)
    parser.close()
    return LinkContent(title=parser.title, excerpt=parser.excerpt)


async def fetch_content(url: str) -> LinkContent:
    import aiohttp
    from yarl import URL

    timeout = aiohttp.ClientTimeout(total=TIMEOUT_SECONDS)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        current = ensure_public(url)
        for _ in range(MAX_REDIRECTS + 1):
            async with session.get(current, allow_redirects=False) as response:
                location = response.headers.get("Location")
                if response.status in {301, 302, 303, 307, 308} and location:
                    current = ensure_public(str(response.url.join(URL(location))))
                    continue

                response.raise_for_status()
                payload = await response.content.read(MAX_BYTES)
                return parse_content(payload.decode("utf-8", errors="replace"))

    raise UnsafeUrlError(f"too many redirects for {url}")


async def enrich_message(
    repositories: Repositories,
    message: Message,
    fetcher: Callable[[str], Awaitable[LinkContent]] | None = None,
) -> list[LinkPreview]:
    urls = extract_urls(message.text)[:MAX_URLS_PER_MESSAGE]
    if not urls:
        return []

    fetch = fetcher if fetcher is not None else fetch_content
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
