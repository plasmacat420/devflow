"""Tests for the surgical 12-check validator."""

from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from orchestrator.stages.validator import (
    CheckResult,
    _check_dockerfile,
    _check_github_actions_pages,
    _check_render_yaml,
    validate_project,
)


def _write_file(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture
def valid_project(tmp_path):
    """Create a minimal valid project structure."""
    # README with badge
    _write_file(
        tmp_path / "README.md",
        "# Test Project\n\n![CI](https://img.shields.io/badge/ci-passing-green) " + "x" * 500,
    )
    # .env.example
    _write_file(tmp_path / ".env.example", "OPENAI_API_KEY=sk-your-key\nDATABASE_URL=sqlite:///./test.db")
    # .gitignore
    _write_file(tmp_path / ".gitignore", ".env\n__pycache__\nnode_modules\ndist\n")
    # render.yaml
    _write_file(
        tmp_path / "render.yaml",
        yaml.dump(
            {
                "services": [
                    {
                        "type": "web",
                        "name": "test-project-api",
                        "runtime": "python",
                        "rootDir": "backend",
                        "buildCommand": "pip install -e .",
                        "startCommand": "uvicorn app.main:app --host 0.0.0.0 --port $PORT",
                        "healthCheckPath": "/health",
                    }
                ]
            }
        ),
    )
    # GitHub Actions workflows
    wf_dir = tmp_path / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    basic_wf = "on:\n  push:\n    branches: [main]\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps: []\n"
    _write_file(wf_dir / "ci.yml", basic_wf)
    docker_wf = basic_wf + "\nenv:\n  REGISTRY: ghcr.io\n  secrets.GITHUB_TOKEN: true\n"
    _write_file(wf_dir / "docker-publish.yml", docker_wf)
    # Backend with Dockerfile and health endpoint
    backend = tmp_path / "backend"
    backend.mkdir()
    _write_file(
        backend / "Dockerfile",
        "FROM python:3.11-slim\nEXPOSE 8000\nCMD [\"uvicorn\", \"app.main:app\"]\n",
    )
    app_dir = backend / "app"
    app_dir.mkdir()
    _write_file(
        app_dir / "main.py",
        'from fastapi import FastAPI\napp = FastAPI()\n@app.get("/health")\ndef health(): return {"status": "ok"}\n',
    )
    return tmp_path


# --- render.yaml checks ---

@pytest.mark.asyncio
async def test_render_yaml_valid(valid_project):
    result = await _check_render_yaml(valid_project)
    assert result.passed, f"Should pass: {result.error}"


@pytest.mark.asyncio
async def test_render_yaml_missing(tmp_path):
    result = await _check_render_yaml(tmp_path)
    assert not result.passed
    assert "missing" in result.error.lower()
    assert "render.yaml" in result.fix_hint


@pytest.mark.asyncio
async def test_render_yaml_no_health_check(tmp_path):
    _write_file(
        tmp_path / "render.yaml",
        yaml.dump({"services": [{"type": "web", "name": "test-api", "runtime": "python"}]}),
    )
    result = await _check_render_yaml(tmp_path)
    assert not result.passed
    assert "healthCheckPath" in result.fix_hint


@pytest.mark.asyncio
async def test_render_yaml_name_not_api(tmp_path):
    _write_file(
        tmp_path / "render.yaml",
        yaml.dump(
            {
                "services": [
                    {
                        "type": "web",
                        "name": "test-service",
                        "healthCheckPath": "/health",
                        "startCommand": "uvicorn app:app",
                    }
                ]
            }
        ),
    )
    result = await _check_render_yaml(tmp_path)
    assert not result.passed
    assert "-api" in result.fix_hint


# --- Dockerfile checks ---

@pytest.mark.asyncio
async def test_dockerfile_in_backend(valid_project):
    result = await _check_dockerfile(valid_project)
    assert result.passed, f"Should pass: {result.error}"


@pytest.mark.asyncio
async def test_dockerfile_missing(tmp_path):
    (tmp_path / "backend").mkdir()
    result = await _check_dockerfile(tmp_path)
    assert not result.passed
    assert "Dockerfile" in result.fix_hint


@pytest.mark.asyncio
async def test_dockerfile_missing_cmd(tmp_path):
    backend = tmp_path / "backend"
    backend.mkdir()
    _write_file(backend / "Dockerfile", "FROM python:3.11-slim\nEXPOSE 8000\n")
    result = await _check_dockerfile(tmp_path)
    assert not result.passed
    assert "CMD" in result.fix_hint


# --- pages.yml checks ---

@pytest.mark.asyncio
async def test_pages_yml_skipped_without_frontend(tmp_path):
    result = await _check_github_actions_pages(tmp_path)
    assert result.passed  # No frontend — skip


@pytest.mark.asyncio
async def test_pages_yml_missing(tmp_path):
    (tmp_path / "frontend").mkdir()
    result = await _check_github_actions_pages(tmp_path)
    assert not result.passed
    assert "pages.yml" in result.error


@pytest.mark.asyncio
async def test_pages_yml_missing_vite_url(tmp_path):
    (tmp_path / "frontend").mkdir()
    wf = tmp_path / ".github" / "workflows"
    wf.mkdir(parents=True)
    _write_file(wf / "pages.yml", "on:\n  push:\n    branches: [main]\njobs:\n  deploy:\n    steps: []\n")
    result = await _check_github_actions_pages(tmp_path)
    assert not result.passed
    assert "VITE_API_URL" in result.fix_hint


# --- Missing file detection from previous test suite ---

@pytest.mark.asyncio
async def test_missing_render_yaml_fails(tmp_path):
    _write_file(tmp_path / "README.md", "# Hi\n\n![badge](url)\n\n" + "x" * 500)
    _write_file(tmp_path / ".env.example", "KEY=value\n")
    _write_file(tmp_path / ".gitignore", ".env\n__pycache__\nnode_modules\n")

    async def noop(project_dir, result=None):
        if result is not None:
            return CheckResult("noop", True)
        return CheckResult("noop", True)

    with (
        patch("orchestrator.stages.validator._check_lint", return_value=CheckResult("lint", True)),
        patch("orchestrator.stages.validator._check_backend_tests", return_value=CheckResult("tests", True)),
        patch("orchestrator.stages.validator._check_frontend_build", return_value=CheckResult("frontend_build", True)),
        patch("orchestrator.stages.validator._check_github_actions_ci", return_value=CheckResult("actions_ci", True)),
        patch("orchestrator.stages.validator._check_github_actions_docker", return_value=CheckResult("actions_docker", True)),
        patch("orchestrator.stages.validator._check_github_actions_pages", return_value=CheckResult("actions_pages", True)),
        patch("orchestrator.stages.validator._check_dockerfile", return_value=CheckResult("dockerfile", True)),
        patch("orchestrator.stages.validator._check_health_endpoint", return_value=CheckResult("health_endpoint", True)),
        patch("orchestrator.stages.validator._check_gitignore", return_value=CheckResult("gitignore", True)),
    ):
        result = await validate_project(tmp_path)

    failed_names = [f.name for f in result.failed]
    assert "render_yaml" in failed_names


@pytest.mark.asyncio
async def test_readme_too_short_fails(tmp_path):
    _write_file(tmp_path / "README.md", "# Short README\nToo short.")

    with (
        patch("orchestrator.stages.validator._check_lint", return_value=CheckResult("lint", True)),
        patch("orchestrator.stages.validator._check_backend_tests", return_value=CheckResult("tests", True)),
        patch("orchestrator.stages.validator._check_frontend_build", return_value=CheckResult("frontend_build", True)),
        patch("orchestrator.stages.validator._check_github_actions_ci", return_value=CheckResult("actions_ci", True)),
        patch("orchestrator.stages.validator._check_github_actions_docker", return_value=CheckResult("actions_docker", True)),
        patch("orchestrator.stages.validator._check_github_actions_pages", return_value=CheckResult("actions_pages", True)),
        patch("orchestrator.stages.validator._check_dockerfile", return_value=CheckResult("dockerfile", True)),
        patch("orchestrator.stages.validator._check_health_endpoint", return_value=CheckResult("health_endpoint", True)),
        patch("orchestrator.stages.validator._check_render_yaml", return_value=CheckResult("render_yaml", True)),
        patch("orchestrator.stages.validator._check_env_example", return_value=CheckResult("env_example", True)),
        patch("orchestrator.stages.validator._check_gitignore", return_value=CheckResult("gitignore", True)),
    ):
        result = await validate_project(tmp_path)

    failed_names = [f.name for f in result.failed]
    assert "readme" in failed_names
