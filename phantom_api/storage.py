import json
import sqlite3
from pathlib import Path
from typing import Any


class RunRepository:
    """Durable local storage for safe, synthetic PHANTOM run records."""

    def __init__(self, database_path: Path | str) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS synthetic_runs (
                    id TEXT PRIMARY KEY,
                    completed_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_synthetic_runs_completed_at "
                "ON synthetic_runs(completed_at DESC)"
            )

    def record(self, run: dict[str, Any]) -> dict[str, Any]:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO synthetic_runs (id, completed_at, payload) VALUES (?, ?, ?)",
                (run["id"], run["completed_at"], json.dumps(run, sort_keys=True)),
            )
        return run

    def list_runs(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM synthetic_runs ORDER BY completed_at DESC, rowid DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM synthetic_runs WHERE id = ?", (run_id,)
            ).fetchone()
        return json.loads(row["payload"]) if row else None
