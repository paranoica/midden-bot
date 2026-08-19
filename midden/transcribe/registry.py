from __future__ import annotations

from midden.config import Config, TranscriberKind
from midden.transcribe.base import Transcriber
from midden.transcribe.fake import FakeTranscriber
from midden.transcribe.local import LocalTranscriber


def build_transcriber(config: Config) -> Transcriber:
    if config.transcriber is TranscriberKind.LOCAL:
        return LocalTranscriber(config.whisper_model, config.whisper_root)

    return FakeTranscriber()
