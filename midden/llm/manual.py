from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from midden.db.repositories import ManualRequest, ManualRequestRepository
from midden.llm.base import PromptKind, Tier
from midden.llm.prompt_meta import fingerprint
from midden.prompts.pin import InputPin


@dataclass(frozen=True, slots=True)
class CallContext:
    requester_id: int
    kind: PromptKind
    project_id: int | None = None
    pin: InputPin | None = None
    variant: str = ""


class ManualPending(Exception):
    def __init__(self, request: ManualRequest, path: Path) -> None:
        super().__init__(f"manual request {request.seq} is waiting for an answer")
        self.request = request
        self.path = path


def prompt_filename(seq: int) -> str:
    return f"out_{seq:03d}.txt"


class ManualLLM:
    def __init__(
        self,
        requests: ManualRequestRepository,
        prompts_dir: Path,
        tier: Tier,
        context: CallContext,
        model: str = "manual",
    ) -> None:
        self.requests = requests
        self.prompts_dir = prompts_dir
        self.tier = tier
        self.context = context
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    async def complete(self, prompt: str) -> str:
        digest = fingerprint(prompt)

        answered = self.requests.answered_for(digest)
        if answered is not None and answered.response is not None:
            return answered.response

        pending = self.requests.pending_for(digest)
        if pending is not None:
            raise ManualPending(pending, self._write(pending.seq, prompt))

        pin = self.context.pin
        request = self.requests.add(
            requester_id=self.context.requester_id,
            project_id=self.context.project_id,
            kind=self._kind_value(),
            tier=self.tier.value,
            prompt=prompt,
            prompt_hash=digest,
            pin_msg_id_to=pin.msg_id_to if pin else 0,
            pin_compact_ids=pin.encode() if pin else "[]",
            pin_research_id_to=pin.research_id_to if pin else 0,
        )
        raise ManualPending(request, self._write(request.seq, prompt))

    def _kind_value(self) -> str:
        if self.context.variant:
            return f"{self.context.kind.value}:{self.context.variant}"
        return self.context.kind.value

    def _write(self, seq: int, prompt: str) -> Path:
        self.prompts_dir.mkdir(parents=True, exist_ok=True)
        path = self.prompts_dir / prompt_filename(seq)
        path.write_text(prompt, encoding="utf-8")
        return path
