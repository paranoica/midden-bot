from __future__ import annotations

import ipaddress
import logging
import re
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urlparse

from aiohttp import ClientSession, ClientTimeout, DefaultResolver, TCPConnector
from aiohttp.abc import AbstractResolver, ResolveResult
from yarl import URL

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
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})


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


def is_public(address: str) -> bool:
    parsed = ipaddress.ip_address(address)
    return not (
        parsed.is_private
        or parsed.is_loopback
        or parsed.is_link_local
        or parsed.is_reserved
        or parsed.is_multicast
        or parsed.is_unspecified
    )


def ensure_public_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise UnsafeUrlError(f"unsupported scheme: {parsed.scheme!r}")
    if not parsed.hostname:
        raise UnsafeUrlError("url has no host")
    return url


def parse_content(html: str) -> LinkContent:
    parser = _TitleAndFirstParagraph()
    parser.feed(html)
    parser.close()
    return LinkContent(title=parser.title, excerpt=parser.excerpt)


def build_public_resolver() -> AbstractResolver:
    class PublicOnlyResolver(AbstractResolver):
        """Rejects non-public addresses at the moment the connection resolves them.

        Checking separately and connecting afterwards leaves a window in which DNS can
        answer differently the second time; doing it here means the address that is
        vetted is the address that is dialled.
        """

        def __init__(self) -> None:
            self._inner: AbstractResolver = DefaultResolver()

        async def resolve(
            self, host: str, port: int = 0, family: socket.AddressFamily = socket.AF_INET
        ) -> list[ResolveResult]:
            results = await self._inner.resolve(host, port, family)
            for result in results:
                if not is_public(result["host"]):
                    raise UnsafeUrlError(
                        f"refusing to connect to a non-public address: {result['host']}"
                    )
            return results

        async def close(self) -> None:
            await self._inner.close()

    return PublicOnlyResolver()


async def fetch_content(url: str) -> LinkContent:
    resolver = build_public_resolver()
    timeout = ClientTimeout(total=TIMEOUT_SECONDS)
    connector = TCPConnector(resolver=resolver)
    try:
        async with ClientSession(timeout=timeout, connector=connector) as session:
            current = ensure_public_url(url)
            for _ in range(MAX_REDIRECTS + 1):
                async with session.get(current, allow_redirects=False) as response:
                    location = response.headers.get("Location")
                    if response.status in REDIRECT_STATUSES and location:
                        current = ensure_public_url(str(response.url.join(URL(location))))
                        continue

                    response.raise_for_status()
                    payload = await response.content.read(MAX_BYTES)
                    return parse_content(payload.decode("utf-8", errors="replace"))

        raise UnsafeUrlError(f"too many redirects for {url}")
    finally:
        await resolver.close()


async def enrich_message(
    repositories: Repositories,
    message: Message,
    fetcher: Callable[[str], Awaitable[LinkContent]] | None = None,
) -> list[LinkPreview]:
    found = extract_urls(message.text)
    urls = found[:MAX_URLS_PER_MESSAGE]
    if not urls:
        return []

    if len(found) > len(urls):
        logger.info(
            "message %s carries %s links, enriching the first %s",
            message.id,
            len(found),
            len(urls),
        )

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
