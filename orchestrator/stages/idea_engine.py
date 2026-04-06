"""Stage 1 — Idea Engine: picks the next best project to build."""

import json
import re

import httpx
from loguru import logger
from openai import AsyncOpenAI

from orchestrator.knowledge.portfolio import OWNER
from orchestrator.prompts.idea_prompt import build_idea_system_prompt, build_idea_user_prompt


async def fetch_github_repos(username: str, github_token: str | None = None) -> list[str]:
    """Fetch public repo names for a GitHub user."""
    headers = {"Accept": "application/vnd.github+json"}
    if github_token:
        headers["Authorization"] = f"token {github_token}"

    repos = []
    page = 1
    async with httpx.AsyncClient() as client:
        while True:
            resp = await client.get(
                f"https://api.github.com/users/{username}/repos",
                headers=headers,
                params={"per_page": 100, "page": page, "sort": "updated"},
                timeout=15,
            )
            if resp.status_code != 200:
                logger.warning(f"GitHub API returned {resp.status_code}")
                break
            data = resp.json()
            if not data:
                break
            repos.extend(r["name"] for r in data)
            if len(data) < 100:
                break
            page += 1

    logger.info(f"Fetched {len(repos)} repos for {username}")
    return repos


def _extract_json(text: str) -> dict:
    """Extract JSON from GPT response, handling markdown code fences."""
    # Strip markdown fences if present
    clean = re.sub(r"```(?:json)?\s*", "", text).strip().rstrip("```").strip()
    return json.loads(clean)


async def pick_next_project(
    client: AsyncOpenAI,
    github_token: str | None = None,
) -> dict:
    """
    1. Fetch actual repo list from GitHub
    2. Cross-reference with GAPS list
    3. Ask GPT-4o to pick the best next project
    4. Return full project spec including claude_code_prompt
    """
    username = OWNER["github_username"]
    github_repos = await fetch_github_repos(username, github_token)

    system_prompt = build_idea_system_prompt()
    user_prompt = build_idea_user_prompt(github_repos)

    logger.info("Asking GPT-4o to pick next project...")
    response = await client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.7,
        max_tokens=4096,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content or "{}"
    spec = _extract_json(raw)

    # Validate required fields
    required = ["name", "title", "description", "why", "stack", "category", "claude_code_prompt"]
    missing = [f for f in required if f not in spec]
    if missing:
        raise ValueError(f"Idea engine response missing fields: {missing}")

    spec.setdefault("estimated_hours", 2.0)
    logger.info(f"Selected project: {spec['title']} ({spec['name']})")
    return spec


async def generate_claude_code_prompt(spec: dict, client: AsyncOpenAI) -> str:
    """
    Refine and expand the claude_code_prompt from the spec.
    If the prompt is already detailed (>1000 chars), return as-is.
    Otherwise, ask GPT-4o to expand it.
    """
    existing_prompt = spec.get("claude_code_prompt", "")
    if len(existing_prompt) > 1000:
        return existing_prompt

    # Prompt is too thin — ask GPT-4o to expand it
    response = await client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are writing a detailed Claude Code prompt to build a complete project. "
                    "The prompt must be self-contained — Claude Code should build the entire project "
                    "with no clarification needed. Include full file structure, implementation, "
                    "render.yaml, GitHub Actions (ci.yml, docker-publish.yml, pages.yml), "
                    "Dockerfile, README with badges, .env.example, and pytest tests."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Expand this into a complete Claude Code prompt for project '{spec['name']}':\n\n"
                    f"Description: {spec.get('description', '')}\n"
                    f"Stack: {', '.join(spec.get('stack', []))}\n"
                    f"Category: {spec.get('category', '')}\n\n"
                    f"Existing prompt (expand this):\n{existing_prompt}"
                ),
            },
        ],
        temperature=0.4,
        max_tokens=8192,
    )

    expanded = response.choices[0].message.content or existing_prompt
    logger.info(f"Claude Code prompt: {len(expanded)} chars")
    return expanded
