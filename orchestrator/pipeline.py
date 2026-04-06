"""Main pipeline orchestrator — coordinates all 7 DevFlow stages."""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from loguru import logger
from openai import AsyncOpenAI

from orchestrator.stages.builder import run_claude_code
from orchestrator.stages.capture import capture_demo
from orchestrator.stages.deployer import deploy_project
from orchestrator.stages.fixer import attempt_fix
from orchestrator.stages.idea_engine import generate_claude_code_prompt, pick_next_project
from orchestrator.stages.poster import generate_post, save_post_draft
from orchestrator.stages.validator import validate_project


class StageStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


STAGE_NAMES = ["idea", "build", "validate", "deploy", "capture", "post"]


@dataclass
class PipelineRun:
    id: str
    project_name: str = ""
    project_spec: dict = field(default_factory=dict)
    stage_statuses: dict = field(default_factory=dict)
    logs: list[dict] = field(default_factory=list)
    live_urls: dict = field(default_factory=dict)
    post_id: str | None = None
    status: str = "running"
    started_at: str = ""
    completed_at: str = ""

    def __post_init__(self):
        for name in STAGE_NAMES:
            self.stage_statuses.setdefault(name, StageStatus.PENDING)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_name": self.project_name,
            "project_spec": self.project_spec,
            "stage_statuses": {k: v.value for k, v in self.stage_statuses.items()},
            "live_urls": self.live_urls,
            "post_id": self.post_id,
            "status": self.status,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }


