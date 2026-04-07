"""
DevFlow Idea Engine — picks the next project using real market signals.
Scans GitHub trending, HN Show HN posts, and your existing portfolio.
"""

import json
from datetime import datetime, timezone

import httpx
from loguru import logger
from openai import AsyncOpenAI

from orchestrator.knowledge.portfolio import OWNER


async def pick_next_project(
    client: AsyncOpenAI,
    log_callback=None,
    github_token: str | None = None,
    model: str = "llama-3.3-70b-versatile",
) -> dict:
    """
    1. Scan market signals
    2. Analyse portfolio gaps
    3. Ask GPT-4o to pick the best next project
    4. Generate full project spec + Claude Code prompt
    """
    if log_callback:
        await log_callback("Scanning market signals...")

    signals = await _gather_market_signals(github_token=github_token)

    if log_callback:
        await log_callback(
            f"Gathered {len(signals['github_trending'])} GitHub trends, "
            f"{len(signals['hn_posts'])} HN posts"
        )

    spec = await _generate_project_spec(client, signals, model=model)

    if log_callback:
        await log_callback(f"Selected project: {spec.get('title', spec.get('name', '?'))}")

    prompt = await _generate_claude_code_prompt(client, spec, model=model)
    spec["claude_code_prompt"] = prompt

    return spec


async def _gather_market_signals(github_token: str | None = None) -> dict:
    """Gather real market signals from public APIs."""
    signals: dict = {
        "github_trending": [],
        "hn_posts": [],
        "date": datetime.now(timezone.utc).isoformat(),
    }

    headers: dict = {"Accept": "application/vnd.github.v3+json"}
    if github_token:
        headers["Authorization"] = f"token {github_token}"

    async with httpx.AsyncClient(timeout=15.0) as client:
        # GitHub trending AI repos
        try:
            resp = await client.get(
                "https://api.github.com/search/repositories",
                params={
                    "q": "topic:ai topic:llm created:>2025-01-01",
                    "sort": "stars",
                    "order": "desc",
                    "per_page": 10,
                },
                headers=headers,
            )
            if resp.status_code == 200:
                data = resp.json()
                signals["github_trending"] = [
                    {
                        "name": r["name"],
                        "description": r.get("description", ""),
                        "stars": r["stargazers_count"],
                        "topics": r.get("topics", []),
                    }
                    for r in data.get("items", [])
                ]
        except Exception as e:
            logger.debug(f"GitHub signals failed: {e}")

        # Hacker News Show HN posts
        try:
            resp = await client.get(
                "https://hacker-news.firebaseio.com/v0/showstories.json"
            )
            if resp.status_code == 200:
                story_ids = resp.json()[:20]
                for sid in story_ids[:5]:
                    try:
                        story = await client.get(
                            f"https://hacker-news.firebaseio.com/v0/item/{sid}.json"
                        )
                        if story.status_code == 200:
                            s = story.json()
                            if s and s.get("title"):
                                signals["hn_posts"].append(
                                    {
                                        "title": s.get("title", ""),
                                        "score": s.get("score", 0),
                                        "url": s.get("url", ""),
                                    }
                                )
                    except Exception:
                        pass
        except Exception as e:
            logger.debug(f"HN signals failed: {e}")

    logger.info(
        f"Market signals: {len(signals['github_trending'])} GitHub repos, "
        f"{len(signals['hn_posts'])} HN posts"
    )
    return signals


async def _generate_project_spec(client: AsyncOpenAI, signals: dict, model: str = "llama-3.3-70b-versatile") -> dict:
    """Use GPT-4o to pick the best next project."""
    existing_names = [p["name"] for p in OWNER["existing_projects"]]

    prompt = f"""You are a senior engineering advisor helping {OWNER['name']} choose their next open-source project.

## Their existing projects (DO NOT suggest these):
{json.dumps(existing_names, indent=2)}

## Their skills:
{json.dumps(OWNER['skills'], indent=2)}

## Market signals (what's trending right now):

GitHub trending AI repos:
{json.dumps(signals['github_trending'][:5], indent=2)}

Hacker News Show HN (what builders are shipping):
{json.dumps(signals['hn_posts'][:5], indent=2)}

## Your task:
Pick ONE project to build next. It must be:
1. A real gap in the market — something people actually need, not a toy demo
2. Production-grade — complex engineering, deep architecture, real use cases
3. Buildable in 1-2 days with Claude Code — scoped appropriately
4. Different from existing projects — no overlap in core functionality
5. Impressive to a founding engineer hiring manager at an AI startup
6. Has a clear live demo that works without API keys (or with free tier keys)

Return ONLY a JSON object:
{{
  "name": "kebab-case-repo-name",
  "title": "Human Readable Title",
  "description": "One sentence description",
  "why_now": "Why this gap exists and why now is the right time",
  "core_features": ["feature 1", "feature 2", "feature 3"],
  "stack": ["Python", "FastAPI", "React"],
  "category": "AI Agents|Infrastructure|Full-Stack|DevTools|Data|Voice|Security",
  "demo_hook": "What a visitor can do in the live demo in 30 seconds",
  "estimated_hours": 16,
  "linkedin_angle": "The one-line hook for the LinkedIn post"
}}"""

    response = await client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.7,
    )

    spec = json.loads(response.choices[0].message.content)
    logger.info(f"Idea engine picked: {spec.get('title', spec.get('name', '?'))}")
    return spec


async def _generate_claude_code_prompt(client: AsyncOpenAI, spec: dict, model: str = "llama-3.3-70b-versatile") -> str:
    """Generate a complete, self-contained Claude Code prompt."""
    project_name = spec["name"]

    system = """You generate complete, self-contained Claude Code prompts for building production-grade software.
The prompt must be detailed enough that Claude Code can build the entire project without any clarification.
The project must pass all these checks when complete:
- pytest passes with >70% coverage
- ruff check passes
- render.yaml exists at root with healthCheckPath: /health and service name ending in -api
- .github/workflows/ has ci.yml, docker-publish.yml, pages.yml
- pages.yml sets VITE_API_URL=https://{project-name}-api.onrender.com
- Dockerfile in backend/ (or root if flat structure)
- /health endpoint returns 200
- README.md > 500 chars with badges
- .env.example exists
- .gitignore covers .env, __pycache__, node_modules
- npm run build succeeds if frontend exists"""

    user = f"""Generate a complete Claude Code prompt for this project:

Name: {project_name}
Title: {spec.get('title', project_name)}
Description: {spec.get('description', '')}
Stack: {spec.get('stack', [])}
Core features: {spec.get('core_features', [])}
Demo hook: {spec.get('demo_hook', '')}

GitHub username: plasmacat420
Frontend URL: https://plasmacat420.github.io/{project_name}
Backend URL: https://{project_name}-api.onrender.com

The prompt must include:
1. Complete file structure with every file listed
2. Implementation details for every component
3. Sample/seed data so the demo works immediately
4. render.yaml (correct format — rootDir: backend, healthCheckPath: /health, name: {project_name}-api)
5. All 3 GitHub Actions workflows (ci.yml, docker-publish.yml, pages.yml with VITE_API_URL set)
6. Full README.md specification with badges
7. Test specifications
8. Post-build validation commands

Make the prompt comprehensive. This will be executed autonomously by Claude Code."""

    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        max_tokens=4000,
        temperature=0.3,
    )

    prompt = response.choices[0].message.content or ""
    logger.info(f"Claude Code prompt generated: {len(prompt)} chars")
    return prompt
