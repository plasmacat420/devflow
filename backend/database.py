"""SQLite database layer using aiosqlite."""

import json
from datetime import datetime, timezone
from pathlib import Path

import aiosqlite
from loguru import logger

CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS pipeline_runs (
    id TEXT PRIMARY KEY,
    project_name TEXT,
    project_spec TEXT,
    stage_statuses TEXT,
    live_urls TEXT,
    status TEXT DEFAULT 'running',
    started_at TEXT,
    completed_at TEXT,
    duration_seconds INTEGER
);

CREATE TABLE IF NOT EXISTS stage_logs (
    id TEXT PRIMARY KEY,
    run_id TEXT,
    stage TEXT,
    level TEXT,
    message TEXT,
    timestamp TEXT,
    FOREIGN KEY (run_id) REFERENCES pipeline_runs(id)
);

CREATE TABLE IF NOT EXISTS linkedin_posts (
    id TEXT PRIMARY KEY,
    run_id TEXT,
    project_name TEXT,
    post_text TEXT,
    full_text TEXT,
    hashtags TEXT,
    screenshot_path TEXT,
    status TEXT DEFAULT 'pending_approval',
    created_at TEXT,
    approved_at TEXT,
    posted_at TEXT,
    post_url TEXT,
    FOREIGN KEY (run_id) REFERENCES pipeline_runs(id)
);
"""


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path

    async def init(self):
        """Create tables if they don't exist."""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(CREATE_TABLES_SQL)
            await db.commit()
        logger.info(f"Database initialised: {self.db_path}")

    async def save_run(self, run) -> None:
        """Insert or replace a pipeline run record."""
        from orchestrator.pipeline import PipelineRun

        if isinstance(run, PipelineRun):
            run_dict = run.to_dict()
        else:
            run_dict = run

        stage_statuses = run_dict.get("stage_statuses", {})
        if not isinstance(stage_statuses, str):
            stage_statuses = json.dumps(stage_statuses)

        live_urls = run_dict.get("live_urls", {})
        if not isinstance(live_urls, str):
            live_urls = json.dumps(live_urls)

        project_spec = run_dict.get("project_spec", {})
        if not isinstance(project_spec, str):
            project_spec = json.dumps(project_spec)

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT OR REPLACE INTO pipeline_runs
                (id, project_name, project_spec, stage_statuses, live_urls, status, started_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_dict["id"],
                    run_dict.get("project_name", ""),
                    project_spec,
                    stage_statuses,
                    live_urls,
                    run_dict.get("status", "running"),
                    run_dict.get("started_at", ""),
                    run_dict.get("completed_at"),
                ),
            )
            await db.commit()

    async def get_run(self, run_id: str) -> dict | None:
        """Fetch a single run by ID."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM pipeline_runs WHERE id = ?", (run_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                return _parse_run_row(dict(row))

    async def list_runs(self, limit: int = 20) -> list[dict]:
        """List recent pipeline runs."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT ?", (limit,)
            ) as cursor:
                rows = await cursor.fetchall()
                return [_parse_run_row(dict(r)) for r in rows]

    async def save_linkedin_post(self, post: dict) -> None:
        """Insert a LinkedIn post record."""
        hashtags = post.get("hashtags", [])
        if not isinstance(hashtags, str):
            hashtags = json.dumps(hashtags)

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT OR REPLACE INTO linkedin_posts
                (id, run_id, project_name, post_text, full_text, hashtags,
                 screenshot_path, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    post["id"],
                    post.get("run_id", ""),
                    post.get("project_name", ""),
                    post.get("post_text", ""),
                    post.get("full_text", ""),
                    hashtags,
                    post.get("suggested_image"),
                    post.get("status", "pending_approval"),
                    post.get("created_at", datetime.now(timezone.utc).isoformat()),
                ),
            )
            await db.commit()

    async def get_linkedin_post(self, post_id: str) -> dict | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM linkedin_posts WHERE id = ?", (post_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                return _parse_post_row(dict(row))

    async def list_linkedin_posts(self, limit: int = 20) -> list[dict]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM linkedin_posts ORDER BY created_at DESC LIMIT ?", (limit,)
            ) as cursor:
                rows = await cursor.fetchall()
                return [_parse_post_row(dict(r)) for r in rows]

    async def update_linkedin_post(self, post_id: str, updates: dict) -> None:
        """Update specific fields of a LinkedIn post."""
        allowed = {"post_text", "full_text", "hashtags", "status", "approved_at", "posted_at", "post_url"}
        fields = {k: v for k, v in updates.items() if k in allowed}
        if not fields:
            return

        set_clause = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [post_id]

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                f"UPDATE linkedin_posts SET {set_clause} WHERE id = ?", values
            )
            await db.commit()

    async def list_pending_posts(self) -> list[dict]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM linkedin_posts WHERE status = 'pending_approval' ORDER BY created_at DESC"
            ) as cursor:
                rows = await cursor.fetchall()
                return [_parse_post_row(dict(r)) for r in rows]


def _parse_run_row(row: dict) -> dict:
    for key in ("stage_statuses", "live_urls", "project_spec"):
        val = row.get(key)
        if isinstance(val, str):
            try:
                row[key] = json.loads(val)
            except (json.JSONDecodeError, TypeError):
                row[key] = {}
    return row


def _parse_post_row(row: dict) -> dict:
    val = row.get("hashtags")
    if isinstance(val, str):
        try:
            row["hashtags"] = json.loads(val)
        except (json.JSONDecodeError, TypeError):
            row["hashtags"] = []
    return row
