from __future__ import annotations

from unittest.mock import patch

import pytest

from midden.bot.deps import Repositories
from midden.pipeline.capture import capture_text
from midden.pipeline.links import (
    MAX_URLS_PER_MESSAGE,
    LinkContent,
    UnsafeUrlError,
    enrich_message,
    ensure_public,
    extract_urls,
    parse_content,
)
from midden.pipeline.projects import create_project

ALPHA = 111

PAGE = """
<html><head><title>  Как считать склад по фоткам </title></head>
<body><p>Первый абзац с сутью статьи.</p><p>Второй абзац, он не нужен.</p></body></html>
"""


@pytest.mark.parametrize(
    "text,expected",
    [
        ("смотри https://example.invalid/a", ["https://example.invalid/a"]),
        (
            "тут https://a.invalid/x, и http://b.invalid/y",
            ["https://a.invalid/x", "http://b.invalid/y"],
        ),
        ("в скобках (https://example.invalid/z)", ["https://example.invalid/z"]),
        ("дважды https://a.invalid/x https://a.invalid/x", ["https://a.invalid/x"]),
        ("без ссылок", []),
        ("ftp://example.invalid/file", []),
    ],
)
def test_urls_are_extracted_and_schemes_are_restricted(text: str, expected: list[str]) -> None:
    assert extract_urls(text) == expected


def test_title_and_first_paragraph_are_parsed() -> None:
    content = parse_content(PAGE)

    assert content.title == "Как считать склад по фоткам"
    assert content.excerpt == "Первый абзац с сутью статьи."


async def test_fetched_content_is_stored_beside_the_message_not_in_it(
    repositories: Repositories,
) -> None:
    create_project(repositories, ALPHA, "midden")
    result = capture_text(repositories, ALPHA, "мито", "смотри https://example.invalid/a")
    assert result.message is not None

    async def fake_fetch(url: str) -> LinkContent:
        return LinkContent(title="Заголовок", excerpt="Первый абзац")

    stored = await enrich_message(repositories, result.message, fetcher=fake_fetch)

    assert [preview.title for preview in stored] == ["Заголовок"]
    reloaded = repositories.messages.raw_log(result.message.project_id)[0]
    assert reloaded.text == "смотри https://example.invalid/a"


async def test_a_failed_fetch_is_recorded_and_capture_stays_successful(
    repositories: Repositories,
) -> None:
    create_project(repositories, ALPHA, "midden")
    result = capture_text(repositories, ALPHA, "мито", "битая https://example.invalid/dead")
    assert result.message is not None

    async def failing_fetch(url: str) -> LinkContent:
        raise TimeoutError("timed out")

    stored = await enrich_message(repositories, result.message, fetcher=failing_fetch)

    assert stored[0].error is not None
    assert stored[0].title is None
    assert len(repositories.messages.raw_log(result.message.project_id)) == 1


async def test_a_retry_replaces_the_failed_preview(repositories: Repositories) -> None:
    create_project(repositories, ALPHA, "midden")
    result = capture_text(repositories, ALPHA, "мито", "ссылка https://example.invalid/a")
    assert result.message is not None

    async def failing_fetch(url: str) -> LinkContent:
        raise TimeoutError("timed out")

    async def working_fetch(url: str) -> LinkContent:
        return LinkContent(title="Наконец-то", excerpt="Текст")

    await enrich_message(repositories, result.message, fetcher=failing_fetch)
    await enrich_message(repositories, result.message, fetcher=working_fetch)

    previews = repositories.links.for_project(result.message.project_id)[result.message.id]
    assert len(previews) == 1
    assert previews[0].title == "Наконец-то"
    assert previews[0].error is None


async def test_a_message_without_urls_triggers_no_fetch(repositories: Repositories) -> None:
    create_project(repositories, ALPHA, "midden")
    result = capture_text(repositories, ALPHA, "мито", "просто мысль")
    assert result.message is not None

    async def exploding_fetch(url: str) -> LinkContent:
        raise AssertionError("must not be called")

    assert await enrich_message(repositories, result.message, fetcher=exploding_fetch) == []


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/x",
        "http://localhost/x",
        "http://[::1]/x",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/x",
        "http://192.168.1.1/x",
        "http://172.16.0.1/x",
        "http://0.0.0.0/x",
    ],
)
def test_non_public_addresses_are_refused(url: str) -> None:
    with pytest.raises(UnsafeUrlError):
        ensure_public(url)


def test_a_public_address_passes() -> None:
    with patch("midden.pipeline.links.socket.getaddrinfo") as resolve:
        resolve.return_value = [(2, 1, 6, "", ("93.184.216.34", 0))]

        assert ensure_public("https://example.invalid/x") == "https://example.invalid/x"


def test_a_host_resolving_to_a_private_address_is_refused() -> None:
    with (
        patch("midden.pipeline.links.socket.getaddrinfo") as resolve,
        pytest.raises(UnsafeUrlError),
    ):
        resolve.return_value = [(2, 1, 6, "", ("10.0.0.7", 0))]
        ensure_public("https://rebind.invalid/x")


def test_a_host_that_does_not_resolve_is_refused() -> None:
    with (
        patch("midden.pipeline.links.socket.getaddrinfo", side_effect=OSError("nxdomain")),
        pytest.raises(UnsafeUrlError, match="cannot resolve"),
    ):
        ensure_public("https://nowhere.invalid/x")


def test_a_url_without_a_host_is_refused() -> None:
    with pytest.raises(UnsafeUrlError):
        ensure_public("http:///nowhere")


def test_only_a_bounded_number_of_urls_is_fetched(repositories: Repositories) -> None:
    text = " ".join(f"https://example.invalid/{index}" for index in range(20))

    assert len(extract_urls(text)) == 20
    assert len(extract_urls(text)[:MAX_URLS_PER_MESSAGE]) == MAX_URLS_PER_MESSAGE
