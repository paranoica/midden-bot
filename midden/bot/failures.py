from __future__ import annotations

from midden.bot import texts

DETAIL_LIMIT = 200


def failure_text(error: Exception) -> str:
    reason = getattr(error, "reason", "")
    known = texts.MODEL_FAILURES.get(str(reason))
    if known is None:
        return texts.MODEL_FAILED.format(reason=str(error)[:DETAIL_LIMIT])

    return known + texts.MODEL_FAILURE_DETAIL.format(detail=str(error)[:DETAIL_LIMIT])
