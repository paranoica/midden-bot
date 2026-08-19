from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from midden.config import (
    ENV_AUTHORS,
    ENV_BOT_TOKEN,
    ENV_LLM_DRIVER,
    ENV_MODEL_ANALYTIC,
    ENV_OPERATOR_ID,
    KNOWN_VARS,
    REQUIRED_VARS,
    ConfigError,
    DriverKind,
    load_config,
)

VALID_ENV = {
    ENV_BOT_TOKEN: "1234567890:token",
    ENV_AUTHORS: "111:alpha,222:beta,333:gamma",
}

REPO_ROOT = Path(__file__).resolve().parent.parent
BOT_TOKEN_PATTERN = re.compile(r"\b\d{8,12}:[A-Za-z0-9_-]{30,}\b")


def test_valid_environment_yields_full_roster() -> None:
    config = load_config(VALID_ENV)

    assert config.authors == {111: "alpha", 222: "beta", 333: "gamma"}
    assert config.driver is DriverKind.FAKE
    assert config.operator_id == 111


@pytest.mark.parametrize("missing", REQUIRED_VARS)
def test_missing_required_variable_is_fatal_and_names_the_variable(missing: str) -> None:
    env = {key: value for key, value in VALID_ENV.items() if key != missing}

    with pytest.raises(ConfigError, match=missing):
        load_config(env)


@pytest.mark.parametrize("roster", ["", "   ", ",,"])
def test_empty_roster_is_fatal(roster: str) -> None:
    with pytest.raises(ConfigError, match=ENV_AUTHORS):
        load_config({**VALID_ENV, ENV_AUTHORS: roster})


@pytest.mark.parametrize("roster", ["111", "111:", "abc:alpha", "111:alpha,111:beta"])
def test_malformed_roster_entry_is_fatal(roster: str) -> None:
    with pytest.raises(ConfigError, match=ENV_AUTHORS):
        load_config({**VALID_ENV, ENV_AUTHORS: roster})


def test_whitelist_membership_and_nickname_lookup() -> None:
    config = load_config(VALID_ENV)

    assert config.is_allowed(222) is True
    assert config.is_allowed(999) is False
    assert config.nickname(222) == "beta"
    assert config.nickname(999) is None


def test_unknown_driver_is_fatal() -> None:
    with pytest.raises(ConfigError, match=ENV_LLM_DRIVER):
        load_config({**VALID_ENV, ENV_LLM_DRIVER: "gpt"})


def test_provider_driver_requires_an_analytic_model() -> None:
    with pytest.raises(ConfigError, match=ENV_MODEL_ANALYTIC):
        load_config({**VALID_ENV, ENV_LLM_DRIVER: "provider"})


def test_operator_must_be_a_listed_author() -> None:
    with pytest.raises(ConfigError, match=ENV_OPERATOR_ID):
        load_config({**VALID_ENV, ENV_OPERATOR_ID: "999"})


def test_env_example_documents_every_known_variable() -> None:
    example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")

    for name in KNOWN_VARS:
        assert f"{name}=" in example, f"{name} is missing from .env.example"


def test_env_example_carries_no_real_bot_token() -> None:
    example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")

    assert not BOT_TOKEN_PATTERN.search(example)


def test_dotenv_is_not_tracked_and_no_tracked_file_carries_a_bot_token() -> None:
    tracked = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    paths = [Path(entry) for entry in tracked.split("\0") if entry]

    assert Path(".env") not in paths

    offenders = []
    for relative in paths:
        absolute = REPO_ROOT / relative
        if not absolute.is_file() or absolute.stat().st_size > 2_000_000:
            continue
        try:
            content = absolute.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if BOT_TOKEN_PATTERN.search(content):
            offenders.append(str(relative))

    assert offenders == []


def test_proxy_is_absent_unless_configured() -> None:
    assert load_config(VALID_ENV).proxy is None


def test_proxy_is_read_from_the_environment() -> None:
    config = load_config({**VALID_ENV, "MIDDEN_PROXY": "socks5://user:pass@example.invalid:1080"})

    assert config.proxy == "socks5://user:pass@example.invalid:1080"
