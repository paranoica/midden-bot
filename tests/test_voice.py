from __future__ import annotations

from pathlib import Path

import pytest

from midden.bot.deps import Repositories
from midden.bot.voice import audio_path
from midden.db.repositories import Message, MessageSource, Project
from midden.export.markdown import render_log_document
from midden.llm.base import LLM
from midden.pipeline.capture import CaptureResult, capture_text
from midden.pipeline.projects import create_project
from midden.pipeline.transcribe import transcribe_message, transcribe_pending
from midden.prompts.render import NOT_TRANSCRIBED, TRANSCRIBED, render_log
from midden.transcribe.base import Transcriber, TranscriptionError
from midden.transcribe.fake import FakeTranscriber
from midden.transcribe.local import LocalTranscriber

ALPHA = 1


class DeafTranscriber:
    @property
    def model(self) -> str:
        return "deaf"

    async def transcribe(self, audio_path: Path) -> str:
        raise TranscriptionError(f"heard nothing in {audio_path.name}")


@pytest.fixture
def project(repositories: Repositories) -> Project:
    return create_project(repositories, ALPHA, "голосовой").project


@pytest.fixture
def audio(tmp_path: Path) -> Path:
    path = tmp_path / "voice.ogg"
    path.write_bytes(b"opus bytes")
    return path


def send_voice(repositories: Repositories, audio: Path, user_id: int = ALPHA) -> CaptureResult:
    return capture_text(repositories, user_id, "мито", "", MessageSource.VOICE, str(audio))


def voiced(repositories: Repositories, audio: Path) -> Message:
    message = send_voice(repositories, audio).message
    assert message is not None
    return message


async def test_a_voice_message_is_logged_before_anything_is_transcribed(
    repositories: Repositories, project: Project, audio: Path
) -> None:
    result = send_voice(repositories, audio)

    stored = repositories.messages.raw_log(project.id)
    assert len(stored) == 1
    assert stored[0].source is MessageSource.VOICE
    assert stored[0].text == ""
    assert stored[0].raw_audio_path == str(audio)
    assert repositories.transcripts.get(stored[0].id) is None
    assert result is not None


async def test_the_transcript_is_a_separate_row_and_the_message_is_never_rewritten(
    repositories: Repositories, project: Project, audio: Path
) -> None:
    message = voiced(repositories, audio)

    result = await transcribe_message(repositories, FakeTranscriber(), message, audio.parent)

    after = repositories.messages.raw_log(project.id)[0]
    assert result.transcript is not None
    assert result.transcript.message_id == message.id
    assert after.text == ""
    assert after.raw_audio_path == str(audio)


async def test_the_audio_is_deleted_once_the_transcript_exists(
    repositories: Repositories, project: Project, audio: Path
) -> None:
    message = voiced(repositories, audio)

    await transcribe_message(repositories, FakeTranscriber(), message, audio.parent)

    assert audio.exists() is False
    assert repositories.transcripts.get(message.id) is not None


async def test_a_failed_transcription_keeps_its_audio_for_a_retry(
    repositories: Repositories, project: Project, audio: Path
) -> None:
    message = voiced(repositories, audio)

    result = await transcribe_message(repositories, DeafTranscriber(), message, audio.parent)

    assert result.failed is True
    assert audio.exists() is True
    assert repositories.transcripts.get(message.id) is None
    assert [pending.id for pending in repositories.transcripts.awaiting()] == [message.id]


async def test_a_retry_picks_up_what_an_earlier_failure_left_behind(
    repositories: Repositories, project: Project, audio: Path
) -> None:
    message = voiced(repositories, audio)
    await transcribe_message(repositories, DeafTranscriber(), message, audio.parent)

    written = await transcribe_pending(repositories, FakeTranscriber(), audio.parent)

    assert [transcript.message_id for transcript in written] == [message.id]
    assert repositories.transcripts.awaiting() == []


async def test_a_transcribed_message_reads_as_speech_everywhere_it_is_rendered(
    repositories: Repositories, project: Project, audio: Path, tmp_path: Path
) -> None:
    message = voiced(repositories, audio)
    await transcribe_message(repositories, FakeTranscriber(), message, audio.parent)

    transcripts = repositories.transcripts.for_project(project.id)
    rendered = render_log(repositories.messages.raw_log(project.id), transcripts)
    document = render_log_document(
        project, repositories.messages.raw_log(project.id), transcripts, {}, {}
    )

    assert TRANSCRIBED in rendered
    assert "расшифровка голосового" in document
    assert NOT_TRANSCRIBED not in rendered


async def test_a_message_with_no_transcript_yet_renders_as_not_transcribed(
    repositories: Repositories, project: Project, audio: Path
) -> None:
    send_voice(repositories, audio)

    rendered = render_log(repositories.messages.raw_log(project.id), {})

    assert NOT_TRANSCRIBED in rendered


async def test_a_voice_message_without_a_project_is_held_with_its_audio(
    repositories: Repositories, audio: Path
) -> None:
    result = send_voice(repositories, audio, user_id=42)

    held = repositories.pending.list_for(42)
    assert result.held is True
    assert len(held) == 1
    assert held[0].source is MessageSource.VOICE
    assert held[0].raw_audio_path == str(audio)


def test_transcription_does_not_travel_through_the_llm_driver() -> None:
    transcriber = FakeTranscriber()

    assert isinstance(transcriber, Transcriber)
    assert not isinstance(transcriber, LLM)
    assert not hasattr(transcriber, "complete")


async def test_audio_outside_the_audio_directory_is_never_deleted(
    repositories: Repositories, project: Project, audio: Path, tmp_path: Path
) -> None:
    message = voiced(repositories, audio)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()

    await transcribe_message(repositories, FakeTranscriber(), message, elsewhere)

    assert audio.exists() is True


def test_a_hostile_file_identifier_cannot_escape_the_audio_directory(tmp_path: Path) -> None:
    escaped = audio_path(tmp_path / "audio", "../../etc/passwd")

    assert escaped.parent == tmp_path / "audio"
    assert ".." not in escaped.name


def test_a_model_unpacked_beside_the_root_is_found_without_the_hub_layout(tmp_path: Path) -> None:
    unpacked = tmp_path / "large-v3-turbo"
    unpacked.mkdir()
    (unpacked / "model.bin").write_bytes(b"weights")

    transcriber = LocalTranscriber("large-v3-turbo", tmp_path)

    assert transcriber._source() == str(unpacked)
    assert transcriber.model == "whisper:large-v3-turbo"


def test_an_unknown_model_name_is_left_for_the_library_to_resolve(tmp_path: Path) -> None:
    transcriber = LocalTranscriber("large-v3-turbo", tmp_path)

    assert transcriber._source() == "large-v3-turbo"
