"""LinkedIn post management endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from loguru import logger

from backend.config import settings
from backend.database import Database
from backend.models import ApprovePostResponse, LinkedInPostSummary, UpdatePostRequest

router = APIRouter(prefix="/api/linkedin", tags=["linkedin"])


def get_db() -> Database:
    from backend.main import db
    return db


@router.get("/posts", response_model=list[LinkedInPostSummary])
async def list_posts(db: Database = Depends(get_db)):
    """List all LinkedIn posts (pending + recent)."""
    posts = await db.list_linkedin_posts(limit=20)
    return [_post_to_schema(p) for p in posts]


@router.get("/posts/pending", response_model=list[LinkedInPostSummary])
async def list_pending_posts(db: Database = Depends(get_db)):
    """List posts awaiting approval."""
    posts = await db.list_pending_posts()
    return [_post_to_schema(p) for p in posts]


@router.get("/posts/{post_id}", response_model=LinkedInPostSummary)
async def get_post(post_id: str, db: Database = Depends(get_db)):
    """Get a single post by ID."""
    post = await db.get_linkedin_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return _post_to_schema(post)


@router.put("/posts/{post_id}", response_model=LinkedInPostSummary)
async def update_post(
    post_id: str,
    body: UpdatePostRequest,
    db: Database = Depends(get_db),
):
    """Edit post text or hashtags before approving."""
    post = await db.get_linkedin_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    updates: dict = {}
    if body.post_text is not None:
        updates["post_text"] = body.post_text
        # Rebuild full_text with existing hashtags
        hashtags = body.hashtags or post.get("hashtags", [])
        hashtag_str = " ".join(f"#{h.lstrip('#')}" for h in hashtags[:15])
        updates["full_text"] = f"{body.post_text}\n\n{hashtag_str}" if hashtag_str else body.post_text

    if body.hashtags is not None:
        import json
        updates["hashtags"] = json.dumps(body.hashtags)
        # Rebuild full_text with updated hashtags
        text = body.post_text or post.get("post_text", "")
        hashtag_str = " ".join(f"#{h.lstrip('#')}" for h in body.hashtags[:15])
        updates["full_text"] = f"{text}\n\n{hashtag_str}" if hashtag_str else text

    await db.update_linkedin_post(post_id, updates)
    updated = await db.get_linkedin_post(post_id)
    return _post_to_schema(updated)


@router.post("/posts/{post_id}/approve", response_model=ApprovePostResponse)
async def approve_post(post_id: str, db: Database = Depends(get_db)):
    """
    Approve a pending post — triggers actual LinkedIn posting.
    Returns success status and post URL if available.
    """
    post = await db.get_linkedin_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    if post.get("status") not in ("pending_approval", "failed"):
        raise HTTPException(
            status_code=400,
            detail=f"Post is in status '{post.get('status')}' — cannot approve",
        )

    # Mark as approved
    now = datetime.now(timezone.utc).isoformat()
    await db.update_linkedin_post(post_id, {"status": "approved", "approved_at": now})

    # Attempt to post
    credentials = {
        "email": settings.LINKEDIN_EMAIL,
        "password": settings.LINKEDIN_PASSWORD,
    }

    from orchestrator.stages.poster import publish_post

    result = await publish_post(post, credentials)

    if result["success"]:
        await db.update_linkedin_post(
            post_id,
            {
                "status": "posted",
                "posted_at": datetime.now(timezone.utc).isoformat(),
                "post_url": result.get("post_url", ""),
            },
        )
        logger.info(f"LinkedIn post {post_id} published via {result.get('method')}")
    else:
        await db.update_linkedin_post(post_id, {"status": "failed"})
        logger.error(f"LinkedIn post {post_id} failed: {result.get('error')}")

    return ApprovePostResponse(
        success=result["success"],
        method=result.get("method"),
        post_url=result.get("post_url"),
        error=result.get("error"),
    )


@router.post("/posts/{post_id}/discard")
async def discard_post(post_id: str, db: Database = Depends(get_db)):
    """Discard a pending post."""
    post = await db.get_linkedin_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    await db.update_linkedin_post(post_id, {"status": "discarded"})
    return {"success": True}


def _post_to_schema(post: dict) -> dict:
    return {
        "id": post["id"],
        "run_id": post.get("run_id", ""),
        "project_name": post.get("project_name", ""),
        "post_text": post.get("post_text", ""),
        "hashtags": post.get("hashtags", []),
        "screenshot_path": post.get("screenshot_path"),
        "status": post.get("status", "unknown"),
        "created_at": post.get("created_at"),
        "approved_at": post.get("approved_at"),
        "posted_at": post.get("posted_at"),
        "post_url": post.get("post_url"),
    }
