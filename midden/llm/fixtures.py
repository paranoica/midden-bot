from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from midden.llm.prompt_meta import fingerprint


@dataclass(frozen=True, slots=True)
class Fixture:
    prompt: str
    model: str
    response: str


def key_for(prompt: str, model: str) -> str:
    return f"{fingerprint(prompt)}-{model}"


class FixtureStore:
    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def _path(self, key: str) -> Path:
        return self.directory / f"{key}.json"

    def record(self, prompt: str, model: str, response: str) -> Path:
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self._path(key_for(prompt, model))
        payload = {"prompt": prompt, "model": model, "response": response}
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def get(self, prompt: str, model: str) -> Fixture | None:
        path = self._path(key_for(prompt, model))
        if not path.is_file():
            return None

        payload = json.loads(path.read_text(encoding="utf-8"))
        return Fixture(
            prompt=str(payload["prompt"]),
            model=str(payload["model"]),
            response=str(payload["response"]),
        )

    def models(self) -> set[str]:
        if not self.directory.is_dir():
            return set()

        found: set[str] = set()
        for path in self.directory.glob("*.json"):
            payload = json.loads(path.read_text(encoding="utf-8"))
            found.add(str(payload["model"]))
        return found
