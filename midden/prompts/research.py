from __future__ import annotations

from collections.abc import Sequence

from midden.db.repositories import ResearchFinding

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
