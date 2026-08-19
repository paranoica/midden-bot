from __future__ import annotations

from midden.llm.base import PromptKind
from midden.llm.prompt_meta import fingerprint, kind_of

TERM_SEPARATOR = " :: "

SUMMARY_SECTIONS = (
    "1. Суть",
    "2. Проблема и для кого",
    "3. Решение",
    "4. Стек и что не выбрано",
    "5. Деньги",
    "6. Команда",
    "7. Открытые вопросы",
    "8. Противоречия",
    "9. Что отбросили",
)


class FakeLLM:
    def __init__(self, model: str = "fake") -> None:
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    async def complete(self, prompt: str) -> str:
        return self.render(prompt)

    def render(self, prompt: str) -> str:
        digest = fingerprint(prompt)[:12]
        lines = len(prompt.splitlines())
        kind = kind_of(prompt)

        if kind in (PromptKind.SUMMARY, PromptKind.VIEW):
            body = [f"## {section}\n[fake:{digest}] заглушка" for section in SUMMARY_SECTIONS]
            return "\n\n".join(body)

        if kind is PromptKind.TERMS:
            return f"прослойка{TERM_SEPARATOR}заглушка fake:{digest}"

        label = kind.value if kind is not None else "unknown"
        return f"[fake:{label}:{digest}] строк в промпте: {lines}"
