"""Pipeline control endpoints."""

import asyncio
import json
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import StreamingResponse
from loguru import logger

from backend.config import settings
from backend.database import Database
from backend.models import PipelineRunResponse, RunPipelineRequest, RunSummary

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])

# In-memory SSE subscriber queues: run_id -> list[asyncio.Queue]
_subscribers: dict[str, list[asyncio.Queue]] = {}
# Active pipeline tasks
_active_runs: dict[str, asyncio.Task] = {}


def get_db() -> Database:
    from backend.main import db
    return db


async def broadcast(event: dict):
    """Send an event to all SSE subscribers for this run."""
    run_id = event.get("run_id", "")
    queues = _subscribers.get(run_id, [])
    for q in queues:
        await q.put(event)


@router.post("/run", response_model=PipelineRunResponse)
async def start_pipeline(
    body: RunPipelineRequest,
    background_tasks: BackgroundTasks,
    db: Database = Depends(get_db),
):
    """Start the DevFlow pipeline. Returns a run_id for SSE streaming."""
    run_id = str(uuid.uuid4())
    logger.info(f"Starting pipeline run: {run_id}")

    # Lazily import to avoid circular imports
    from orchestrator.pipeline import DevFlowPipeline

    pipeline = DevFlowPipeline(config=settings, db=db, broadcast_fn=broadcast)

    async def _run():
        try:
            await pipeline.run(run_id=run_id, custom_project=body.custom_project)
        except Exception as e:
            logger.error(f"Pipeline {run_id} crashed: {e}")
            await broadcast({"type": "pipeline_error", "run_id": run_id, "error": str(e)})
        finally:
            _active_runs.pop(run_id, None)

    task = asyncio.create_task(_run())
    _active_runs[run_id] = task
    return {"run_id": run_id}


@router.get("/status/{run_id}")
async def stream_status(run_id: str, db: Database = Depends(get_db)):
    """SSE endpoint — streams live stage and log events for a run."""

    async def event_generator():
        # Send current DB state immediately
        run = await db.get_run(run_id)
        if run:
            yield _sse({"type": "run_state", "run": run})

        # Subscribe to live events
        queue: asyncio.Queue = asyncio.Queue()
        _subscribers.setdefault(run_id, []).append(queue)

        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=25)
                    yield _sse(event)
                    if event.get("type") in ("pipeline_complete", "pipeline_error"):
                        break
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            subs = _subscribers.get(run_id, [])
            if queue in subs:
                subs.remove(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/runs", response_model=list[RunSummary])
async def list_runs(db: Database = Depends(get_db)):
    """List the last 20 pipeline runs."""
    runs = await db.list_runs(limit=20)
    return [_run_to_summary(r) for r in runs]


@router.get("/runs/{run_id}", response_model=RunSummary)
async def get_run(run_id: str, db: Database = Depends(get_db)):
    run = await db.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return _run_to_summary(run)


@router.post("/runs/{run_id}/retry", response_model=PipelineRunResponse)
async def retry_run(run_id: str, db: Database = Depends(get_db)):
    """Retry a failed run."""
    run = await db.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    # Re-use the project spec from the failed run
    custom_project = run.get("project_spec")
    new_run_id = str(uuid.uuid4())

    from orchestrator.pipeline import DevFlowPipeline

    pipeline = DevFlowPipeline(config=settings, db=db, broadcast_fn=broadcast)

    async def _run():
        try:
            await pipeline.run(run_id=new_run_id, custom_project=custom_project)
        except Exception as e:
            logger.error(f"Retry pipeline {new_run_id} crashed: {e}")
        finally:
            _active_runs.pop(new_run_id, None)

    task = asyncio.create_task(_run())
    _active_runs[new_run_id] = task
    return {"run_id": new_run_id}


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


def _run_to_summary(run: dict) -> dict:
    return {
        "id": run["id"],
        "project_name": run.get("project_name", ""),
        "status": run.get("status", "unknown"),
        "stage_statuses": run.get("stage_statuses", {}),
        "live_urls": run.get("live_urls", {}),
        "started_at": run.get("started_at", ""),
        "completed_at": run.get("completed_at"),
        "post_id": None,
    }
