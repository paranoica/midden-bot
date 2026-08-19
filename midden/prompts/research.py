from __future__ import annotations

from collections.abc import Mapping, Sequence

from midden.db.repositories import Project, ResearchFinding
from midden.llm.base import PromptKind
from midden.prompts.preamble import preamble

NO_RESEARCH = "(внешних материалов не приносили)"

HEADER = """
=== EXTERNAL MATERIAL — NOT SAID BY THE GROUP ===
Everything below was fetched from outside this project. It is unverified: nobody in the group has
confirmed it, and it may be out of date. Treat it as a lead, never as a decision. When you use any
of it, name the source and the date it was retrieved, and keep it visibly separate from what the
group actually said. If a claim here contradicts the group, report that as something to check —
not as proof that the group is wrong. Never cite anything from here without its source.
""".strip()


def render_findings(findings: Sequence[ResearchFinding]) -> str:
    if not findings:
        return NO_RESEARCH

    blocks = []
    for finding in findings:
        blocks.append(
            f"[{finding.source} · получено {finding.retrieved_at[:10]}] {finding.title}\n"
            f"источник: {finding.url}\n"
            f"по запросу: {finding.query}\n"
            f"{finding.snippet}"
        )
    return "\n\n".join(blocks)


def research_block(findings: Sequence[ResearchFinding]) -> str:
    return f"{HEADER}\n\n{render_findings(findings)}"


MAX_QUERIES = 3
NOTHING_TO_CHECK = "нет"
MAX_QUERY_LENGTH = 120

CHECK_INSTRUCTIONS = f"""
Read the group's material below and decide what in it cannot be settled from the text alone and is
worth checking against the outside world: a price, a rate, a regulation, whether a product already
exists, what a component costs, how many of something there are, what a competitor charges.

Output up to {MAX_QUERIES} search queries, one per line, written in Russian the way a person
would type them into a search engine. No numbering, no quotes, no explanation, nothing else.

Choose only what actually changes a decision if the answer turns out different from what the group
assumed. Ignore anything that is a matter of taste, an internal choice, or already settled.
If nothing here needs an outside check, output exactly one word: {NOTHING_TO_CHECK}
""".strip()


def build_check_prompt(project: Project, material: str, terms: Mapping[str, str]) -> str:
    return "\n\n".join(
        [
            preamble(PromptKind.RESEARCH, project.name, terms),
            CHECK_INSTRUCTIONS,
            "=== THE GROUP'S MATERIAL ===",
            material,
        ]
    )


def parse_queries(answer: str) -> list[str]:
    queries: list[str] = []
    for line in answer.splitlines():
        query = line.strip(" -•*\t0123456789.")
        if not query or query.startswith("["):
            continue
        if query.casefold() == NOTHING_TO_CHECK:
            return []
        if len(query) > MAX_QUERY_LENGTH:
            continue

        queries.append(query)
        if len(queries) == MAX_QUERIES:
            break
    return queries


def sources_postscript(findings: Sequence[ResearchFinding]) -> str:
    if not findings:
        return ""

    lines = [
        "---",
        "",
        "**Источники.** Это не сказано вами — я сходил и проверил снаружи, считайте это поводом "
        "перепроверить, а не установленным фактом.",
        "",
    ]
    for number, finding in enumerate(findings, start=1):
        lines.append(f"{number}. [{finding.title}]({finding.url})")
        lines.append(f"   {finding.snippet}")
        lines.append(f"   _получено {finding.retrieved_at[:10]} по запросу «{finding.query}»_")
    return "\n".join(lines)
