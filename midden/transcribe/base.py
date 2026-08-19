from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable


class TranscriptionError(RuntimeError):
    pass


@runtime_checkable
class Transcriber(Protocol):
    @property
    def model(self) -> str: ...

    async def transcribe(self, audio_path: Path) -> str: ...
