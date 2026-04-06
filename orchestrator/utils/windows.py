"""Windows-specific helpers for subprocess, paths, and CLI detection."""

import asyncio
import os
import shutil
import subprocess
import sys
from pathlib import Path


def is_windows() -> bool:
    return sys.platform == "win32"


def find_claude_cli() -> str:
    """Find Claude CLI executable on Windows — checks PATH, npm global, and common install locations."""
    candidates = ["claude", "claude.cmd", "claude.exe"]
    for cmd in candidates:
        if shutil.which(cmd):
            return cmd

    # Check npm global directory explicitly
    npm_global = Path.home() / "AppData" / "Roaming" / "npm" / "claude.cmd"
    if npm_global.exists():
        return str(npm_global)

    # Check nvm-managed npm global
    nvm_dir = Path.home() / "AppData" / "Roaming" / "nvm"
    if nvm_dir.exists():
        for version_dir in sorted(nvm_dir.iterdir(), reverse=True):
            candidate = version_dir / "claude.cmd"
            if candidate.exists():
                return str(candidate)

    raise FileNotFoundError(
        "Claude CLI not found. Install with: npm install -g @anthropic-ai/claude-code"
    )


def find_executable(name: str) -> str | None:
    """Find any executable, checking Windows-specific locations."""
    found = shutil.which(name)
    if found:
        return found
    if is_windows():
        for ext in [".cmd", ".exe", ".bat"]:
            found = shutil.which(name + ext)
            if found:
                return found
    return None


def make_subprocess_kwargs(cwd: Path | None = None) -> dict:
    """
    Build subprocess kwargs appropriate for Windows.
    Suppresses console window popups on Windows.
    """
    kwargs: dict = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if cwd is not None:
        kwargs["cwd"] = str(cwd)
    if is_windows():
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        kwargs["shell"] = True
    return kwargs


async def run_command(
    cmd: list[str] | str,
    cwd: Path | None = None,
    timeout: int = 300,
    env: dict | None = None,
) -> tuple[int, str, str]:
    """
    Run a command asynchronously, returning (exit_code, stdout, stderr).
    Handles Windows shell quoting and encoding automatically.
    """
    if is_windows():
        # On Windows, join to a shell command string for proper handling
        if isinstance(cmd, list):
            cmd_str = subprocess.list2cmdline(cmd)
        else:
            cmd_str = cmd
        proc = await asyncio.create_subprocess_shell(
            cmd_str,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(cwd) if cwd else None,
            env={**os.environ, **(env or {})},
        )
    else:
        if isinstance(cmd, str):
            cmd = cmd.split()
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(cwd) if cwd else None,
            env={**os.environ, **(env or {})},
        )

    try:
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(), timeout=timeout
        )
    except asyncio.TimeoutError:
        proc.kill()
        await proc.communicate()
        return -1, "", f"Command timed out after {timeout}s"

    stdout = stdout_bytes.decode("utf-8", errors="replace") if stdout_bytes else ""
    stderr = stderr_bytes.decode("utf-8", errors="replace") if stderr_bytes else ""
    return proc.returncode or 0, stdout, stderr


async def stream_command(
    cmd: list[str] | str,
    cwd: Path | None = None,
    timeout: int = 1800,
    log_callback=None,
    env: dict | None = None,
) -> tuple[int, str]:
    """
    Run a command and stream stdout line by line via log_callback.
    Returns (exit_code, full_output).
    """
    if is_windows():
        if isinstance(cmd, list):
            cmd_str = subprocess.list2cmdline(cmd)
        else:
            cmd_str = cmd
        proc = await asyncio.create_subprocess_shell(
            cmd_str,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=str(cwd) if cwd else None,
            env={**os.environ, **(env or {})},
        )
    else:
        if isinstance(cmd, str):
            cmd = cmd.split()
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=str(cwd) if cwd else None,
            env={**os.environ, **(env or {})},
        )

    output_lines = []
    deadline = asyncio.get_event_loop().time() + timeout

    try:
        while True:
            remaining = deadline - asyncio.get_event_loop().time()
            if remaining <= 0:
                proc.kill()
                return -1, "\n".join(output_lines) + "\n[TIMEOUT]"

            try:
                line_bytes = await asyncio.wait_for(
                    proc.stdout.readline(), timeout=min(remaining, 30)
                )
            except asyncio.TimeoutError:
                continue

            if not line_bytes:
                break

            line = line_bytes.decode("utf-8", errors="replace").rstrip()
            output_lines.append(line)
            if log_callback:
                await log_callback(line)
    finally:
        await proc.wait()

    return proc.returncode or 0, "\n".join(output_lines)
