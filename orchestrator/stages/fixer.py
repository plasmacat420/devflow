"""Stage 4 — Auto-Fixer: sends errors back to Claude Code and retries."""

from pathlib import Path

from loguru import logger
from openai import AsyncOpenAI

from orchestrator.prompts.fix_prompt import build_fix_system_prompt, build_fix_user_prompt
from orchestrator.stages.builder import run_claude_code
from orchestrator.stages.validator import ValidationResult


def build_fix_prompt(validation_result: ValidationResult) -> str:
    """Build a targeted fix prompt from failed validation checks."""
    lines = [
        "Fix the following issues in this project.",
        "Do not change anything that is already passing.\n",
    ]
    for failure in validation_result.failed:
        lines.append(f"FAILED CHECK: {failure['check']}")
        lines.append(f"ERROR: {failure['error']}")
        lines.append(f"FIXABLE: {failure['fixable']}\n")
    return "\n".join(lines)


async def generate_ai_fix_prompt(
    validation_result: ValidationResult,
    client: AsyncOpenAI,
) -> str:
    """Use GPT-4o to generate a smarter, more targeted fix prompt."""
    system = build_fix_system_prompt()
    user = build_fix_user_prompt(validation_result.failed)

    response = await client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.2,
        max_tokens=2048,
    )
    return response.choices[0].message.content or build_fix_prompt(validation_result)


async def attempt_fix(
    project_dir: Path,
    validation_result: ValidationResult,
    attempt: int,
    client: AsyncOpenAI,
    log_callback,
    base_dir: Path | None = None,
    timeout_seconds: int = 900,
) -> bool:
    """
    Generate a fix prompt and run Claude Code to apply fixes.
    Returns True if Claude Code exits with code 0.
    Max 3 attempts tracked by pipeline.py.
    """
    logger.info(f"Auto-fix attempt {attempt} — {len(validation_result.failed)} failures")

    # Use AI-generated fix prompt for smarter fixes
    try:
        fix_prompt = await generate_ai_fix_prompt(validation_result, client)
    except Exception as e:
        logger.warning(f"GPT-4o fix prompt failed ({e}), using template")
        fix_prompt = build_fix_prompt(validation_result)

    logger.debug(f"Fix prompt ({len(fix_prompt)} chars):\n{fix_prompt[:500]}")

    # Use project_dir.parent as base_dir if not provided
    effective_base = base_dir or project_dir.parent
    project_name = project_dir.name

    result = await run_claude_code(
        project_name=project_name,
        prompt=fix_prompt,
        base_dir=effective_base,
        log_callback=log_callback,
        timeout_seconds=timeout_seconds,
    )

    if result["success"]:
        logger.info(f"Fix attempt {attempt} completed successfully")
    else:
        logger.warning(f"Fix attempt {attempt} failed (exit {result['exit_code']})")

    return result["success"]
