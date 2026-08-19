from __future__ import annotations

from midden.config import Config, ResearcherKind
from midden.research.base import NullResearcher, Researcher
from midden.research.provider import ProviderResearcher


def build_researcher(config: Config) -> Researcher:
    if config.researcher is ResearcherKind.PROVIDER and config.api_key is not None:
        return ProviderResearcher(
            model=config.model_cheap or config.model_analytic or "",
            api_key=config.api_key,
            base_url=config.api_base_url,
        )

    return NullResearcher()
