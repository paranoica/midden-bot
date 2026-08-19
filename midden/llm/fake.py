from __future__ import annotations

from midden.llm.base import PromptKind
from midden.llm.prompt_meta import fingerprint, kind_of

TERM_SEPARATOR = " :: "

VIEW_SECTIONS: dict[str, tuple[str, ...]] = {
    "q": ("Открытые вопросы",),
    "team": ("Роли, которые закрыты", "Кого не хватает", "Кто нужен первым"),
    "pitch": ("Суть", "Проблема и для кого", "Решение", "Деньги", "Что ещё открыто"),
}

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

    def _view(self, prompt: str, digest: str) -> str:
        variant = next(
            (
                line.removeprefix("View:").strip()
                for line in prompt.splitlines()
                if line.startswith("View:")
            ),
            "view",
        )
        sections = VIEW_SECTIONS.get(variant, (variant,))
        body = [f"## {section}\n[fake:{variant}:{digest}] заглушка" for section in sections]
        return "\n\n".join(body)

    def render(self, prompt: str) -> str:
        digest = fingerprint(prompt)[:12]
        lines = len(prompt.splitlines())
        kind = kind_of(prompt)

        if kind is PromptKind.SUMMARY:
            body = [f"## {section}\n[fake:{digest}] заглушка" for section in SUMMARY_SECTIONS]
            return "\n\n".join(body)

        if kind is PromptKind.VIEW:
            return self._view(prompt, digest)

        if kind is PromptKind.TERMS:
            return f"прослойка{TERM_SEPARATOR}заглушка fake:{digest}"

        label = kind.value if kind is not None else "unknown"
        return f"[fake:{label}:{digest}] строк в промпте: {lines}"
