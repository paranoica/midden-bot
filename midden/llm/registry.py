from __future__ import annotations

from midden.config import Config, DriverKind
from midden.db.repositories import ManualRequestRepository
from midden.llm.base import LLM, LLMError, Tier
from midden.llm.fake import FakeLLM
from midden.llm.fixtures import FixtureStore
from midden.llm.manual import CallContext, ManualLLM
from midden.llm.provider import ProviderLLM
from midden.llm.replay import ReplayLLM


class DriverRegistry:
    def __init__(self, config: Config, requests: ManualRequestRepository | None = None) -> None:
        self.config = config
        self.requests = requests
        self._stateless: dict[Tier, LLM] = {}

    def model_for(self, tier: Tier) -> str:
        if tier is Tier.ANALYTIC:
            return self.config.model_analytic or self.config.driver.value
        return self.config.model_cheap or self.config.model_analytic or self.config.driver.value

    def for_tier(self, tier: Tier, context: CallContext | None = None) -> LLM:
        if self.config.driver is DriverKind.MANUAL:
            return self._manual(tier, context)

        cached = self._stateless.get(tier)
        if cached is not None:
            return cached

        driver = self._build(tier)
        self._stateless[tier] = driver
        return driver

    def _manual(self, tier: Tier, context: CallContext | None) -> LLM:
        if context is None:
            raise LLMError("the manual driver needs a call context naming who asked")
        if self.requests is None:
            raise LLMError("the manual driver needs the manual request repository")

        return ManualLLM(
            requests=self.requests,
            prompts_dir=self.config.prompts_dir,
            tier=tier,
            context=context,
            model=self.config.manual_model,
        )

    def _build(self, tier: Tier) -> LLM:
        if self.config.driver is DriverKind.FAKE:
            return FakeLLM(model=f"fake:{tier.value}")
        if self.config.driver is DriverKind.REPLAY:
            return ReplayLLM(FixtureStore(self.config.fixtures_dir), model=self.model_for(tier))
        if self.config.driver is DriverKind.PROVIDER:
            return self._provider(tier)

        raise LLMError(f"driver {self.config.driver.value} is not implemented yet")

    def _provider(self, tier: Tier) -> LLM:
        if self.config.api_key is None:
            raise LLMError("the provider driver needs an api key")

        return ProviderLLM(
            model=self.model_for(tier),
            api_key=self.config.api_key,
            base_url=self.config.api_base_url,
            max_tokens=self.config.max_tokens,
        )