class DevFlowPipeline:
    def __init__(self, config, db, broadcast_fn):
        self.config = config
        self.db = db
        self.broadcast = broadcast_fn
        self._openai = AsyncOpenAI(api_key=config.OPENAI_API_KEY)

    async def run(self, run_id: str, custom_project: dict | None = None):
        """
        Main pipeline entry point.
        If custom_project is provided, skip idea_engine and use it directly.
        Stages run sequentially; non-fatal failures don't abort the pipeline.
        """
        run = PipelineRun(id=run_id, started_at=_now())
        await self.db.save_run(run)

        # --- Stage 1: Idea Engine ---
        if custom_project:
            run.project_spec = custom_project
            run.project_name = custom_project.get("name", "custom-project")
            run.stage_statuses["idea"] = StageStatus.SKIPPED
            await self._broadcast_stage_update(run, "idea", StageStatus.SKIPPED)
        else:
            await self._run_stage(run, "idea", self._stage_idea)
            if run.status == "failed":
                await self._finish(run)
                return

        # --- Stage 2: Build ---
        await self._run_stage(run, "build", self._stage_build)
        if run.status == "failed":
            await self._finish(run)
            return

        # --- Stage 3 + 4: Validate + Fix loop ---
        await self._run_validate_fix_loop(run)
        if run.status == "failed":
            await self._finish(run)
            return

        # --- Stage 5: Deploy ---
        await self._run_stage(run, "deploy", self._stage_deploy)

        # --- Stage 6: Capture (non-fatal) ---
        await self._run_stage(run, "capture", self._stage_capture, fatal=False)

        # --- Stage 7: Post ---
        await self._run_stage(run, "post", self._stage_post, fatal=False)

        await self._finish(run)

    # -------------------------------------------------------------------------
    # Stage implementations
    # -------------------------------------------------------------------------

    async def _stage_idea(self, run: PipelineRun):
        spec = await pick_next_project(self._openai, self.config.GITHUB_TOKEN or None)
        spec["claude_code_prompt"] = await generate_claude_code_prompt(spec, self._openai)
        run.project_spec = spec
        run.project_name = spec["name"]
        await self.db.save_run(run)
        return spec

    async def _stage_build(self, run: PipelineRun):
        base_dir = Path(self.config.PROJECTS_BASE_DIR)
        result = await run_claude_code(
            project_name=run.project_name,
            prompt=run.project_spec["claude_code_prompt"],
            base_dir=base_dir,
            log_callback=lambda line: self._log_and_broadcast(run, line),
            timeout_seconds=self.config.CLAUDE_TIMEOUT_SECONDS,
        )
        if not result["success"]:
            raise RuntimeError(
                f"Claude Code exited {result['exit_code']} after {result['duration_seconds']}s"
            )
        return result

    async def _run_validate_fix_loop(self, run: PipelineRun):
        """Run validation and auto-fix loop (max MAX_FIX_ATTEMPTS retries)."""
        project_dir = Path(self.config.PROJECTS_BASE_DIR) / run.project_name
        max_attempts = self.config.MAX_FIX_ATTEMPTS

        for attempt in range(max_attempts + 1):
            # Validate
            run.stage_statuses["validate"] = StageStatus.RUNNING
            await self._broadcast_stage_update(run, "validate", StageStatus.RUNNING)

            validation = await validate_project(project_dir)

            if validation.success:
                run.stage_statuses["validate"] = StageStatus.SUCCESS
                await self._broadcast_stage_update(run, "validate", StageStatus.SUCCESS)
                self._log(run, f"Validation passed ({len(validation.passed)} checks)")
                return

            # Validation failed
            summary = validation.summary()
            self._log(run, summary, level="warning")

            if attempt >= max_attempts:
                run.stage_statuses["validate"] = StageStatus.FAILED
                await self._broadcast_stage_update(run, "validate", StageStatus.FAILED)
                self._log(
                    run,
                    f"Validation failed after {max_attempts} fix attempts — marking for manual review",
                    level="error",
                )
                run.status = "needs_review"
                await self.db.save_run(run)
                return

            # Auto-fix
            self._log(run, f"Auto-fix attempt {attempt + 1}/{max_attempts}...")
            fixed = await attempt_fix(
                project_dir=project_dir,
                validation_result=validation,
                attempt=attempt + 1,
                client=self._openai,
                log_callback=lambda line: self._log_and_broadcast(run, line),
                base_dir=Path(self.config.PROJECTS_BASE_DIR),
                timeout_seconds=900,
            )

            if not fixed:
                self._log(run, f"Fix attempt {attempt + 1} did not complete cleanly", "warning")

    async def _stage_deploy(self, run: PipelineRun):
        project_dir = Path(self.config.PROJECTS_BASE_DIR) / run.project_name
        spec = run.project_spec
        topics = spec.get("stack", []) + ["python", "open-source"]
        topics = [t.lower().replace(" ", "-")[:35] for t in topics[:20]]

        secrets = {
            "RENDER_API_KEY": self.config.RENDER_API_KEY,
        }
        if self.config.GITHUB_TOKEN:
            secrets["GH_TOKEN"] = self.config.GITHUB_TOKEN

        urls = await deploy_project(
            project_dir=project_dir,
            project_name=run.project_name,
            description=spec.get("description", ""),
            topics=topics,
            secrets=secrets,
            render_api_key=self.config.RENDER_API_KEY,
            github_token=self.config.GITHUB_TOKEN or "",
            log_callback=lambda msg: self._log_and_broadcast(run, msg),
            github_username=self.config.GITHUB_USERNAME,
        )
        run.live_urls = urls
        await self.db.save_run(run)
        return urls

    async def _stage_capture(self, run: PipelineRun):
        pages_url = run.live_urls.get("pages_url", "")
        if not pages_url:
            raise RuntimeError("No Pages URL to capture")

        captures_dir = Path(self.config.CAPTURES_DIR)
        result = await capture_demo(
            pages_url=pages_url,
            project_name=run.project_name,
            output_dir=captures_dir,
        )
        return result

    async def _stage_post(self, run: PipelineRun):
        # Find screenshot from capture stage
        captures_dir = Path(self.config.CAPTURES_DIR)
        screenshot = captures_dir / f"{run.project_name}_screenshot.png"
        screenshot_path = str(screenshot) if screenshot.exists() else None

        post = await generate_post(
            project_spec=run.project_spec,
            live_urls=run.live_urls,
            screenshot_path=screenshot_path,
            client=self._openai,
        )
        post["run_id"] = run.id
        post_id = await save_post_draft(post, self.db)
        run.post_id = post_id
        await self.db.save_run(run)
        return post

    # -------------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------------

    async def _run_stage(self, run: PipelineRun, stage_name: str, stage_fn, fatal: bool = True):
        run.stage_statuses[stage_name] = StageStatus.RUNNING
        await self._broadcast_stage_update(run, stage_name, StageStatus.RUNNING)
        self._log(run, f"Starting stage: {stage_name}")

        try:
            result = await stage_fn(run)
            run.stage_statuses[stage_name] = StageStatus.SUCCESS
            await self._broadcast_stage_update(run, stage_name, StageStatus.SUCCESS, result=result)
            self._log(run, f"Stage {stage_name} complete")
        except Exception as e:
            run.stage_statuses[stage_name] = StageStatus.FAILED
            error_msg = str(e)
            self._log(run, f"Stage {stage_name} failed: {error_msg}", level="error")
            await self._broadcast_stage_update(
                run, stage_name, StageStatus.FAILED, error=error_msg
            )
            if fatal:
                run.status = "failed"
            await self.db.save_run(run)

    async def _finish(self, run: PipelineRun):
        if run.status == "running":
            run.status = "completed"
        run.completed_at = _now()
        await self.db.save_run(run)
        await self.broadcast({"type": "pipeline_complete", "run": run.to_dict()})
        logger.info(f"Pipeline {run.id} finished: {run.status}")

    def _log(self, run: PipelineRun, message: str, level: str = "info"):
        entry = {"timestamp": _now(), "level": level, "message": message}
        run.logs.append(entry)
        asyncio.create_task(self.broadcast({"type": "log", "run_id": run.id, "entry": entry}))
        getattr(logger, level, logger.info)(f"[{run.id[:8]}] {message}")

    async def _log_and_broadcast(self, run: PipelineRun, message: str):
        self._log(run, message)

    async def _broadcast_stage_update(
        self,
        run: PipelineRun,
        stage: str,
        status: StageStatus,
        result=None,
        error: str | None = None,
    ):
        payload = {
            "type": f"stage_{status.value}",
            "run_id": run.id,
            "stage": stage,
            "stage_statuses": {k: v.value for k, v in run.stage_statuses.items()},
        }
        if result is not None and isinstance(result, dict):
            payload["result"] = result
        if error:
            payload["error"] = error
        await self.broadcast(payload)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
