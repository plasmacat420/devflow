"""Tests for the deployer stage."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


@pytest.mark.asyncio
async def test_github_repo_creation(tmp_project_dir):
    """gh repo create must be called with correct arguments."""
    from orchestrator.utils.github import create_repo

    with patch("orchestrator.utils.github.run_command", new_callable=AsyncMock) as mock_cmd:
        mock_cmd.return_value = (0, "https://github.com/plasmacat420/test-repo", "")

        url = await create_repo(
            project_dir=tmp_project_dir,
            project_name="test-repo",
            description="A test project",
            username="plasmacat420",
        )

    assert url == "https://github.com/plasmacat420/test-repo"
    call_args = mock_cmd.call_args[0][0]  # First positional arg (the cmd list)
    assert "gh" in call_args
    assert "repo" in call_args
    assert "create" in call_args
    assert "--public" in call_args


@pytest.mark.asyncio
async def test_render_deploy_payload():
    """Render API must receive the correct service creation payload."""

    from orchestrator.utils.render import RenderClient

    client = RenderClient(api_key="test-key")

    captured_payload = {}

    async def mock_post(url, **kwargs):
        captured_payload.update(kwargs.get("json", {}))
        resp = MagicMock()
        resp.status_code = 201
        resp.json.return_value = {
            "service": {"id": "svc-123", "serviceDetails": {"url": "https://test-api.onrender.com"}}
        }
        return resp

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_http = AsyncMock()
        mock_http.__aenter__.return_value = mock_http
        mock_http.__aexit__.return_value = None
        mock_http.post = AsyncMock(side_effect=mock_post)
        mock_client_cls.return_value = mock_http

        service = await client.create_service(
            project_name="test-project",
            github_repo_url="https://github.com/plasmacat420/test-project",
            owner_id="owner-456",
        )

    assert service["name"] == "test-project-api"
    assert captured_payload["type"] == "web_service"
    assert captured_payload["name"] == "test-project-api"
    assert captured_payload["repo"] == "https://github.com/plasmacat420/test-project"
    assert captured_payload["autoDeploy"] == "yes"


@pytest.mark.asyncio
async def test_poll_until_live_success():
    """poll_until_live should return True when /health returns 200."""
    from orchestrator.utils.render import poll_until_live

    call_count = 0

    async def mock_get(url, **kwargs):
        nonlocal call_count
        call_count += 1
        resp = MagicMock()
        resp.status_code = 200
        return resp

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_http = AsyncMock()
        mock_http.__aenter__.return_value = mock_http
        mock_http.__aexit__.return_value = None
        mock_http.get = AsyncMock(side_effect=mock_get)
        mock_client_cls.return_value = mock_http

        with patch("asyncio.sleep", new_callable=AsyncMock):
            result = await poll_until_live("https://test-api.onrender.com", timeout=30)

    assert result is True


@pytest.mark.asyncio
async def test_poll_until_live_timeout():
    """poll_until_live should return False after timeout when health endpoint is down."""

    from orchestrator.utils.render import poll_until_live

    async def mock_get(url, **kwargs):
        resp = MagicMock()
        resp.status_code = 503
        return resp

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_http = AsyncMock()
        mock_http.__aenter__.return_value = mock_http
        mock_http.__aexit__.return_value = None
        mock_http.get = AsyncMock(side_effect=mock_get)
        mock_client_cls.return_value = mock_http

        with patch("asyncio.sleep", new_callable=AsyncMock):
            result = await poll_until_live("https://dead-service.onrender.com", timeout=20)

    assert result is False
