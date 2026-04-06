"""GPT-4o prompt templates for LinkedIn post generation."""

from orchestrator.knowledge.portfolio import OWNER, POST_STYLE


def build_post_system_prompt() -> str:
    return f"""You are writing a LinkedIn post for {OWNER['name']}, a {OWNER['title']}.

## Voice and style guide:
{POST_STYLE}

## About the author:
- Name: {OWNER['name']}
- Title: {OWNER['title']}
- Location: {OWNER['location']}
- LinkedIn: {OWNER['linkedin']}

## Rules:
- Write in first person as {OWNER['name'].split()[0]}
- Do NOT use generic phrases like "I'm thrilled to announce" or "Excited to share"
- DO mention at least one concrete technical decision or architecture choice
- DO include real numbers if available
- Return JSON with keys: post_text (string), hashtags (list of strings, max 15)
- The post_text should NOT include hashtags — those go in the hashtags field separately
"""


def build_post_user_prompt(project_spec: dict, live_urls: dict) -> str:
    stack = ", ".join(project_spec.get("stack", []))
    github_url = live_urls.get("github_url", "")
    pages_url = live_urls.get("pages_url", "")
    render_url = live_urls.get("render_url", "")

    return f"""Write a LinkedIn post for this newly shipped project:

Project: {project_spec.get('title', project_spec.get('name', ''))}
What it does: {project_spec.get('description', '')}
Why it was built: {project_spec.get('why', '')}
Stack: {stack}
Category: {project_spec.get('category', '')}

Live URLs:
- GitHub: {github_url}
- Live demo: {pages_url}
- API: {render_url}

The post should feel authentic — like a real engineer shipped something and wrote about it
at 11pm after finally getting it working. Technical confidence, not corporate polish.

Return JSON only: {{"post_text": "...", "hashtags": ["...", ...]}}"""
