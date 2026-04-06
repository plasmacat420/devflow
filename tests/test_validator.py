"""Tests for the validator stage."""

from pathlib import Path

import pytest
import yaml

from orchestrator.stages.validator import validate_project


def _write_file(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _make_valid_project(base: Path):
    """Create a minimal valid project structure."""
    # README with badge
    _write_file(
        base / "README.md",
        "# Test Project\n\n[![Build](https://img.shields.io/badge/build-passing-brightgreen)]\n\n"
        + "A" * 250,
    )

    # .env.example
    _write_file(base / ".env.example", "API_KEY=your-key-here\nPORT=8000\n")

    # render.yaml
    render_cfg = {
        "services": [
            {
                "type": "web",
                "name": "test-project-api",
                "startCommand": "uvicorn app.main:app --host 0.0.0.0 --port $PORT",
                "healthCheckPath": "/health",
                "envVars": [{"key": "CORS_ORIGINS", "value": "https://plasmacat420.github.io/test-project"}],
            }
        ]
    }
    _write_file(base / "render.yaml", yaml.dump(render_cfg))

    # GitHub Actions workflows
    ci = {
        "on": {"push": {"branches": ["main"]}},
        "jobs": {"test": {"runs-on": "ubuntu-latest", "steps": [{"uses": "actions/checkout@v4"}]}},
    }
    _write_file(base / ".github" / "workflows" / "ci.yml", yaml.dump(ci))
    _write_file(base / ".github" / "workflows" / "docker-publish.yml", yaml.dump(ci))
    _write_file(base / ".github" / "workflows" / "pages.yml", yaml.dump(ci))

    # Dockerfile
    _write_file(
        base / "backend" / "Dockerfile",
        "FROM python:3.11-slim\nEXPOSE 8000\nCMD [\"uvicorn\", \"app.main:app\"]\n",
    )


@pytest.mark.asyncio
async def test_valid_project_passes(tmp_project_dir):
    """A project with all required files should pass validation."""
    _make_valid_project(tmp_project_dir)

    # Patch out slow checks
    from unittest.mock import patch


    async def mock_lint(project_dir, result):
        result.add_pass("lint")

    async def mock_tests(project_dir, result):
        result.add_pass("tests")

    async def mock_frontend(project_dir, result):
        result.add_pass("frontend_build (skipped — no frontend/)")

    with patch("orchestrator.stages.validator.check_lint", mock_lint), \
         patch("orchestrator.stages.validator.check_tests", mock_tests), \
         patch("orchestrator.stages.validator.check_frontend_build", mock_frontend):
        result = await validate_project(tmp_project_dir)

    assert result.success, f"Expected pass but got failures: {result.failed}"


@pytest.mark.asyncio
async def test_missing_render_yaml_fails(tmp_project_dir):
    """Missing render.yaml must be detected."""
    _write_file(tmp_project_dir / "README.md", "# Hi\n\n![badge]\n\n" + "x" * 250)
    _write_file(tmp_project_dir / ".env.example", "KEY=value\n")

    from unittest.mock import patch
    async def noop(d, r): r.add_pass("noop")

    with patch("orchestrator.stages.validator.check_lint", noop), \
         patch("orchestrator.stages.validator.check_tests", noop), \
         patch("orchestrator.stages.validator.check_frontend_build", noop), \
         patch("orchestrator.stages.validator.check_github_actions", noop), \
         patch("orchestrator.stages.validator.check_dockerfile", noop):
        result = await validate_project(tmp_project_dir)

    failed_checks = [f["check"] for f in result.failed]
    assert "render_yaml" in failed_checks


@pytest.mark.asyncio
async def test_missing_workflows_fails(tmp_project_dir):
    """Missing .github/workflows must be detected."""
    _make_valid_project(tmp_project_dir)
    import shutil
    shutil.rmtree(tmp_project_dir / ".github")

    from unittest.mock import patch
    async def noop(d, r): r.add_pass("noop")

    with patch("orchestrator.stages.validator.check_lint", noop), \
         patch("orchestrator.stages.validator.check_tests", noop), \
         patch("orchestrator.stages.validator.check_frontend_build", noop):
        result = await validate_project(tmp_project_dir)

    failed_checks = [f["check"] for f in result.failed]
    assert "github_actions" in failed_checks


@pytest.mark.asyncio
async def test_render_yaml_missing_health_check(tmp_project_dir):
    """render.yaml without healthCheckPath must fail."""
    _write_file(tmp_project_dir / "README.md", "# Test\n\n![badge]\n\n" + "x" * 250)
    _write_file(tmp_project_dir / ".env.example", "KEY=val\n")

    bad_render = {
        "services": [
            {
                "type": "web",
                "name": "test-api",
                "startCommand": "uvicorn app:app",
                # healthCheckPath intentionally missing
            }
        ]
    }
    _write_file(tmp_project_dir / "render.yaml", yaml.dump(bad_render))

    from unittest.mock import patch
    async def noop(d, r): r.add_pass("noop")

    with patch("orchestrator.stages.validator.check_lint", noop), \
         patch("orchestrator.stages.validator.check_tests", noop), \
         patch("orchestrator.stages.validator.check_frontend_build", noop), \
         patch("orchestrator.stages.validator.check_github_actions", noop), \
         patch("orchestrator.stages.validator.check_dockerfile", noop):
        result = await validate_project(tmp_project_dir)

    failed_checks = [f["check"] for f in result.failed]
    assert "render_yaml" in failed_checks
    assert any("healthCheckPath" in f["error"] for f in result.failed if f["check"] == "render_yaml")


@pytest.mark.asyncio
async def test_readme_too_short_fails(tmp_project_dir):
    """README with < 200 chars must fail."""
    _write_file(tmp_project_dir / "README.md", "# Short README\nToo short.")

    from unittest.mock import patch
    async def noop(d, r): r.add_pass("noop")

    with patch("orchestrator.stages.validator.check_lint", noop), \
         patch("orchestrator.stages.validator.check_tests", noop), \
         patch("orchestrator.stages.validator.check_frontend_build", noop), \
         patch("orchestrator.stages.validator.check_github_actions", noop), \
         patch("orchestrator.stages.validator.check_dockerfile", noop), \
         patch("orchestrator.stages.validator.check_render_yaml", noop), \
         patch("orchestrator.stages.validator.check_env_example", noop):
        result = await validate_project(tmp_project_dir)

    failed_checks = [f["check"] for f in result.failed]
    assert "readme" in failed_checks
