from __future__ import annotations

import re

from midden.bot.deps import Repositories
from midden.db.repositories import Message, MessageSource, Project
from midden.llm.base import PromptKind
from midden.llm.prompt_meta import kind_of
from midden.pipeline.capture import capture_text
from midden.pipeline.projects import create_project
from midden.prompts.pin import InputPin
from midden.prompts.preamble import NO_TERMS, preamble
from midden.prompts.render import NOT_TRANSCRIBED, render_log, render_message
from midden.prompts.summary import EMPTY_SECTION_MARKER, SUMMARY_SECTIONS, build_summary_prompt

ALPHA = 111
CLOCK_PATTERN = re.compile(r"\d{2}:\d{2}:\d{2}")


def _project_with_log(repositories: Repositories) -> tuple[Project, list[Message]]:
    project = create_project(repositories, ALPHA, "midden").project
    capture_text(repositories, ALPHA, "мито", "делаем на своём железе")
    capture_text(repositories, ALPHA, "клоун", "бюджет 200 баксов в месяц")
    return project, repositories.messages.raw_log(project.id)


def test_every_message_renders_with_author_and_date(repositories: Repositories) -> None:
    _, messages = _project_with_log(repositories)

    rendered = render_message(messages[0], {})

    assert rendered.startswith("[мито] ")
    assert "делаем на своём железе" in rendered


def test_transcript_replaces_an_empty_voice_message(repositories: Repositories) -> None:
    create_project(repositories, ALPHA, "midden")
    result = capture_text(
        repositories, ALPHA, "мито", "", source=MessageSource.VOICE, raw_audio_path="audio/1.ogg"
    )
    assert result.message is not None

    with_transcript = render_message(result.message, {result.message.id: "сказал вслух"})
    without = render_message(result.message, {})

    assert "сказал вслух" in with_transcript
    assert NOT_TRANSCRIBED in without


def test_summary_prompt_names_all_nine_sections_and_forbids_dropping_one(
    repositories: Repositories,
) -> None:
    project, messages = _project_with_log(repositories)

    prompt, _ = build_summary_prompt(project, [], messages, {}, {})

    for index, title in enumerate(SUMMARY_SECTIONS, start=1):
        assert f"{index}. {title}" in prompt
    assert EMPTY_SECTION_MARKER in prompt
    assert "Never drop a section" in prompt


def test_summary_prompt_demands_quoted_contradictions_with_dates_and_authors(
    repositories: Repositories,
) -> None:
    project, messages = _project_with_log(repositories)

    prompt, _ = build_summary_prompt(project, [], messages, {}, {})

    assert "Quote BOTH sides verbatim with their dates and authors" in prompt
    assert "never paraphrase" in prompt


def test_summary_prompt_carries_the_kind_header_and_the_lexicon(
    repositories: Repositories,
) -> None:
    project, messages = _project_with_log(repositories)

    prompt, _ = build_summary_prompt(project, [], messages, {}, {"мидден": "свалка идей"})

    assert kind_of(prompt) is PromptKind.SUMMARY
    assert "мидден: свалка идей" in prompt


def test_preamble_states_an_empty_lexicon_explicitly() -> None:
    assert NO_TERMS in preamble(PromptKind.SUMMARY, "midden", {})


def test_hidden_messages_never_reach_a_prompt(repositories: Repositories) -> None:
    project, messages = _project_with_log(repositories)
    repositories.messages.hide(messages[1].id)

    prompt, _ = build_summary_prompt(project, [], repositories.messages.raw_log(project.id), {}, {})

    assert "бюджет 200 баксов" not in prompt


def test_prompt_is_byte_identical_on_rebuild_and_carries_no_wall_clock(
    repositories: Repositories,
) -> None:
    project, messages = _project_with_log(repositories)

    first, first_pin = build_summary_prompt(project, [], messages, {}, {})
    second, second_pin = build_summary_prompt(project, [], messages, {}, {})

    assert first == second
    assert first_pin == second_pin
    assert not CLOCK_PATTERN.search(first)


def test_pin_records_the_boundary_so_later_messages_do_not_change_it(
    repositories: Repositories,
) -> None:
    project, messages = _project_with_log(repositories)
    prompt, pin = build_summary_prompt(project, [], messages, {}, {}, compact_ids=[7, 9])

    capture_text(repositories, ALPHA, "мито", "мысль, пришедшая уже после")
    rebuilt, rebuilt_pin = build_summary_prompt(project, [], messages, {}, {}, compact_ids=[7, 9])

    assert pin.msg_id_to == messages[-1].id
    assert pin.compact_ids == (7, 9)
    assert rebuilt == prompt
    assert rebuilt_pin == pin


def test_pin_survives_a_round_trip_through_storage() -> None:
    pin = InputPin.of(project_id=3, msg_id_to=42, compact_ids=[1, 2, 3])

    restored = InputPin.decode(pin.project_id, pin.msg_id_to, pin.encode())

    assert restored == pin


def test_empty_log_renders_as_an_explicit_marker() -> None:
    assert render_log([], {}) == "[записей нет]"
