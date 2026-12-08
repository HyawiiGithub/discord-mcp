"""Small per-channel cursor state persisted to JSON."""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Dict, Optional


class CursorStore:
    """Persist the last-seen message id per channel.

    File format: {"channels": {"<id>": {"after": "<msg_id>", "updated_at": <ts>}}}
    """

    def __init__(self, path: str | None = None) -> None:
        self.path = Path(path or os.getenv("CURSOR_PATH", "data/cursor.json"))
        self._lock = threading.Lock()
        self._data: Dict[str, dict] = {"channels": {}}
        self._load()

    def _load(self) -> None:
        try:
            if self.path.exists():
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict) and isinstance(raw.get("channels"), dict):
                    self._data = raw
        except (OSError, ValueError, json.JSONDecodeError):
            self._data = {"channels": {}}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def get(self, channel_id: str) -> Optional[str]:
        with self._lock:
            return self._data.get("channels", {}).get(str(channel_id), {}).get("after")

    def set(self, channel_id: str, message_id: str) -> None:
        with self._lock:
            self._data.setdefault("channels", {})[str(channel_id)] = {
                "after": str(message_id),
                "updated_at": time.time(),
            }
            self._save()

    def reset(self, channel_id: str | None = None) -> None:
        with self._lock:
            if channel_id is None:
                self._data = {"channels": {}}
            else:
                self._data.get("channels", {}).pop(str(channel_id), None)
            self._save()

    def all(self) -> Dict[str, str]:
        with self._lock:
            return {k: v.get("after") for k, v in self._data.get("channels", {}).items()}
