from __future__ import annotations

import re
from dataclasses import dataclass

from midden.bot.deps import Repositories

SECTION_PATTERN = re.compile(r"^##\s*(\d+)\.\s*(.*)$", re.MULTILINE)
UNCHANGED = "без изменений"


@dataclass(frozen=True, slots=True)
class SectionDiff:
    number: int
    title: str
    changed: bool
    body: str


@dataclass(frozen=True, slots=True)
class DiffResult:
    sections: tuple[SectionDiff, ...]
    not_enough_versions: bool


def split_sections(document: str) -> dict[int, tuple[str, str]]:
    matches = list(SECTION_PATTERN.finditer(document))
    sections: dict[int, tuple[str, str]] = {}
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(document)
        sections[int(match.group(1))] = (match.group(2).strip(), document[start:end].strip())
    return sections


def compare_documents(previous: str, current: str) -> tuple[SectionDiff, ...]:
    before = split_sections(previous)
    after = split_sections(current)

    diffs: list[SectionDiff] = []
    for number in sorted(after):
        title, body = after[number]
        old_body = before.get(number, ("", ""))[1]
        changed = old_body != body
        diffs.append(
            SectionDiff(
                number=number, title=title, changed=changed, body=body if changed else UNCHANGED
            )
        )
    return tuple(diffs)


def diff_latest(repositories: Repositories, project_id: int) -> DiffResult:
    versions = repositories.summaries.latest(project_id, limit=2)
    if len(versions) < 2:
        return DiffResult(sections=(), not_enough_versions=True)

    current, previous = versions[0], versions[1]
    return DiffResult(
        sections=compare_documents(previous.body, current.body), not_enough_versions=False
    )


def render_diff(result: DiffResult) -> str:
    lines: list[str] = []
    for section in result.sections:
        lines.append(f"## {section.number}. {section.title}")
        lines.append(section.body)
        lines.append("")
    return "\n".join(lines).strip()
