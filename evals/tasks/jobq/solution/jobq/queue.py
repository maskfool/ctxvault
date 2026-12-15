"""The queue: what callers use."""
import json

from .clock import SystemClock
from .store import STATES, Store


class Queue:
    def __init__(self, path: str = ":memory:", clock=None, *, max_attempts: int = 5,
                 base_delay: float = 1.0, max_delay: float = 60.0, lease: float = 30.0):
        self.clock = clock or SystemClock()
        self.store = Store(path, self.clock)
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.lease = lease

    def enqueue(self, kind: str, payload: dict, key: str | None = None) -> int:
        if key is not None:
            row = self.store.db.execute(
                "SELECT id FROM jobs WHERE key = ? AND state IN ('queued', 'running')", (key,)
            ).fetchone()
            if row:
                return row["id"]
        return self.store.add(kind, json.dumps(payload), key)

    def claim(self):
        """Take the next job and mark it running, or return None."""
        now = self.clock.now()
        self._reclaim(now)
        row = self.store.db.execute(
            "SELECT id, attempts FROM jobs WHERE state = 'queued' AND run_at <= ? ORDER BY run_at, id LIMIT 1",
            (now,),
        ).fetchone()
        if row is None:
            return None
        self.store.transition(row["id"], "running", attempts=row["attempts"] + 1, leased_until=now + self.lease)
        return self.store.get(row["id"])

    def retry(self, job, note: str) -> None:
        if job["attempts"] >= self.max_attempts:
            self.store.transition(job["id"], "dead", note)
            return
        delay = min(self.max_delay, self.base_delay * 2 ** (job["attempts"] - 1))
        self.store.transition(job["id"], "queued", note, run_at=self.clock.now() + delay)

    def requeue(self, job_id: int) -> None:
        self.store.transition(job_id, "queued", "requeued", attempts=0, run_at=self.clock.now())

    def stats(self) -> dict[str, int]:
        rows = self.store.db.execute("SELECT state, COUNT(*) AS n FROM jobs GROUP BY state")
        return dict.fromkeys(STATES, 0) | {row["state"]: row["n"] for row in rows}

    def _reclaim(self, now: float) -> None:
        expired = self.store.db.execute(
            "SELECT id, attempts FROM jobs WHERE state = 'running' AND leased_until <= ?", (now,)
        ).fetchall()
        for job in expired:
            if job["attempts"] >= self.max_attempts:
                self.store.transition(job["id"], "dead", "lease expired")
            else:
                self.store.transition(job["id"], "queued", "lease expired", run_at=now)
