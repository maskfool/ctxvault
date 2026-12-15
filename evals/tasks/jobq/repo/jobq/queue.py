"""The queue: what callers use."""
import json

from .clock import SystemClock
from .store import Store


class Queue:
    def __init__(self, path: str = ":memory:", clock=None):
        self.clock = clock or SystemClock()
        self.store = Store(path, self.clock)

    def enqueue(self, kind: str, payload: dict) -> int:
        return self.store.add(kind, json.dumps(payload))

    def claim(self):
        """Take the next job and mark it running, or return None."""
        row = self.store.db.execute(
            "SELECT id FROM jobs WHERE state = 'queued' ORDER BY id LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        self.store.transition(row["id"], "running")
        return self.store.get(row["id"])
