from __future__ import annotations

from midden.bot.deps import Repositories
from midden.pipeline.diff import (
    UNCHANGED,
    compare_documents,
    diff_latest,
    render_diff,
    split_sections,
)
from midden.pipeline.projects import create_project

ALPHA = 111

FIRST = """## 1. Суть
сервис отчётов

## 2. Проблема и для кого
мелкая розница

## 8. Противоречия и нестыковки
нестыковок не нашлось"""

SECOND = """## 1. Суть
сервис отчётов

## 2. Проблема и для кого
мелкая розница и общепит

## 8. Противоречия и нестыковки
железо против облака"""


def test_sections_are_split_by_number_and_title() -> None:
    sections = split_sections(FIRST)

    assert sections[1][0] == "Суть"
    assert sections[2][1] == "мелкая розница"


def test_unchanged_sections_are_reported_as_unchanged_not_repeated() -> None:
    diffs = compare_documents(FIRST, SECOND)

    by_number = {section.number: section for section in diffs}
    assert by_number[1].changed is False
    assert by_number[1].body == UNCHANGED
    assert by_number[2].changed is True
    assert "общепит" in by_number[2].body


def test_changed_contradictions_section_is_surfaced() -> None:
    diffs = compare_documents(FIRST, SECOND)

    section = next(item for item in diffs if item.number == 8)
    assert section.changed is True
    assert "железо против облака" in section.body


def test_diff_needs_two_versions(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    repositories.summaries.add(project.id, FIRST, "[]", 1, "fake")

    result = diff_latest(repositories, project.id)

    assert result.not_enough_versions is True
    assert result.sections == ()


def test_diff_compares_the_two_most_recent_versions(repositories: Repositories) -> None:
    project = create_project(repositories, ALPHA, "midden").project
    repositories.summaries.add(project.id, FIRST, "[]", 1, "fake")
    repositories.summaries.add(project.id, SECOND, "[]", 2, "fake")

    result = diff_latest(repositories, project.id)
    rendered = render_diff(result)

    assert result.not_enough_versions is False
    assert "общепит" in rendered
    assert UNCHANGED in rendered
