from __future__ import annotations

import json
import logging
from collections.abc import Mapping, Sequence

from midden.llm.provider import ANTHROPIC_VERSION, MESSAGES_PATH, Transport, post_json
from midden.research.base import Finding, ResearchError

logger = logging.getLogger(__name__)

MAX_SEARCHES_PER_QUERY = 3
MAX_FINDINGS_PER_QUERY = 4
MAX_TOKENS = 8000
SEPARATOR = " | "
NOTHING = "ничего"

INSTRUCTIONS = """
Найди в интернете ответ на запрос и верни только факты, которые ты действительно прочитал на
найденных страницах.

Формат ответа — строки вида:
факт{separator}точный url страницы, где он написан

Правила, без которых ответ бесполезен:
- один факт в строке, коротко и конкретно, с числом или датой, если они есть;
- url бери ровно из результатов поиска, не сокращай и не придумывай;
- не более {limit} строк, только самое существенное по запросу;
- если поиск ничего не дал или найденное не отвечает на запрос — верни одно слово {nothing};
- никаких заголовков, пояснений и markdown, только строки «факт{separator}url».

Запрос: {query}
""".strip()


class ProviderResearcher:
    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str,
        transport: Transport = post_json,
        max_searches: int = MAX_SEARCHES_PER_QUERY,
    ) -> None:
        self._model = model
        self._api_key = api_key
        self._url = f"{base_url.rstrip('/')}{MESSAGES_PATH}"
        self._transport = transport
        self._max_searches = max_searches

    @property
    def source(self) -> str:
        return f"web:{self._model}"

    def _body(self, query: str) -> str:
        prompt = INSTRUCTIONS.format(
            query=query, limit=MAX_FINDINGS_PER_QUERY, separator=SEPARATOR, nothing=NOTHING
        )
        return json.dumps(
            {
                "model": self._model,
                "max_tokens": MAX_TOKENS,
                "tools": [
                    {
                        "type": "web_search_20250305",
                        "name": "web_search",
                        "max_uses": self._max_searches,
                    }
                ],
                "messages": [{"role": "user", "content": prompt}],
            },
            ensure_ascii=False,
        )

    @property
    def _headers(self) -> Mapping[str, str]:
        return {
            "x-api-key": self._api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "content-type": "application/json",
        }

    async def search(self, query: str) -> list[Finding]:
        try:
            status, _, payload = await self._transport(self._url, self._headers, self._body(query))
        except Exception as error:
            raise ResearchError(f"{self.source} is unreachable: {error}") from error

        if status != 200:
            raise ResearchError(f"{self.source} answered {status}: {payload[:200]}")

        return self._findings(query, payload)

    def _findings(self, query: str, payload: str) -> list[Finding]:
        try:
            data = json.loads(payload)
        except json.JSONDecodeError as error:
            raise ResearchError(f"{self.source} returned malformed JSON") from error

        pages = _visited_pages(data.get("content") or [])
        answer = "".join(
            str(block.get("text", ""))
            for block in data.get("content") or []
            if block.get("type") == "text"
        )
        return _claims(query, answer, pages, self.source)


def _visited_pages(blocks: Sequence[object]) -> dict[str, str]:
    pages: dict[str, str] = {}
    for block in blocks:
        if not isinstance(block, dict) or block.get("type") != "web_search_tool_result":
            continue
        results = block.get("content")
        if not isinstance(results, list):
            continue
        for result in results:
            if not isinstance(result, dict) or result.get("type") != "web_search_result":
                continue
            url = str(result.get("url", "")).strip()
            if url:
                pages[url] = str(result.get("title", url)).strip() or url
    return pages


def _claims(query: str, answer: str, pages: Mapping[str, str], source: str) -> list[Finding]:
    findings: list[Finding] = []
    for line in answer.splitlines():
        if SEPARATOR not in line:
            continue

        claim, _, url = line.rpartition(SEPARATOR)
        claim = claim.strip(" -•*\t")
        url = url.strip().strip("<>()[]")
        if not claim or url not in pages:
            if url:
                logger.info("dropping a claim whose url was never visited: %s", url[:120])
            continue

        findings.append(
            Finding(query=query, title=pages[url], url=url, snippet=claim, source=source)
        )
        if len(findings) == MAX_FINDINGS_PER_QUERY:
            break
    return findings
