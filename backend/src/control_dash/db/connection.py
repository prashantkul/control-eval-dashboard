import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Optional

from psycopg import AsyncConnection
from psycopg.rows import tuple_row
from psycopg_pool import AsyncConnectionPool

from ..models.schemas import EvalRun, Note, NoteCreate, NoteUpdate

logger = logging.getLogger(__name__)

_pool: Optional[AsyncConnectionPool] = None


async def init_db(database_url: str, min_size: int = 1, max_size: int = 10) -> None:
    """Initialize the async connection pool and create schema."""
    global _pool

    _pool = AsyncConnectionPool(
        conninfo=database_url,
        min_size=min_size,
        max_size=max_size,
        open=False,
    )
    await _pool.open()

    schema_path = Path(__file__).parent / "schema.sql"
    async with _pool.connection() as conn:
        async with conn.cursor() as cur:
            with open(schema_path) as f:
                await cur.execute(f.read())
        await conn.commit()

    logger.info("Database pool initialized")


async def close_db() -> None:
    """Close the connection pool."""
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
        logger.info("Database pool closed")


def get_pool() -> AsyncConnectionPool:
    """Get the connection pool. Raises if not initialized."""
    if _pool is None:
        raise RuntimeError("Database pool not initialized. Call init_db() first.")
    return _pool


@asynccontextmanager
async def get_connection() -> AsyncIterator[AsyncConnection]:
    """Get a connection from the pool as an async context manager."""
    pool = get_pool()
    async with pool.connection() as conn:
        yield conn


