from __future__ import annotations

from midden.llm.base import LLMError
from midden.llm.fixtures import FixtureStore
from midden.llm.prompt_meta import fingerprint


class MissingFixtureError(LLMError):
    pass


class ReplayLLM:
    def __init__(self, fixtures: FixtureStore, model: str) -> None:
        self.fixtures = fixtures
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    async def complete(self, prompt: str) -> str:
        fixture = self.fixtures.get(prompt, self._model)
        if fixture is None:
            raise MissingFixtureError(
                f"no fixture for model {self._model} and prompt {fingerprint(prompt)}"
            )
        return fixture.response
