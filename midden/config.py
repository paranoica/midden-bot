from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from dotenv import load_dotenv

ENV_BOT_TOKEN = "MIDDEN_BOT_TOKEN"
ENV_AUTHORS = "MIDDEN_AUTHORS"
ENV_OPERATOR_ID = "MIDDEN_OPERATOR_ID"
ENV_LLM_DRIVER = "MIDDEN_LLM_DRIVER"
ENV_MODEL_ANALYTIC = "MIDDEN_MODEL_ANALYTIC"
ENV_MODEL_CHEAP = "MIDDEN_MODEL_CHEAP"
ENV_DB_PATH = "MIDDEN_DB_PATH"
ENV_PROMPTS_DIR = "MIDDEN_PROMPTS_DIR"
ENV_AUDIO_DIR = "MIDDEN_AUDIO_DIR"
ENV_FIXTURES_DIR = "MIDDEN_FIXTURES_DIR"
ENV_MANUAL_MODEL = "MIDDEN_MANUAL_MODEL"
ENV_EXPORT_DIR = "MIDDEN_EXPORT_DIR"
ENV_PROXY = "MIDDEN_PROXY"
ENV_API_KEY = "MIDDEN_API_KEY"
ENV_API_BASE_URL = "MIDDEN_API_BASE_URL"
ENV_MAX_TOKENS = "MIDDEN_MAX_TOKENS"

REQUIRED_VARS: tuple[str, ...] = (ENV_BOT_TOKEN, ENV_AUTHORS)
OPTIONAL_VARS: tuple[str, ...] = (
    ENV_OPERATOR_ID,
    ENV_LLM_DRIVER,
    ENV_MODEL_ANALYTIC,
    ENV_MODEL_CHEAP,
    ENV_DB_PATH,
    ENV_PROMPTS_DIR,
    ENV_AUDIO_DIR,
    ENV_FIXTURES_DIR,
    ENV_MANUAL_MODEL,
    ENV_EXPORT_DIR,
    ENV_PROXY,
    ENV_API_KEY,
    ENV_API_BASE_URL,
    ENV_MAX_TOKENS,
)
KNOWN_VARS: tuple[str, ...] = REQUIRED_VARS + OPTIONAL_VARS

DEFAULT_DB_PATH = Path("data/midden.db")
DEFAULT_PROMPTS_DIR = Path("prompts")
DEFAULT_AUDIO_DIR = Path("audio")
DEFAULT_FIXTURES_DIR = Path("fixtures")
DEFAULT_EXPORT_DIR = Path("projects")
DEFAULT_API_BASE_URL = "https://api.anthropic.com"
DEFAULT_MAX_TOKENS = 32000


class ConfigError(RuntimeError):
    pass


class DriverKind(StrEnum):
    FAKE = "fake"
    MANUAL = "manual"
    REPLAY = "replay"
    PROVIDER = "provider"


@dataclass(frozen=True, slots=True)
class Config:
    bot_token: str = field(repr=False)
    authors: Mapping[int, str]
    operator_id: int
    driver: DriverKind
    model_analytic: str | None
    model_cheap: str | None
    manual_model: str
    proxy: str | None
    api_key: str | None = field(repr=False)
    api_base_url: str
    max_tokens: int
    db_path: Path
    prompts_dir: Path
    audio_dir: Path
    fixtures_dir: Path
    export_dir: Path

    def is_allowed(self, user_id: int) -> bool:
        return user_id in self.authors

    def nickname(self, user_id: int) -> str | None:
        return self.authors.get(user_id)


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigError(f"{name} is required and must not be empty")
    return value


