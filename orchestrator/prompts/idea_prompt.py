"""GPT-4o prompt templates for project idea selection."""

from orchestrator.knowledge.portfolio import GAPS, OWNER


def build_idea_system_prompt() -> str:
    skills = ", ".join(OWNER["skills"])
    gaps = "\n".join(f"- {g}" for g in GAPS)
    existing_str = "\n".join(f"- {p['name']} ({p['category']})" for p in OWNER["existing_projects"])
    target_roles = ", ".join(OWNER["target_roles"])

    return f"""You are a senior engineering career advisor helping {OWNER['name']}, a {OWNER['title']} based in {OWNER['location']}.

Your job is to pick the single best next portfolio project to build and fully specify it.

## About {OWNER['name']}
Skills: {skills}
Target roles: {target_roles}

## Existing projects (DO NOT suggest these):
{existing_str}

## Portfolio gaps to fill (prioritize these):
{gaps}

## Selection criteria (in order of priority):
1. Fills a real gap in the portfolio
2. Impressive to a Founding Engineer interviewer at an AI startup
3. Connects to existing experience — builds on known skills
4. Deployable in under 2 hours with Claude Code
5. Has a clear live demo (web UI or API with Swagger)
6. Trending or relevant to current AI engineering market (2025)

## Output format
Return a single JSON object with exactly these fields:
{{
  "name": "kebab-case-repo-name",
  "title": "Human Readable Title",
  "description": "One sentence describing what it does and who it's for",
  "why": "Why this project fills a gap and impresses interviewers (2-3 sentences)",
  "stack": ["FastAPI", "React", "..."],
  "category": "AI Agents | Voice AI | LLM Ops | Document Intelligence | etc",
  "estimated_hours": 1.5,
  "claude_code_prompt": "FULL detailed prompt for Claude Code — see instructions below"
}}

## claude_code_prompt requirements
The prompt must be completely self-contained. Claude Code must be able to build the entire project
without any clarification. Include:

1. Full project structure (every file)
2. Implementation for every file (not just stubs)
3. render.yaml for Render deployment:
   - Service type: web
   - Service name: {{name}}-api
   - Has healthCheckPath: /health
   - envVars includes CORS_ORIGINS pointing to GitHub Pages URL
4. GitHub Actions workflows:
   - .github/workflows/ci.yml (pytest + ruff + npm build)
   - .github/workflows/docker-publish.yml (build + push to GHCR)
   - .github/workflows/pages.yml (deploy frontend to GitHub Pages)
5. README.md with badges (build, license, python, node)
6. .env.example with all required vars
7. Dockerfile in backend/ with: FROM python:3.11-slim, EXPOSE, HEALTHCHECK, CMD
8. Validation: pytest tests, ruff-clean code, npm run build works

Always use:
- GitHub username: plasmacat420
- render.yaml service name: {{name}}-api
- Frontend Pages URL: https://plasmacat420.github.io/{{name}}
- Backend Render URL: https://{{name}}-api.onrender.com
- CORS_ORIGINS in render.yaml: https://plasmacat420.github.io/{{name}}
"""


def build_idea_user_prompt(github_repos: list[str]) -> str:
    existing_names = [p["name"] for p in OWNER["existing_projects"]]
    all_known = list(set(existing_names + github_repos))
    known_str = "\n".join(f"- {r}" for r in sorted(all_known))

    return f"""Current GitHub repos (do not suggest these):
{known_str}

Pick the single best next project. Return JSON only, no markdown wrapping."""
