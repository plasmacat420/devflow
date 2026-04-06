"""Tests for the idea engine stage."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from orchestrator.knowledge.portfolio import OWNER
from orchestrator.stages.idea_engine import (
    fetch_github_repos,
    pick_next_project,
)


def _make_openai_response(content: dict) -> MagicMock:
    """Build a mock OpenAI ChatCompletion response."""
    choice = MagicMock()
    choice.message.content = json.dumps(content)
    response = MagicMock()
    response.choices = [choice]
    return response


@pytest.fixture
def valid_spec():
    return {
        "name": "whatsapp-ai-agent",
        "title": "WhatsApp AI Agent",
        "description": "AI-powered WhatsApp bot using FastAPI and LangChain for conversational AI",
        "why": "Fills the messaging integration gap. Interviewers love seeing multi-channel AI.",
        "stack": ["FastAPI", "LangChain", "Twilio", "Redis"],
        "category": "AI Agents",
        "estimated_hours": 2.0,
        "claude_code_prompt": "Build a complete WhatsApp AI Agent. " + "Full spec: " + "x" * 1100,
    }


@pytest.mark.asyncio
async def test_picks_project_not_in_existing(mock_openai_client, valid_spec):
    """Idea engine must not suggest a project already in OWNER.existing_projects."""
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=_make_openai_response(valid_spec)
    )

    existing_names = [p["name"] for p in OWNER["existing_projects"]]

    with patch(
        "orchestrator.stages.idea_engine.fetch_github_repos",
        return_value=existing_names,
    ):
        spec = await pick_next_project(mock_openai_client)

    assert spec["name"] not in existing_names, (
        f"Idea engine returned existing project: {spec['name']}"
    )


@pytest.mark.asyncio
async def test_returns_claude_code_prompt(mock_openai_client, valid_spec):
    """Spec must include a non-trivial claude_code_prompt."""
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=_make_openai_response(valid_spec)
    )

    with patch(
        "orchestrator.stages.idea_engine.fetch_github_repos",
        return_value=[],
    ):
        spec = await pick_next_project(mock_openai_client)

    assert "claude_code_prompt" in spec
    assert len(spec["claude_code_prompt"]) > 1000, (
        f"claude_code_prompt too short: {len(spec['claude_code_prompt'])} chars"
    )


@pytest.mark.asyncio
async def test_spec_has_required_fields(mock_openai_client, valid_spec):
    """All required spec fields must be present."""
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=_make_openai_response(valid_spec)
    )

    with patch(
        "orchestrator.stages.idea_engine.fetch_github_repos",
        return_value=[],
    ):
        spec = await pick_next_project(mock_openai_client)

    required = ["name", "title", "description", "stack", "category", "claude_code_prompt"]
    for field in required:
        assert field in spec, f"Missing required field: {field}"
        assert spec[field], f"Field is empty: {field}"


@pytest.mark.asyncio
async def test_fetch_github_repos_returns_list():
    """fetch_github_repos should return a list (may be empty on network failure)."""
    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = [{"name": "test-repo"}, {"name": "another-repo"}]
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None
        mock_client.get = AsyncMock(return_value=mock_resp)
        mock_client_cls.return_value = mock_client

        repos = await fetch_github_repos("plasmacat420")

    assert isinstance(repos, list)
