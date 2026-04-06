"""GitHub CLI (gh) wrapper utilities."""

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
    """Add topics to a GitHub repo."""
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


async def enable_pages(project_name: str, github_token: str, username: str = "plasmacat420"):
    """Enable GitHub Pages with GitHub Actions source via the API."""
    import httpx

    url = f"https://api.github.com/repos/{username}/{project_name}/pages"
    headers = {
        "Authorization": f"token {github_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    payload = {"source": {"branch": "gh-pages", "path": "/"}}

    async with httpx.AsyncClient() as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code not in (201, 409):
            # 409 = already enabled
            logger.warning(f"Pages enable returned {resp.status_code}: {resp.text}")
        else:
            logger.info(f"GitHub Pages enabled for {project_name}")
