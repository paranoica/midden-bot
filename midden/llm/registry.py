from __future__ import annotations

from midden.config import Config, DriverKind
from midden.llm.base import LLM, LLMError, Tier
from midden.llm.fake import FakeLLM


class DriverRegistry:
    def __init__(self, config: Config) -> None:
        self.config = config
        self._drivers: dict[Tier, LLM] = {}

    def model_for(self, tier: Tier) -> str:
        if tier is Tier.ANALYTIC:
            return self.config.model_analytic or self.config.driver.value
        return self.config.model_cheap or self.config.model_analytic or self.config.driver.value

    def for_tier(self, tier: Tier) -> LLM:
        cached = self._drivers.get(tier)
        if cached is not None:
            return cached

        driver = self._build(tier)
        self._drivers[tier] = driver
        return driver

    def _build(self, tier: Tier) -> LLM:
        if self.config.driver is DriverKind.FAKE:
            return FakeLLM(model=f"fake:{tier.value}")

        raise LLMError(f"driver {self.config.driver.value} is not implemented yet")
