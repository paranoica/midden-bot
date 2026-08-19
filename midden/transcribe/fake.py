from __future__ import annotations

import hashlib
from pathlib import Path

from midden.transcribe.base import TranscriptionError


class FakeTranscriber:
    def __init__(self, model: str = "fake-transcriber") -> None:
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    async def transcribe(self, audio_path: Path) -> str:
        if not audio_path.is_file():
            raise TranscriptionError(f"no audio at {audio_path}")

        digest = hashlib.sha256(audio_path.read_bytes()).hexdigest()[:12]
        return f"[fake:{digest}] расшифровка голосового"