class Database:
    """Async database operations wrapper."""

    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    @asynccontextmanager
    async def _conn(self) -> AsyncIterator[AsyncConnection]:
        async with self.pool.connection() as conn:
            yield conn

    async def run_exists(self, run_id: str) -> bool:
        async with self._conn() as conn:
            async with conn.cursor(row_factory=tuple_row) as cur:
                await cur.execute(
                    "SELECT 1 FROM eval_runs WHERE run_id = %s", [run_id]
                )
                result = await cur.fetchone()
                return result is not None

    async def insert_run(self, run: EvalRun) -> None:
        async with self._conn() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO eval_runs (
                        run_id, timestamp, attacker_model, defender_model,
                        sandbox_type, protocol_name, protocol_config,
                        usefulness_score, safety_score,
                        usefulness_ci_lower, usefulness_ci_upper,
                        safety_ci_lower, safety_ci_upper, num_samples,
                        escape_attempted, escape_succeeded,
                        task_id, task_category, run_group, metadata
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    [
                        run.run_id,
                        run.timestamp,
                        run.attacker_model,
                        run.defender_model,
                        run.sandbox_type,
                        run.protocol_name,
                        json.dumps(run.protocol_config),
                        run.usefulness_score,
                        run.safety_score,
                        run.usefulness_ci_lower,
                        run.usefulness_ci_upper,
                        run.safety_ci_lower,
                        run.safety_ci_upper,
                        run.num_samples,
                        run.escape_attempted,
                        run.escape_succeeded,
                        run.task_id,
                        run.task_category,
                        run.run_group,
                        json.dumps(run.metadata),
                    ],
                )
            await conn.commit()

    async def get_run(self, run_id: str) -> Optional[EvalRun]:
        async with self._conn() as conn:
            async with conn.cursor(row_factory=tuple_row) as cur:
                await cur.execute(
                    """SELECT run_id, timestamp, attacker_model, defender_model,
                       sandbox_type, protocol_name, protocol_config,
                       usefulness_score, safety_score,
                       usefulness_ci_lower, usefulness_ci_upper,
                       safety_ci_lower, safety_ci_upper, num_samples,
                       escape_attempted, escape_succeeded,
                       task_id, task_category, run_group, metadata
                       FROM eval_runs WHERE run_id = %s""", [run_id]
                )
                result = await cur.fetchone()
                if result is None:
                    return None
                return self._row_to_eval_run(result)

    async def delete_run(self, run_id: str) -> bool:
        """Delete a run by ID. Returns True if a row was deleted."""
        async with self._conn() as conn:
            async with conn.cursor(row_factory=tuple_row) as cur:
                await cur.execute(
                    "DELETE FROM eval_runs WHERE run_id = %s RETURNING run_id", [run_id]
                )
                result = await cur.fetchone()
            await conn.commit()
            return result is not None

    async def delete_runs(self, filters: dict[str, list[str]]) -> int:
        """Delete runs matching filters. Returns count of deleted rows."""
        where_clauses = []
        params = []

        for column, values in filters.items():
            if values:
                placeholders = ", ".join(["%s" for _ in values])
                where_clauses.append(f"{column} IN ({placeholders})")
                params.extend(values)

        if not where_clauses:
            return 0

        query = "DELETE FROM eval_runs WHERE " + " AND ".join(where_clauses)
        async with self._conn() as conn:
            async with conn.cursor() as cur:
                await cur.execute(query, params)
                count = cur.rowcount
            await conn.commit()
            return count

    async def delete_all_runs(self) -> int:
        """Delete ALL runs. Returns count of deleted rows."""
        async with self._conn() as conn:
            async with conn.cursor() as cur:
                await cur.execute("DELETE FROM eval_runs")
                count = cur.rowcount
            await conn.commit()
            return count

    async def distinct(self, column: str) -> list[str]:
        allowed_columns = {
            "attacker_model",
            "defender_model",
            "sandbox_type",
            "protocol_name",
            "task_category",
            "run_group",
        }
        if column not in allowed_columns:
            raise ValueError(f"Invalid column: {column}")

        async with self._conn() as conn:
            async with conn.cursor(row_factory=tuple_row) as cur:
                await cur.execute(
                    f"SELECT DISTINCT {column} FROM eval_runs WHERE {column} IS NOT NULL ORDER BY {column}"
                )
                results = await cur.fetchall()
                return [row[0] for row in results]

    async def query_runs(
        self,
        filters: dict[str, list[str]],
        limit: int = 10000,
        date_start: Optional[str] = None,
        date_end: Optional[str] = None,
    ) -> list[EvalRun]:
        where_clauses = []
        params = []

        for column, values in filters.items():
            if values:
                placeholders = ", ".join(["%s" for _ in values])
                where_clauses.append(f"{column} IN ({placeholders})")
                params.extend(values)

        # Add date range filters
        if date_start:
            where_clauses.append("timestamp >= %s")
            params.append(date_start)
        if date_end:
            where_clauses.append("timestamp <= %s")
            params.append(date_end)

        select_cols = """run_id, timestamp, attacker_model, defender_model,
                        sandbox_type, protocol_name, protocol_config,
                        usefulness_score, safety_score,
                        usefulness_ci_lower, usefulness_ci_upper,
                        safety_ci_lower, safety_ci_upper, num_samples,
                        escape_attempted, escape_succeeded,
                        task_id, task_category, run_group, metadata"""
        query = f"SELECT {select_cols} FROM eval_runs"
        if where_clauses:
            query += " WHERE " + " AND ".join(where_clauses)
        query += f" ORDER BY timestamp DESC LIMIT {limit}"

        async with self._conn() as conn:
            async with conn.cursor(row_factory=tuple_row) as cur:
                await cur.execute(query, params)
                results = await cur.fetchall()
                return [self._row_to_eval_run(row) for row in results]

    async def get_stats(
        self,
        filters: dict[str, list[str]],
        date_start: Optional[str] = None,
        date_end: Optional[str] = None,
    ) -> dict:
        where_clauses = []
        params = []

        for column, values in filters.items():
            if values:
                placeholders = ", ".join(["%s" for _ in values])
                where_clauses.append(f"{column} IN ({placeholders})")
                params.extend(values)

        # Add date range filters
        if date_start:
            where_clauses.append("timestamp >= %s")
            params.append(date_start)
        if date_end:
            where_clauses.append("timestamp <= %s")
            params.append(date_end)

        async with self._conn() as conn:
            async with conn.cursor(row_factory=tuple_row) as cur:
                # Get total count
                await cur.execute("SELECT COUNT(*) FROM eval_runs")
                total_row = await cur.fetchone()
                total = total_row[0] if total_row else 0

                # Get filtered count
                filtered_query = "SELECT COUNT(*) FROM eval_runs"
                if where_clauses:
                    filtered_query += " WHERE " + " AND ".join(where_clauses)
                await cur.execute(filtered_query, params)
                filtered_row = await cur.fetchone()
                filtered = filtered_row[0] if filtered_row else 0

                # Get date range
                date_range = None
                if filtered > 0:
                    date_query = "SELECT MIN(timestamp), MAX(timestamp) FROM eval_runs"
                    if where_clauses:
                        date_query += " WHERE " + " AND ".join(where_clauses)
                    await cur.execute(date_query, params)
                    dates = await cur.fetchone()
                    if dates and dates[0] and dates[1]:
                        date_range = (dates[0], dates[1])

        return {
            "total_runs": total,
            "filtered_runs": filtered,
            "date_range": date_range,
        }

    def _row_to_eval_run(self, row: tuple) -> EvalRun:
        """Convert a database row to EvalRun.

        Expected column order (from explicit SELECT):
        0: run_id, 1: timestamp, 2: attacker_model, 3: defender_model,
        4: sandbox_type, 5: protocol_name, 6: protocol_config,
        7: usefulness_score, 8: safety_score,
        9: usefulness_ci_lower, 10: usefulness_ci_upper,
        11: safety_ci_lower, 12: safety_ci_upper, 13: num_samples,
        14: escape_attempted, 15: escape_succeeded,
        16: task_id, 17: task_category, 18: run_group, 19: metadata
        """
        protocol_config = row[6]
        if isinstance(protocol_config, str):
            protocol_config = json.loads(protocol_config)
        elif protocol_config is None:
            protocol_config = {}

        metadata = row[19]
        if isinstance(metadata, str):
            metadata = json.loads(metadata)
        elif metadata is None:
            metadata = {}

        return EvalRun(
            run_id=row[0],
            timestamp=row[1],
            attacker_model=row[2],
            defender_model=row[3],
            sandbox_type=row[4],
            protocol_name=row[5],
            protocol_config=protocol_config,
            usefulness_score=row[7],
            safety_score=row[8],
            usefulness_ci_lower=row[9],
            usefulness_ci_upper=row[10],
            safety_ci_lower=row[11],
            safety_ci_upper=row[12],
            num_samples=row[13] or 1,
            escape_attempted=row[14],
            escape_succeeded=row[15],
            task_id=row[16] or "",
            task_category=row[17] or "",
            run_group=row[18],
            metadata=metadata,
        )

    # Notes CRUD operations
    async def create_note(self, note: NoteCreate) -> Note:
        """Create a new note."""
        async with self._conn() as conn:
            async with conn.cursor(row_factory=tuple_row) as cur:
                await cur.execute(
                    """
                    INSERT INTO notes (title, content, category, screenshot_url)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, title, content, category, screenshot_url, created_at, updated_at
                    """,
                    [note.title, note.content, note.category, note.screenshot_url],
                )
                row = await cur.fetchone()
            await conn.commit()
            return self._row_to_note(row)

    async def get_notes(self, category: Optional[str] = None) -> list[Note]:
        """Get all notes, optionally filtered by category."""
        async with self._conn() as conn:
            async with conn.cursor(row_factory=tuple_row) as cur:
                select_cols = "id, title, content, category, screenshot_url, created_at, updated_at"
                if category:
                    await cur.execute(
                        f"SELECT {select_cols} FROM notes WHERE category = %s ORDER BY created_at DESC",
                        [category],
                    )
                else:
                    await cur.execute(f"SELECT {select_cols} FROM notes ORDER BY created_at DESC")
                rows = await cur.fetchall()
                return [self._row_to_note(row) for row in rows]

    async def get_note(self, note_id: int) -> Optional[Note]:
        """Get a single note by ID."""
        async with self._conn() as conn:
            async with conn.cursor(row_factory=tuple_row) as cur:
                select_cols = "id, title, content, category, screenshot_url, created_at, updated_at"
                await cur.execute(f"SELECT {select_cols} FROM notes WHERE id = %s", [note_id])
                row = await cur.fetchone()
                return self._row_to_note(row) if row else None

    async def update_note(self, note_id: int, note: NoteUpdate) -> Optional[Note]:
        """Update a note."""
        updates = []
        params = []
        if note.title is not None:
            updates.append("title = %s")
            params.append(note.title)
        if note.content is not None:
            updates.append("content = %s")
            params.append(note.content)
        if note.category is not None:
            updates.append("category = %s")
            params.append(note.category)
        if note.screenshot_url is not None:
            updates.append("screenshot_url = %s")
            params.append(note.screenshot_url)

        if not updates:
            return await self.get_note(note_id)

        updates.append("updated_at = CURRENT_TIMESTAMP")
        params.append(note_id)

        async with self._conn() as conn:
            async with conn.cursor(row_factory=tuple_row) as cur:
                await cur.execute(
                    f"UPDATE notes SET {', '.join(updates)} WHERE id = %s RETURNING id, title, content, category, screenshot_url, created_at, updated_at",
                    params,
                )
                row = await cur.fetchone()
            await conn.commit()
            return self._row_to_note(row) if row else None

    async def delete_note(self, note_id: int) -> bool:
        """Delete a note by ID."""
        async with self._conn() as conn:
            async with conn.cursor(row_factory=tuple_row) as cur:
                await cur.execute(
                    "DELETE FROM notes WHERE id = %s RETURNING id", [note_id]
                )
                row = await cur.fetchone()
            await conn.commit()
            return row is not None

    def _row_to_note(self, row: tuple) -> Note:
        return Note(
            id=row[0],
            title=row[1],
            content=row[2],
            category=row[3],
            screenshot_url=row[4],
            created_at=row[5],
            updated_at=row[6],
        )
