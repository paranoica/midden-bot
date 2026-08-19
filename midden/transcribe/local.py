from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from midden.transcribe.base import TranscriptionError

logger = logging.getLogger(__name__)

LANGUAGE = "ru"
BEAM_SIZE = 5
COMPUTE_TYPE = "int8"
MODEL_FILE = "model.bin"


class LocalTranscriber:
    def __init__(self, model: str, root: Path, cpu_threads: int = 0) -> None:
        self._model = model
        self._root = root
        self._cpu_threads = cpu_threads
        self._engine: object | None = None
        self._lock = asyncio.Lock()

    @property
    def model(self) -> str:
        return f"whisper:{self._model}"

    def _source(self) -> str:
        unpacked = self._root / self._model
        if (unpacked / MODEL_FILE).is_file():
            return str(unpacked)
        return self._model

    def _load(self) -> object:
        if self._engine is not None:
            return self._engine

        from faster_whisper import WhisperModel

        logger.info("loading whisper model %s from %s", self._model, self._source())
        self._engine = WhisperModel(
            self._source(),
            device="cpu",
            compute_type=COMPUTE_TYPE,
            cpu_threads=self._cpu_threads,
            download_root=str(self._root),
            local_files_only=True,
        )
        return self._engine

    def _run(self, audio_path: Path) -> str:
        engine = self._load()
        segments, _ = engine.transcribe(  # type: ignore[attr-defined]
            str(audio_path),
            language=LANGUAGE,
            beam_size=BEAM_SIZE,
            vad_filter=True,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()

    async def transcribe(self, audio_path: Path) -> str:
        if not audio_path.is_file():
            raise TranscriptionError(f"no audio at {audio_path}")

        try:
            async with self._lock:
                text = await asyncio.to_thread(self._run, audio_path)
        except Exception as error:
            raise TranscriptionError(
                f"{self.model} failed on {audio_path.name}: {error}"
            ) from error

        if not text:
            raise TranscriptionError(f"{self.model} heard nothing in {audio_path.name}")
        return text