def _parse_authors(raw: str) -> Mapping[int, str]:
    authors: dict[int, str] = {}
    for position, entry in enumerate(raw.split(","), start=1):
        pair = entry.strip()
        if not pair:
            continue
        user_id, separator, nickname = pair.partition(":")
        if not separator:
            raise ConfigError(
                f"{ENV_AUTHORS} entry #{position} must use the form <telegram_id>:<nickname>"
            )
        nickname = nickname.strip()
        if not nickname:
            raise ConfigError(f"{ENV_AUTHORS} entry #{position} has an empty nickname")
        try:
            parsed_id = int(user_id.strip())
        except ValueError as error:
            raise ConfigError(
                f"{ENV_AUTHORS} entry #{position} has a non-numeric telegram id"
            ) from error
        if parsed_id in authors:
            raise ConfigError(f"{ENV_AUTHORS} entry #{position} repeats an earlier telegram id")
        authors[parsed_id] = nickname
    if not authors:
        raise ConfigError(f"{ENV_AUTHORS} must list at least one <telegram_id>:<nickname> pair")
    return authors


def _parse_driver(raw: str) -> DriverKind:
    try:
        return DriverKind(raw.strip().lower())
    except ValueError as error:
        allowed = ", ".join(kind.value for kind in DriverKind)
        raise ConfigError(f"{ENV_LLM_DRIVER} must be one of: {allowed}") from error


def _parse_operator(raw: str, authors: Mapping[int, str]) -> int:
    if not raw.strip():
        return next(iter(authors))
    try:
        operator_id = int(raw.strip())
    except ValueError as error:
        raise ConfigError(f"{ENV_OPERATOR_ID} must be a telegram id") from error
    if operator_id not in authors:
        raise ConfigError(f"{ENV_OPERATOR_ID} is not listed in {ENV_AUTHORS}")
    return operator_id


def _path(env: Mapping[str, str], name: str, default: Path) -> Path:
    raw = env.get(name, "").strip()
    return Path(raw) if raw else default


def _optional(env: Mapping[str, str], name: str) -> str | None:
    value = env.get(name, "").strip()
    return value or None


def _max_tokens(env: Mapping[str, str]) -> int:
    raw = env.get(ENV_MAX_TOKENS, "").strip()
    if not raw:
        return DEFAULT_MAX_TOKENS
    try:
        ceiling = int(raw)
    except ValueError as error:
        raise ConfigError(f"{ENV_MAX_TOKENS} must be a positive integer") from error
    if ceiling <= 0:
        raise ConfigError(f"{ENV_MAX_TOKENS} must be a positive integer")
    return ceiling


def load_config(env: Mapping[str, str] | None = None) -> Config:
    if env is None:
        load_dotenv()
        env = os.environ

    authors = _parse_authors(_required(env, ENV_AUTHORS))
    driver = _parse_driver(env.get(ENV_LLM_DRIVER, DriverKind.FAKE.value))
    config = Config(
        bot_token=_required(env, ENV_BOT_TOKEN),
        authors=authors,
        operator_id=_parse_operator(env.get(ENV_OPERATOR_ID, ""), authors),
        driver=driver,
        model_analytic=_optional(env, ENV_MODEL_ANALYTIC),
        model_cheap=_optional(env, ENV_MODEL_CHEAP),
        manual_model=_optional(env, ENV_MANUAL_MODEL) or "manual",
        proxy=_optional(env, ENV_PROXY),
        api_key=_optional(env, ENV_API_KEY),
        api_base_url=_optional(env, ENV_API_BASE_URL) or DEFAULT_API_BASE_URL,
        max_tokens=_max_tokens(env),
        db_path=_path(env, ENV_DB_PATH, DEFAULT_DB_PATH),
        prompts_dir=_path(env, ENV_PROMPTS_DIR, DEFAULT_PROMPTS_DIR),
        audio_dir=_path(env, ENV_AUDIO_DIR, DEFAULT_AUDIO_DIR),
        fixtures_dir=_path(env, ENV_FIXTURES_DIR, DEFAULT_FIXTURES_DIR),
        export_dir=_path(env, ENV_EXPORT_DIR, DEFAULT_EXPORT_DIR),
    )
    if driver is DriverKind.PROVIDER and not config.model_analytic:
        raise ConfigError(f"{ENV_MODEL_ANALYTIC} is required when {ENV_LLM_DRIVER} is provider")
    if driver is DriverKind.PROVIDER and not config.api_key:
        raise ConfigError(f"{ENV_API_KEY} is required when {ENV_LLM_DRIVER} is provider")
    return config
