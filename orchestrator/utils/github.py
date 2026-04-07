"""GitHub CLI (gh) wrapper utilities — all operations go through gh CLI, no token required."""

from pathlib import Path

from loguru import logger

from orchestrator.utils.windows import run_command


async def check_gh_auth() -> bool:
    """Check whether gh CLI is authenticated."""
    code, _, _ = await run_command(["gh", "auth", "status"])
    return code == 0


async def create_repo(
    project_dir: Path,
    project_name: str,
    description: str,
    username: str = "plasmacat420",
) -> str:
    """
    Create a public GitHub repo and push the local directory.
    Returns the repo URL.
    """
    code, stdout, stderr = await run_command(
        [
            "gh",
            "repo",
            "create",
            project_name,
            "--public",
            f"--description={description}",
            "--push",
            "--source=.",
        ],
        cwd=project_dir,
        timeout=120,
    )
    if code != 0:
        raise RuntimeError(f"gh repo create failed: {stderr}")

    repo_url = f"https://github.com/{username}/{project_name}"
    logger.info(f"Created GitHub repo: {repo_url}")
    return repo_url


async def set_topics(project_name: str, topics: list[str], username: str = "plasmacat420"):
    """Add topics to a GitHub repo via gh CLI."""
    for topic in topics:
        code, _, stderr = await run_command(
            ["gh", "repo", "edit", f"{username}/{project_name}", f"--add-topic={topic}"],
            timeout=30,
        )
        if code != 0:
            logger.warning(f"Failed to add topic '{topic}': {stderr}")


async def set_secrets(project_name: str, secrets: dict, username: str = "plasmacat420"):
    """Set repository secrets via gh CLI."""
    for key, value in secrets.items():
        if not value:
            logger.debug(f"Skipping empty secret: {key}")
            continue
        code, _, stderr = await run_command(
            [
                "gh",
                "secret",
                "set",
                key,
                "--body",
                value,
                "--repo",
                f"{username}/{project_name}",
            ],
            timeout=30,
        )
        if code != 0:
            logger.warning(f"Failed to set secret '{key}': {stderr}")
        else:
            logger.info(f"Set secret: {key}")


async def enable_pages(project_name: str, username: str = "plasmacat420", **_kwargs):
    """
    Enable GitHub Pages with GitHub Actions as the build source.
    Uses gh api — no personal access token required, gh CLI auth handles it.
    409 = already enabled (not an error).
    """
    # First try: GitHub Actions source (modern approach)
    code, stdout, stderr = await run_command(
        [
            "gh",
            "api",
            "--method", "POST",
            f"repos/{username}/{project_name}/pages",
            "-H", "Accept: application/vnd.github+json",
            "-f", "build_type=workflow",
        ],
        timeout=30,
    )

    if code == 0:
        logger.info(f"GitHub Pages enabled (Actions source) for {project_name}")
        return

    # 409 = Pages already enabled — not an error
    if "already enabled" in stderr.lower() or "422" in stderr or "409" in stderr:
        logger.info(f"GitHub Pages already enabled for {project_name}")
        return

    # Fallback: gh-pages branch source
    logger.warning(f"Actions source failed ({stderr[:100]}), trying gh-pages branch source...")
    code2, _, stderr2 = await run_command(
        [
            "gh",
            "api",
            "--method", "POST",
            f"repos/{username}/{project_name}/pages",
            "-H", "Accept: application/vnd.github+json",
            "-f", "source[branch]=gh-pages",
            "-f", "source[path]=/",
        ],
        timeout=30,
    )

    if code2 == 0 or "already" in stderr2.lower():
        logger.info(f"GitHub Pages enabled (gh-pages branch) for {project_name}")
    else:
        logger.warning(f"Pages enable warning: {stderr2[:150]} — continuing anyway")
