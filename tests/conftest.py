"""Shared test fixtures for DevFlow test suite."""

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture
def tmp_project_dir(tmp_path):
    """A temporary directory to act as the project root."""
    return tmp_path


@pytest.fixture
def mock_openai_client():
    """A mock AsyncOpenAI client."""
    client = MagicMock()
    client.chat = MagicMock()
    client.chat.completions = MagicMock()
    client.chat.completions.create = AsyncMock()
    return client


@pytest.fixture
def sample_project_spec():
    return {
        "name": "whatsapp-ai-agent",
        "title": "WhatsApp AI Agent",
        "description": "An AI-powered WhatsApp bot using FastAPI and LangChain",
        "why": "Fills a gap in the portfolio by demonstrating messaging platform integration",
        "stack": ["FastAPI", "LangChain", "Twilio", "Redis", "React"],
        "category": "AI Agents",
        "estimated_hours": 2.0,
        "claude_code_prompt": "Build a complete WhatsApp AI Agent with " + "x" * 1000,
    }


@pytest.fixture
def sample_live_urls():
    return {
        "github_url": "https://github.com/plasmacat420/whatsapp-ai-agent",
        "pages_url": "https://plasmacat420.github.io/whatsapp-ai-agent",
        "render_url": "https://whatsapp-ai-agent-api.onrender.com",
        "docker_url": "ghcr.io/plasmacat420/whatsapp-ai-agent:latest",
        "all_live": True,
    }
