"""Stage 7 — Poster: generates LinkedIn post copy and saves for approval."""

import json
import re
import uuid
from datetime import datetime, timezone

from loguru import logger
from openai import AsyncOpenAI

from orchestrator.prompts.post_prompt import build_post_system_prompt, build_post_user_prompt
from orchestrator.utils.linkedin import post_to_linkedin


def _extract_json(text: str) -> dict:
    """Strip markdown fences and parse JSON."""
    clean = re.sub(r"```(?:json)?\s*", "", text).strip().rstrip("```").strip()
    return json.loads(clean)


async def generate_post(
    project_spec: dict,
    live_urls: dict,
    screenshot_path: str | None,
    client: AsyncOpenAI,
    model: str = "llama-3.3-70b-versatile",
) -> dict:
    """
    Generate LinkedIn post copy using GPT-4o.
    Returns post dict ready for DB storage.
    """
    system_prompt = build_post_system_prompt()
    user_prompt = build_post_user_prompt(project_spec, live_urls)

    logger.info(f"Generating LinkedIn post for {project_spec.get('name', 'unknown')}")

    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.8,
        max_tokens=1024,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content or "{}"
    data = _extract_json(raw)

    post_text = data.get("post_text", "")
    hashtags = data.get("hashtags", [])

    # Append hashtags to post_text for final output
    if hashtags:
        hashtag_str = " ".join(f"#{h.lstrip('#')}" for h in hashtags[:15])
        full_text = f"{post_text}\n\n{hashtag_str}"
    else:
        full_text = post_text

    post_id = str(uuid.uuid4())
    post = {
        "id": post_id,
        "post_text": post_text,
        "full_text": full_text,
        "hashtags": hashtags,
        "suggested_image": screenshot_path,
        "status": "pending_approval",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "project_name": project_spec.get("name", ""),
        "live_urls": live_urls,
    }

    logger.info(f"Post generated: {len(post_text)} chars, {len(hashtags)} hashtags")
    return post


async def save_post_draft(post: dict, db) -> str:
    """Persist post to DB with status=pending_approval. Returns post_id."""
    await db.save_linkedin_post(post)
    logger.info(f"Post saved as pending_approval: {post['id']}")
    return post["id"]


async def publish_post(post: dict, credentials: dict) -> dict:
    """Actually post to LinkedIn. Called after user approval."""
    result = await post_to_linkedin(
        post_text=post.get("full_text", post.get("post_text", "")),
        image_path=post.get("suggested_image"),
        credentials=credentials,
    )
    return result
