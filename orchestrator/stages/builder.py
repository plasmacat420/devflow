"""Stage 2 — Builder: runs Claude Code CLI to build the project."""

import time
from pathlib import Path

from loguru import logger

from orchestrator.utils.windows import find_claude_cli, stream_command


async def run_claude_code(
    project_name: str,
    prompt: str,
    base_dir: Path,
    log_callback,
    timeout_seconds: int = 1800,
) -> dict:
    """
    1. Create project directory inside base_dir
    2. Write prompt to PROMPT.md
    3. Run Claude Code CLI: claude --print @PROMPT.md
    4. Stream stdout line by line to log_callback
    5. Return result dict with success, exit_code, output, project_dir, duration
    """
    project_dir = base_dir / project_name
    project_dir.mkdir(parents=True, exist_ok=True)

    prompt_file = project_dir / "PROMPT.md"
    prompt_file.write_text(prompt, encoding="utf-8")
    logger.info(f"Wrote prompt to {prompt_file} ({len(prompt)} chars)")

    claude_cmd = find_claude_cli()
    logger.info(f"Found Claude CLI: {claude_cmd}")

    cmd = [claude_cmd, "--print", "@PROMPT.md"]

    async def wrapped_callback(line: str):
        logger.debug(f"[claude] {line}")
        if log_callback:
            await log_callback(line)

    start = time.time()
    exit_code, output = await stream_command(
        cmd,
        cwd=project_dir,
        timeout=timeout_seconds,
        log_callback=wrapped_callback,
    )
    duration = int(time.time() - start)

    success = exit_code == 0
    if success:
        logger.info(f"Claude Code completed in {duration}s")
    else:
        logger.error(f"Claude Code exited with code {exit_code} after {duration}s")

    return {
        "success": success,
        "exit_code": exit_code,
        "output": output,
        "project_dir": str(project_dir),
        "duration_seconds": duration,
    }
