from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class InputPin:
    project_id: int
    msg_id_to: int
    compact_ids: tuple[int, ...]

    @classmethod
    def of(cls, project_id: int, msg_id_to: int, compact_ids: Sequence[int]) -> InputPin:
        return cls(project_id=project_id, msg_id_to=msg_id_to, compact_ids=tuple(compact_ids))

    def encode(self) -> str:
        return json.dumps(list(self.compact_ids), separators=(",", ":"))

    @classmethod
    def decode(cls, project_id: int, msg_id_to: int, compact_ids: str) -> InputPin:
        decoded = json.loads(compact_ids)
        return cls.of(project_id, msg_id_to, [int(item) for item in decoded])
