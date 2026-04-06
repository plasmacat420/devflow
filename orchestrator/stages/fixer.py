"""
DevFlow Surgical Fixer — sends targeted, specific fix prompts to Claude Code.
Never sends vague "fix it" instructions. Every fix is surgical.
"""

from pathlib import Path

from loguru import logger

from orchestrator.stages.validator import ValidationResult, validate_project

MAX_FIX_ATTEMPTS = 3


async def attempt_fix(
    project_dir: Path,
    validation_result: ValidationResult,
    attempt: int,
    claude_runner,
    log_callback,
) -> ValidationResult:
    """
    Build a surgical fix prompt from specific failures.
    Run Claude Code with that prompt.
    Re-validate and return new result.
    """
    if attempt >= MAX_FIX_ATTEMPTS:
        await log_callback(f"Max fix attempts ({MAX_FIX_ATTEMPTS}) reached. Manual review needed.")
        return validation_result

    failed_checks = validation_result.failed
    if not failed_checks:
        return validation_result

    await log_callback(
        f"Fix attempt {attempt + 1}/{MAX_FIX_ATTEMPTS} — fixing {len(failed_checks)} issues"
    )

    fix_prompt = _build_surgical_fix_prompt(failed_checks, project_dir)

    result = await claude_runner(
        project_dir=project_dir,
        prompt=fix_prompt,
        log_callback=log_callback,
        timeout=600,  # 10 min for fixes — shorter than full build
    )

    if not result["success"]:
        logger.warning(f"Claude Code fix exited with error: {result.get('exit_code')}")
        await log_callback(f"Claude Code fix exited with error: {result.get('exit_code')}")

    # Re-validate after fix
    new_result = await validate_project(project_dir)

    fixed_count = len(failed_checks) - len(new_result.failed)
    await log_callback(f"Fixed {fixed_count}/{len(failed_checks)} issues")

    return new_result


def _build_surgical_fix_prompt(failed_checks: list, project_dir: Path) -> str:
    """
    Build a targeted fix prompt. Each check has a specific fix_hint.
    Group fixes by file to minimise Claude Code operations.
    """
    project_name = project_dir.name

    lines = [
        f"You are fixing specific issues in an existing project: {project_name}",
        "Fix ONLY the issues listed below. Do not change anything that is already working.",
        "Make the minimum change necessary to fix each issue.",
        "",
        "ISSUES TO FIX:",
        "",
    ]

    for i, check in enumerate(failed_checks, 1):
        lines.append(f"Issue {i}: [{check.name}]")
        lines.append(f"Problem: {check.error}")
        lines.append(f"Fix: {check.fix_hint}")
        lines.append("")

    lines.extend(
        [
            "After fixing all issues:",
            "1. Run: python -m pytest --tb=short -q (backend/ or root)",
            "2. Run: python -m ruff check . (backend/ or root)",
            "3. If frontend/ exists: cd frontend && npm run build",
            "4. Report what you fixed and confirm all checks now pass.",
            "",
            "IMPORTANT: Do not refactor, rename, or reorganize anything not related to these fixes.",
        ]
    )

    return "\n".join(lines)
