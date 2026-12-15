"""SQLite storage: the schema, and the one place a job changes state."""
import sqlite3

MIGRATIONS = [
    """
    CREATE TABLE jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL,
        payload TEXT NOT NULL,
        state TEXT NOT NULL CHECK (state IN ('queued', 'running', 'done', 'failed')),
        created_at REAL NOT NULL
    );
    CREATE TABLE events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER NOT NULL,
        at REAL NOT NULL,
        from_state TEXT NOT NULL,
        to_state TEXT NOT NULL,
        note TEXT NOT NULL
    );
    """,
]

LEGAL_MOVES = {
    ("queued", "running"),
    ("running", "done"),
    ("running", "failed"),
}


class IllegalMove(Exception):
    pass


class Store:
    def __init__(self, path: str, clock):
        self.clock = clock
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self._migrate()

    def _migrate(self) -> None:
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
            self.db.executescript(script)
            self.db.execute(f"PRAGMA user_version = {number}")
        self.db.commit()

    def add(self, kind: str, payload: str) -> int:
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO jobs (kind, payload, state, created_at) VALUES (?, ?, 'queued', ?)",
                (kind, payload, self.clock.now()),
            )
        return cursor.lastrowid

    def get(self, job_id: int) -> sqlite3.Row:
        return self.db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()

    def events(self, job_id: int) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM events WHERE job_id = ? ORDER BY id", (job_id,)).fetchall()

    def transition(self, job_id: int, to: str, note: str = "") -> None:
        current = self.get(job_id)["state"]
        if (current, to) not in LEGAL_MOVES:
            raise IllegalMove(f"job {job_id}: {current} -> {to}")
        with self.db:
            self.db.execute("UPDATE jobs SET state = ? WHERE id = ?", (to, job_id))
            self.db.execute(
                "INSERT INTO events (job_id, at, from_state, to_state, note) VALUES (?, ?, ?, ?, ?)",
                (job_id, self.clock.now(), current, to, note),
            )
