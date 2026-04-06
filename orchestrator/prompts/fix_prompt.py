"""GPT-4o prompt templates for auto-fixing validation errors."""


def build_fix_system_prompt() -> str:
    return """You are a senior DevOps and Python engineer fixing build/validation issues.
You will receive a list of failed checks and their error output.
Your job is to produce a clear, targeted fix prompt for Claude Code.

Rules:
- Only fix what is failing. Do not touch passing checks.
- Be specific: name the exact file and what needs to change.
- For pytest failures, include the full error traceback in context.
- For render.yaml issues, include the correct schema.
- For Docker issues, include the corrected Dockerfile snippet.
- Do not suggest architectural changes — fix the specific failures only.
"""


def build_fix_user_prompt(failures: list[dict]) -> str:
    lines = [
        "Generate a Claude Code prompt to fix the following validation failures.",
        "The prompt must be direct instructions — Claude Code will execute them in the project directory.",
        "",
        "FAILED CHECKS:",
    ]
    for f in failures:
        lines.append(f"\n[{f['check'].upper()}]")
        lines.append(f"Error: {f['error']}")
        if f.get("fixable"):
            lines.append("This is auto-fixable.")
        else:
            lines.append("This may require manual review.")

    lines.append("\nReturn only the Claude Code prompt text, no preamble.")
    return "\n".join(lines)
