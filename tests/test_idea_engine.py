"""Tests for the idea engine stage."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from orchestrator.knowledge.portfolio import OWNER
from orchestrator.stages.idea_engine import pick_next_project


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
        "why_now": "Fills the messaging integration gap. Interviewers love seeing multi-channel AI.",
        "core_features": ["Conversational AI", "WhatsApp integration", "Memory"],
        "stack": ["FastAPI", "LangChain", "Twilio", "Redis"],
        "category": "AI Agents",
        "demo_hook": "Send a WhatsApp message and get an AI reply in <2s",
        "estimated_hours": 16,
        "linkedin_angle": "Built a WhatsApp AI agent that handles context across sessions",
    }


@pytest.mark.asyncio
async def test_picks_project_not_in_existing(mock_openai_client, valid_spec):
    """Idea engine must not suggest a project already in OWNER.existing_projects."""
    mock_openai_client.chat.completions.create = AsyncMock(
        return_value=_make_openai_response(valid_spec)
    )

    existing_names = [p["name"] for p in OWNER["existing_projects"]]

    with patch("orchestrator.stages.idea_engine._gather_market_signals", new_callable=AsyncMock) as mock_signals:
        mock_signals.return_value = {"github_trending": [], "hn_posts": [], "date": "2026-01-01"}
        # generate_claude_code_prompt is now called inside pick_next_project
        mock_openai_client.chat.completions.create = AsyncMock(
            side_effect=[
                _make_openai_response(valid_spec),  # spec selection
                MagicMock(choices=[MagicMock(message=MagicMock(content="Full Claude Code prompt " + "x" * 500))]),  # prompt generation
            ]
        )
        spec = await pick_next_project(mock_openai_client)

    assert spec["name"] not in existing_names, (
        f"Idea engine returned existing project: {spec['name']}"
    )


@pytest.mark.asyncio
async def test_returns_claude_code_prompt(mock_openai_client, valid_spec):
    """Spec must include a non-trivial claude_code_prompt."""
    long_prompt = "Build a complete WhatsApp AI Agent. " + "Full implementation: " + "x" * 1100

    with patch("orchestrator.stages.idea_engine._gather_market_signals", new_callable=AsyncMock) as mock_signals:
        mock_signals.return_value = {"github_trending": [], "hn_posts": [], "date": "2026-01-01"}
        mock_openai_client.chat.completions.create = AsyncMock(
            side_effect=[
                _make_openai_response(valid_spec),
                MagicMock(choices=[MagicMock(message=MagicMock(content=long_prompt))]),
            ]
        )
        spec = await pick_next_project(mock_openai_client)

    assert "claude_code_prompt" in spec
    assert len(spec["claude_code_prompt"]) > 500, (
        f"claude_code_prompt too short: {len(spec['claude_code_prompt'])} chars"
    )


@pytest.mark.asyncio
async def test_spec_has_required_fields(mock_openai_client, valid_spec):
    """All required spec fields must be present."""
    with patch("orchestrator.stages.idea_engine._gather_market_signals", new_callable=AsyncMock) as mock_signals:
        mock_signals.return_value = {"github_trending": [], "hn_posts": [], "date": "2026-01-01"}
        mock_openai_client.chat.completions.create = AsyncMock(
            side_effect=[
                _make_openai_response(valid_spec),
                MagicMock(choices=[MagicMock(message=MagicMock(content="Prompt content here " + "x" * 200))]),
            ]
        )
        spec = await pick_next_project(mock_openai_client)

    required = ["name", "title", "description", "stack", "category", "claude_code_prompt"]
    for field in required:
        assert field in spec, f"Missing required field: {field}"
        assert spec[field], f"Field is empty: {field}"


@pytest.mark.asyncio
async def test_market_signals_gathered():
    """_gather_market_signals returns a dict with expected keys."""
    from orchestrator.stages.idea_engine import _gather_market_signals

    with patch("httpx.AsyncClient") as mock_cls:
        mock_http = AsyncMock()
        mock_http.__aenter__.return_value = mock_http
        mock_http.__aexit__.return_value = None
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"items": []}
        mock_http.get = AsyncMock(return_value=mock_resp)
        mock_cls.return_value = mock_http

        signals = await _gather_market_signals()

    assert "github_trending" in signals
    assert "hn_posts" in signals
    assert "date" in signals
    assert isinstance(signals["github_trending"], list)
