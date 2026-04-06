"""Stage 2 — Builder: runs Claude Code CLI to build the project."""

import os
import shutil
from pathlib import Path

from loguru import logger


async def prepare_project_directory(base_dir: Path, project_name: str) -> Path:
    """
    Create a clean project directory OUTSIDE DevFlow's git repo.
    base_dir should be ~/devflow_projects/ — completely separate from DevFlow.
    """
    project_dir = base_dir / project_name

    # If directory exists from a previous failed attempt, clean it
    if project_dir.exists():
        shutil.rmtree(project_dir)

    project_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Project directory: {project_dir}")
    return project_dir


async def run_claude_code(
    project_dir: Path,
    prompt: str,
    log_callback,
    timeout: int = 1800,
) -> dict:
    """
    Run Claude Code CLI in the project directory.
    Windows-safe subprocess execution with live stdout streaming.
    """
    import asyncio

    # Write prompt to file
    prompt_file = project_dir / "PROMPT.md"
    prompt_file.write_text(prompt, encoding="utf-8")
    logger.info(f"Wrote prompt: {len(prompt)} chars → {prompt_file}")

    # Find Claude CLI
    claude_cmd = None
    for cmd in ["claude", "claude.cmd"]:
        if shutil.which(cmd):
            claude_cmd = cmd
            break

    if not claude_cmd:
        npm_path = Path.home() / "AppData" / "Roaming" / "npm" / "claude.cmd"
        if npm_path.exists():
            claude_cmd = str(npm_path)

    if not claude_cmd:
        raise FileNotFoundError(
            "Claude CLI not found. Run: npm install -g @anthropic-ai/claude-code"
        )

    logger.info(f"Using Claude CLI: {claude_cmd}")
    start_time = asyncio.get_event_loop().time()

    env = {**os.environ, "CLAUDE_NO_INTERACTIVE": "1"}

    process = await asyncio.create_subprocess_exec(
        claude_cmd,
        "--print",
        "@PROMPT.md",
        cwd=str(project_dir),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=env,
    )

    output_lines = []

    async def read_output():
        while True:
            line = await process.stdout.readline()
            if not line:
                break
            decoded = line.decode("utf-8", errors="replace").rstrip()
            output_lines.append(decoded)
            if log_callback:
                await log_callback(decoded)

    try:
        await asyncio.wait_for(read_output(), timeout=timeout)
        await process.wait()
    except asyncio.TimeoutError:
        process.kill()
        return {
            "success": False,
            "exit_code": -1,
            "output": "\n".join(output_lines),
            "error": f"Timed out after {timeout}s",
            "project_dir": str(project_dir),
            "duration_seconds": timeout,
        }

    duration = int(asyncio.get_event_loop().time() - start_time)
    success = process.returncode == 0
    logger.info(f"Claude Code finished: exit={process.returncode}, {duration}s")

    return {
        "success": success,
        "exit_code": process.returncode,
        "output": "\n".join(output_lines),
        "project_dir": str(project_dir),
        "duration_seconds": duration,
    }
