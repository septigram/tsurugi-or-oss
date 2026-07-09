"""In-memory structured log ring buffer for LogPanel."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

_MAX_ENTRIES = 1000
_lock = threading.Lock()
_seq = 0
_buffer: list[dict[str, Any]] = []


def log_event(event: str, **fields: Any) -> int:
    global _seq
    with _lock:
        _seq += 1
        entry = {
            "seq": _seq,
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "event": event,
            **fields,
        }
        _buffer.append(entry)
        if len(_buffer) > _MAX_ENTRIES:
            del _buffer[: len(_buffer) - _MAX_ENTRIES]
        return _seq


def get_recent(after: int = 0) -> dict[str, Any]:
    with _lock:
        items = [e for e in _buffer if e["seq"] > after]
        next_cursor = items[-1]["seq"] if items else after
    return {"items": items, "next_cursor": next_cursor}
