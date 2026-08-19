from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class InputPin:
    project_id: int
    msg_id_to: int
    compact_ids: tuple[int, ...]
    research_id_to: int = 0

    @classmethod
    def of(
        cls,
        project_id: int,
        msg_id_to: int,
        compact_ids: Sequence[int],
        research_id_to: int = 0,
    ) -> InputPin:
        return cls(
            project_id=project_id,
            msg_id_to=msg_id_to,
            compact_ids=tuple(compact_ids),
            research_id_to=research_id_to,
        )

    def encode(self) -> str:
        return json.dumps(list(self.compact_ids), separators=(",", ":"))

    @classmethod
    def decode(
        cls, project_id: int, msg_id_to: int, compact_ids: str, research_id_to: int = 0
    ) -> InputPin:
        decoded = json.loads(compact_ids)
        return cls.of(project_id, msg_id_to, [int(item) for item in decoded], research_id_to)
