from __future__ import annotations

import pytest

from midden.bot.deps import Repositories
from midden.pipeline.capture import capture_text
from midden.pipeline.links import LinkContent, enrich_message, extract_urls, parse_content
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
