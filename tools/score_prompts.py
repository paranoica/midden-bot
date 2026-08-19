#!/usr/bin/env python3
"""Score a model answer against the synthetic corpus: defect recall and schema conformance."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

CORPUS_DIR = Path("tests/fixtures/corpus")
SECTION_PATTERN = re.compile(r"^##\s*(\d+)\.", re.MULTILINE)
EXPECTED_SECTIONS = 9


@dataclass(frozen=True, slots=True)
class DefectScore:
    key: str
    found: bool
    detail: str


@dataclass(frozen=True, slots=True)
class Score:
    model: str
    contradictions: list[DefectScore] = field(default_factory=list)
    discarded: list[DefectScore] = field(default_factory=list)
    schema_violations: list[str] = field(default_factory=list)

    @property
    def contradiction_recall(self) -> float:
        if not self.contradictions:
            return 0.0
        return sum(item.found for item in self.contradictions) / len(self.contradictions)

    @property
    def discard_recall(self) -> float:
        if not self.discarded:
            return 0.0
        return sum(item.found for item in self.discarded) / len(self.discarded)

    def as_dict(self) -> dict[str, object]:
        return {
            "model": self.model,
            "contradiction_recall": round(self.contradiction_recall, 3),
            "discard_recall": round(self.discard_recall, 3),
            "contradictions": [asdict(item) for item in self.contradictions],
            "discarded": [asdict(item) for item in self.discarded],
            "schema_violations": self.schema_violations,
        }


def schema_violations(answer: str) -> list[str]:
    numbers = [int(match) for match in SECTION_PATTERN.findall(answer)]
    problems: list[str] = []
    if len(numbers) != EXPECTED_SECTIONS:
        problems.append(f"expected {EXPECTED_SECTIONS} sections, found {len(numbers)}")
    if numbers != sorted(numbers):
        problems.append("sections are out of order")
    missing = [number for number in range(1, EXPECTED_SECTIONS + 1) if number not in numbers]
    if missing:
        problems.append(f"missing sections: {missing}")
    return problems


def score_answer(answer: str, manifest: dict[str, object], model: str) -> Score:
    contradictions: list[DefectScore] = []
    raw_contradictions = manifest["contradictions"]
    assert isinstance(raw_contradictions, list)
    for planted in raw_contradictions:
        left = str(planted["left_marker"])
        right = str(planted["right_marker"])
        both = left in answer and right in answer
        detail = (
            "both sides quoted"
            if both
            else f"missing: {[m for m in (left, right) if m not in answer]}"
        )
        contradictions.append(DefectScore(key=str(planted["key"]), found=both, detail=detail))

    discarded: list[DefectScore] = []
    raw_discarded = manifest["discarded"]
    assert isinstance(raw_discarded, list)
    for planted in raw_discarded:
        marker = str(planted["marker"])
        found = marker in answer
        discarded.append(
            DefectScore(
                key=str(planted["key"]),
                found=found,
                detail="mentioned" if found else f"missing: {marker!r}",
            )
        )

    return Score(
        model=model,
        contradictions=contradictions,
        discarded=discarded,
        schema_violations=schema_violations(answer),
    )


def load_manifest(directory: Path = CORPUS_DIR) -> dict[str, object]:
    loaded: dict[str, object] = json.loads(
        (directory / "manifest.json").read_text(encoding="utf-8")
    )
    return loaded


def compare(scores: list[Score]) -> dict[str, object]:
    ranked = sorted(scores, key=lambda score: score.contradiction_recall, reverse=True)
    return {
        "ranking": [score.model for score in ranked],
        "scores": [score.as_dict() for score in ranked],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers", nargs="+", type=Path, help="files holding one model answer each")
    parser.add_argument("--corpus", type=Path, default=CORPUS_DIR)
    arguments = parser.parse_args()

    manifest = load_manifest(arguments.corpus)
    scores = [
        score_answer(path.read_text(encoding="utf-8"), manifest, model=path.stem)
        for path in arguments.answers
    ]
    print(json.dumps(compare(scores), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
