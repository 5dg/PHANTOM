import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Lock
from typing import Any

from phantom_api.timestamps import stored_sort_key

BUSY_TIMEOUT_SECONDS = 30


class RunRepository:
    """Durable local storage for safe, synthetic PHANTOM run records."""

    def __init__(self, database_path: Path | str) -> None:
        self.database_path = Path(database_path).absolute()
        self._initialize_lock = Lock()
        self._initialized = False

    def initialize(self) -> None:
        with self._initialize_lock:
            if self._initialized:
                return
            self.database_path.parent.mkdir(parents=True, exist_ok=True)
            with closing(self._open()) as connection, self._write(connection):
                self._migrate(connection)
            self._initialized = True

    def _open(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path, timeout=BUSY_TIMEOUT_SECONDS, isolation_level=None
        )
        connection.row_factory = sqlite3.Row
        return connection

    def _connect(self) -> closing[sqlite3.Connection]:
        self.initialize()
        return closing(self._open())

    @contextmanager
    def _write(self, connection: sqlite3.Connection) -> Iterator[None]:
        connection.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            connection.rollback()
            raise
        connection.commit()

    def _migrate(self, connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS synthetic_runs (
                id TEXT PRIMARY KEY,
                completed_at TEXT NOT NULL,
                payload TEXT NOT NULL,
                completed_at_utc TEXT
            )
            """
        )
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(synthetic_runs)")}
        if "completed_at_utc" not in columns:
            connection.execute("ALTER TABLE synthetic_runs ADD COLUMN completed_at_utc TEXT")
        connection.execute("DROP INDEX IF EXISTS idx_synthetic_runs_completed_at")
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_synthetic_runs_completed_at_utc "
            "ON synthetic_runs(completed_at_utc DESC)"
        )
        unsorted_rows = connection.execute(
            "SELECT id, completed_at FROM synthetic_runs WHERE completed_at_utc IS NULL"
        ).fetchall()
        connection.executemany(
            "UPDATE synthetic_runs SET completed_at_utc = ? WHERE id = ?",
            [(stored_sort_key(row["completed_at"]), row["id"]) for row in unsorted_rows],
        )

    def record(self, run: dict[str, Any]) -> dict[str, Any]:
        return self.record_all([run])[0]

    def record_all(self, runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rows = [
            (
                run["id"],
                run["completed_at"],
                json.dumps(run, sort_keys=True),
                stored_sort_key(run["completed_at"]),
            )
            for run in runs
        ]
        with self._connect() as connection, self._write(connection):
            connection.executemany(
                "INSERT INTO synthetic_runs (id, completed_at, payload, completed_at_utc) VALUES (?, ?, ?, ?)",
                rows,
            )
        return runs

    def list_runs(self, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM synthetic_runs "
                "ORDER BY completed_at_utc DESC, rowid DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def iter_all_runs(self) -> Iterator[dict[str, Any]]:
        with self._connect() as connection:
            for row in connection.execute(
                "SELECT payload FROM synthetic_runs ORDER BY completed_at_utc DESC, rowid DESC"
            ):
                yield json.loads(row["payload"])

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM synthetic_runs WHERE id = ?", (run_id,)
            ).fetchone()
        return json.loads(row["payload"]) if row else None
