"""Tests for the LinkedIn poster stage."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from orchestrator.stages.poster import generate_post, save_post_draft


def _mock_gpt_response(content: dict) -> MagicMock:
    choice = MagicMock()
    choice.message.content = json.dumps(content)
    resp = MagicMock()
    resp.choices = [choice]
    return resp


@pytest.mark.asyncio
async def test_post_generation(mock_openai_client, sample_project_spec, sample_live_urls):
    """Generated post must be non-empty and include the project name."""
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=_mock_gpt_response(
            {
                "post_text": "Just shipped WhatsApp AI Agent — a real-time AI chatbot for WhatsApp. "
                             "Built with FastAPI, LangChain and Twilio. Here's what it does...",
                "hashtags": ["AI", "Python", "FastAPI", "LangChain", "WhatsApp"],
            }
        )
    )

    post = await generate_post(
        project_spec=sample_project_spec,
        live_urls=sample_live_urls,
        screenshot_path=None,
        client=mock_openai_client,
    )

    assert post["post_text"], "post_text must not be empty"
    assert len(post["post_text"]) > 50, "post_text too short"
    assert isinstance(post["hashtags"], list)
    assert post["status"] == "pending_approval"
    assert "id" in post


@pytest.mark.asyncio
async def test_post_saved_as_pending(mock_openai_client, sample_project_spec, sample_live_urls):
    """Post must be saved to DB with status=pending_approval."""
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=_mock_gpt_response(
            {
                "post_text": "Built something cool today.",
                "hashtags": ["AI", "Python"],
            }
        )
    )

    post = await generate_post(
        project_spec=sample_project_spec,
        live_urls=sample_live_urls,
        screenshot_path=None,
        client=mock_openai_client,
    )

    mock_db = MagicMock()
    mock_db.save_linkedin_post = AsyncMock()

    post_id = await save_post_draft(post, mock_db)

    mock_db.save_linkedin_post.assert_called_once()
    saved = mock_db.save_linkedin_post.call_args[0][0]
    assert saved["status"] == "pending_approval"
    assert post_id == post["id"]


@pytest.mark.asyncio
async def test_approve_triggers_posting(mock_openai_client, sample_project_spec, sample_live_urls):
    """Approving a post via API should call the LinkedIn poster."""
    from orchestrator.stages.poster import publish_post

    post = {
        "id": "test-post-id",
        "post_text": "Shipped something awesome.",
        "full_text": "Shipped something awesome.\n\n#AI #Python",
        "hashtags": ["AI", "Python"],
        "suggested_image": None,
        "status": "pending_approval",
    }

    mock_result = {"success": True, "method": "api", "post_url": None, "error": None}

    with patch("orchestrator.stages.poster.post_to_linkedin", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_result

        credentials = {"email": "test@test.com", "password": "secret"}
        result = await publish_post(post, credentials)

    mock_post.assert_called_once()
    assert result["success"] is True
    assert result["method"] == "api"
