from __future__ import annotations

import pytest

from tools.check_commits import problems_in


@pytest.mark.parametrize(
    "subject",
    [
        "feat(capture): store any non-command message",
        "fix(db): keep the raw log append-only",
        "docs(spec): record the undo window",
        "ci: run linters in locked mode",
    ],
)
def test_well_formed_single_line_subjects_pass(subject: str) -> None:
    assert problems_in("abc12345", subject) == []


@pytest.mark.parametrize(
    "subject",
    [
        "Added capture handler",
        "feat capture: no colon after scope",
        "FEAT(capture): uppercase action",
        "feat(capture):missing space",
        "feat(capture): ",
    ],
)
def test_malformed_subjects_are_reported(subject: str) -> None:
    assert problems_in("abc12345", subject) != []


def test_multi_line_message_is_reported() -> None:
    message = "feat(capture): store messages\n\nA longer explanation nobody asked for."

    problems = problems_in("abc12345", message)

    assert any("single line" in problem for problem in problems)


@pytest.mark.parametrize(
    "trailer",
    [
        "Co-Authored-By: Someone <someone@example.com>",
        "Signed-off-by: Someone",
        "Generated with a tool",
    ],
)
def test_authorship_trailers_are_rejected(trailer: str) -> None:
    message = f"feat(capture): store messages\n\n{trailer}"

    problems = problems_in("abc12345", message)

    assert any("must not contain" in problem for problem in problems)


def test_empty_message_is_reported() -> None:
    assert problems_in("abc12345", "\n\n") != []
