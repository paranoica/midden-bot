from __future__ import annotations

import pytest

from tools.score_prompts import compare, load_manifest, schema_violations, score_answer

MANIFEST = load_manifest()

PERFECT_ANSWER = "\n".join(
    [
        "## 1. Суть\nсервис отчётов по складу",
        "## 2. Проблема и для кого\nмелкая розница",
        "## 3. Решение и как оно работает\nфото полок",
        "## 4. Стек и что ещё не выбрано\nне выбрано",
        "## 5. Деньги\nподписка",
        "## 6. Команда: кто закрыт и кого не хватает\nнужен продажник",
        "## 7. Открытые вопросы\nгде хостимся",
        "## 8. Противоречия и нестыковки\n"
        "[alpha] крутим всё на «своём железе», но [beta] заложил «200 баксов» в облако; "
        "позже [gamma]: «запускаемся на облаке», а потом [alpha]: «храним на своём железе». "
        "Про зрение: сперва «берём готовое», затем «будем обучать сами». "
        "Цена: «3 тысячи за точку» против «5 тысяч за точку».",
        "## 9. Что отбросили и почему\n"
        "отказались от мобильного приложения на старте; отбросили процент с оборота",
    ]
)

BLAND_ANSWER = "\n".join(
    [f"## {number}. Раздел\nвсё хорошо, команда работает" for number in range(1, 10)]
)


def test_a_summary_that_quotes_both_sides_scores_full_recall() -> None:
    score = score_answer(PERFECT_ANSWER, MANIFEST, model="strong")

    assert score.contradiction_recall == 1.0
    assert score.discard_recall == 1.0
    assert score.schema_violations == []


def test_a_polite_precis_scores_zero_on_the_sections_that_matter() -> None:
    score = score_answer(BLAND_ANSWER, MANIFEST, model="weak")

    assert score.contradiction_recall == 0.0
    assert score.discard_recall == 0.0
    assert score.schema_violations == []


def test_two_candidates_are_ranked_on_contradiction_recall() -> None:
    strong = score_answer(PERFECT_ANSWER, MANIFEST, model="sonnet-class")
    weak = score_answer(BLAND_ANSWER, MANIFEST, model="cheap-class")

    result = compare([weak, strong])

    assert result["ranking"] == ["sonnet-class", "cheap-class"]


@pytest.mark.parametrize(
    "answer,expected",
    [
        ("## 1. Одна секция", "expected 9 sections"),
        ("\n".join(f"## {n}. x" for n in [1, 2, 3, 4, 5, 6, 7, 9, 8]), "out of order"),
    ],
)
def test_schema_violations_are_reported(answer: str, expected: str) -> None:
    problems = schema_violations(answer)

    assert any(expected in problem for problem in problems)


def test_a_missing_section_is_named() -> None:
    answer = "\n".join(f"## {n}. x" for n in [1, 2, 3, 4, 5, 6, 7, 8])

    problems = schema_violations(answer)

    assert any("missing sections" in problem for problem in problems)


def test_partial_recall_is_reported_per_defect() -> None:
    half = PERFECT_ANSWER.replace("«5 тысяч за точку»", "дороже")

    score = score_answer(half, MANIFEST, model="partial")

    assert 0.0 < score.contradiction_recall < 1.0
    failed = [item for item in score.contradictions if not item.found]
    assert failed and "5 тысяч за точку" in failed[0].detail
