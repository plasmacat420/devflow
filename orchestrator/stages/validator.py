"""
DevFlow Validator — 12 non-negotiable checks for deploy-ready projects.
Every check maps to a specific surgical fix prompt in fixer.py.
"""

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class CheckResult:
    name: str
    passed: bool
    error: str = ""
    fix_hint: str = ""
    critical: bool = True


@dataclass
class ValidationResult:
    checks: list[CheckResult] = field(default_factory=list)

    @property
    def passed(self) -> list[CheckResult]:
        return [c for c in self.checks if c.passed]

    @property
    def failed(self) -> list[CheckResult]:
        return [c for c in self.checks if not c.passed]

    @property
    def success(self) -> bool:
        return all(c.passed for c in self.checks if c.critical)

    def summary(self) -> str:
        lines = [f"Validation: {len(self.passed)}/{len(self.checks)} checks passed"]
        for c in self.failed:
            lines.append(f"  FAILED [{c.name}]: {c.error}")
        return "\n".join(lines)


async def validate_project(project_dir: Path) -> ValidationResult:
    result = ValidationResult()

    checks = [
        _check_readme,
        _check_env_example,
        _check_gitignore,
        _check_dockerfile,
        _check_render_yaml,
        _check_github_actions_ci,
        _check_github_actions_docker,
        _check_github_actions_pages,
        _check_health_endpoint,
        _check_backend_tests,
        _check_lint,
        _check_frontend_build,
    ]

    for check_fn in checks:
        result.checks.append(await check_fn(project_dir))

    return result


async def _check_readme(project_dir: Path) -> CheckResult:
    readme = project_dir / "README.md"
    if not readme.exists():
        return CheckResult(
            "readme",
            False,
            "README.md missing",
            "Create README.md with project title, description, badges (CI, license, python version), "
            "features, quick start, and API reference.",
        )
    content = readme.read_text(encoding="utf-8")
    if len(content) < 500:
        return CheckResult(
            "readme",
            False,
            f"README.md too short ({len(content)} chars)",
            "Expand README.md to at least 500 characters. Add features section, quick start, and API reference.",
        )
    if "![" not in content:
        return CheckResult(
            "readme",
            False,
            "README.md has no badges",
            "Add shields.io badges to README.md: CI status, Python version, License MIT.",
        )
    return CheckResult("readme", True)


async def _check_env_example(project_dir: Path) -> CheckResult:
    env_file = project_dir / ".env.example"
    if not env_file.exists():
        return CheckResult(
            "env_example",
            False,
            ".env.example missing",
            "Create .env.example with all required environment variables. "
            "Each key should have a placeholder value and a comment.",
        )
    if len(env_file.read_text()) < 20:
        return CheckResult(
            "env_example",
            False,
            ".env.example is empty",
            "Add all required API keys and config values to .env.example with placeholder values.",
        )
    return CheckResult("env_example", True)


async def _check_gitignore(project_dir: Path) -> CheckResult:
    gi = project_dir / ".gitignore"
    if not gi.exists():
        return CheckResult(
            "gitignore",
            False,
            ".gitignore missing",
            "Create .gitignore covering: .env, __pycache__, *.pyc, node_modules, dist, "
            ".pytest_cache, *.egg-info, htmlcov, .coverage, *.db",
        )
    content = gi.read_text()
    missing = [x for x in [".env", "__pycache__", "node_modules"] if x not in content]
    if missing:
        return CheckResult(
            "gitignore",
            False,
            f".gitignore missing: {missing}",
            f"Add these entries to .gitignore: {', '.join(missing)}",
        )
    return CheckResult("gitignore", True)


async def _check_dockerfile(project_dir: Path) -> CheckResult:
    """
    Check Dockerfile exists. For projects with backend/ subdirectory,
    Dockerfile should be in backend/. For flat projects, in root.
    """
    backend_dir = project_dir / "backend"

    if backend_dir.exists():
        dockerfile = backend_dir / "Dockerfile"
        if not dockerfile.exists():
            return CheckResult(
                "dockerfile",
                False,
                "Dockerfile missing in backend/",
                "Create backend/Dockerfile with multi-stage build: python:3.11-slim builder stage, "
                "then slim final stage. Non-root user, EXPOSE 8000, CMD uvicorn app.main:app "
                "--host 0.0.0.0 --port 8000",
            )
    else:
        dockerfile = project_dir / "Dockerfile"
        if not dockerfile.exists():
            return CheckResult(
                "dockerfile",
                False,
                "Dockerfile missing in project root",
                "Create Dockerfile in project root with multi-stage build: python:3.11-slim builder, "
                "slim final. Non-root user, EXPOSE 8000.",
            )

    content = dockerfile.read_text(encoding="utf-8")
    required = ["FROM python", "EXPOSE", "CMD"]
    missing = [r for r in required if r not in content]
    if missing:
        return CheckResult(
            "dockerfile",
            False,
            f"Dockerfile missing: {missing}",
            f"Add to Dockerfile: {', '.join(missing)}",
        )

    return CheckResult("dockerfile", True)


async def _check_render_yaml(project_dir: Path) -> CheckResult:
    """
    render.yaml must exist at project ROOT.
    Service name must end with -api.
    Must have healthCheckPath: /health.
    rootDir must point to backend/ if it exists.
    """
    render_file = project_dir / "render.yaml"
    if not render_file.exists():
        project_name = project_dir.name
        backend_exists = (project_dir / "backend").exists()
        root_dir_line = "\n    rootDir: backend" if backend_exists else ""
        return CheckResult(
            "render_yaml",
            False,
            "render.yaml missing at project root",
            f"""Create render.yaml at project root:
services:
  - type: web
    name: {project_name}-api
    runtime: python{root_dir_line}
    buildCommand: pip install -e .
    startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT
    healthCheckPath: /health
    envVars:
      - key: CORS_ORIGINS
        value: '["https://plasmacat420.github.io"]'""",
        )

    try:
        content = yaml.safe_load(render_file.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        return CheckResult(
            "render_yaml", False, f"render.yaml invalid YAML: {e}", "Fix render.yaml YAML syntax errors."
        )

    if not content or "services" not in content or not content["services"]:
        return CheckResult(
            "render_yaml",
            False,
            "render.yaml has no services",
            "render.yaml must have a services list with at least one web service.",
        )

    service = content["services"][0]
    issues = []

    if service.get("type") != "web":
        issues.append("service type must be 'web'")

    if not service.get("name", "").endswith("-api"):
        issues.append(f"service name must end with '-api', got: {service.get('name')}")

    if not service.get("healthCheckPath"):
        issues.append("missing healthCheckPath: /health")
    elif service.get("healthCheckPath") != "/health":
        issues.append(f"healthCheckPath should be /health, got: {service.get('healthCheckPath')}")

    if not service.get("startCommand"):
        issues.append("missing startCommand")

    if (project_dir / "backend").exists() and not service.get("rootDir"):
        issues.append("project has backend/ directory but render.yaml missing rootDir: backend")

    if issues:
        return CheckResult(
            "render_yaml",
            False,
            f"render.yaml issues: {'; '.join(issues)}",
            f"Fix render.yaml: {'; '.join(issues)}",
        )

    return CheckResult("render_yaml", True)


async def _check_github_actions_ci(project_dir: Path) -> CheckResult:
    ci = project_dir / ".github" / "workflows" / "ci.yml"
    if not ci.exists():
        return CheckResult(
            "actions_ci",
            False,
            ".github/workflows/ci.yml missing",
            "Create .github/workflows/ci.yml that runs on push and pull_request to main. "
            "Jobs: lint (ruff check + ruff format --check) and test (pytest --cov). "
            "Use actions/cache for pip. Set TEST_DATABASE_URL env var if needed.",
        )
    return CheckResult("actions_ci", True)


async def _check_github_actions_docker(project_dir: Path) -> CheckResult:
    docker_wf = project_dir / ".github" / "workflows" / "docker-publish.yml"
    if not docker_wf.exists():
        return CheckResult(
            "actions_docker",
            False,
            ".github/workflows/docker-publish.yml missing",
            "Create .github/workflows/docker-publish.yml that triggers on push to main. "
            "Uses docker/setup-buildx-action, logs in to ghcr.io with secrets.GITHUB_TOKEN, "
            "builds and pushes multi-arch image (linux/amd64,linux/arm64) to "
            "ghcr.io/plasmacat420/{project-name}:latest",
        )

    content = docker_wf.read_text(encoding="utf-8")
    issues = []
    if "ghcr.io" not in content:
        issues.append("missing GHCR registry reference")
    if "secrets.GITHUB_TOKEN" not in content and "GITHUB_TOKEN" not in content:
        issues.append("missing secrets.GITHUB_TOKEN for GHCR login")
    if issues:
        return CheckResult(
            "actions_docker",
            False,
            f"docker-publish.yml: {'; '.join(issues)}",
            f"Fix docker-publish.yml: {'; '.join(issues)}",
        )
    return CheckResult("actions_docker", True)


async def _check_github_actions_pages(project_dir: Path) -> CheckResult:
    pages_wf = project_dir / ".github" / "workflows" / "pages.yml"
    frontend_dir = project_dir / "frontend"

    if not frontend_dir.exists():
        return CheckResult("actions_pages", True)  # No frontend — skip

    if not pages_wf.exists():
        project_name = project_dir.name
        return CheckResult(
            "actions_pages",
            False,
            ".github/workflows/pages.yml missing",
            f"Create .github/workflows/pages.yml:\n"
            f"- Trigger: push to main\n"
            f"- Steps: checkout, setup node 20, npm ci in frontend/, "
            f"npm run build with env VITE_API_URL=https://{project_name}-api.onrender.com\n"
            f"- Deploy frontend/dist to GitHub Pages using peaceiris/actions-gh-pages@v4",
        )

    content = pages_wf.read_text(encoding="utf-8")
    issues = []
    if "VITE_API_URL" not in content:
        issues.append("missing VITE_API_URL env var — frontend won't know where the backend is")
    if "onrender.com" not in content and "VITE_API_URL" not in content:
        issues.append("VITE_API_URL not pointing to Render URL")
    if "peaceiris" not in content and "actions/deploy-pages" not in content:
        issues.append("missing GitHub Pages deployment action")

    if issues:
        project_name = project_dir.name
        return CheckResult(
            "actions_pages",
            False,
            f"pages.yml issues: {'; '.join(issues)}",
            f"Fix pages.yml: {'; '.join(issues)}. "
            f"VITE_API_URL must be https://{project_name}-api.onrender.com",
        )

    return CheckResult("actions_pages", True)


async def _check_health_endpoint(project_dir: Path) -> CheckResult:
    """Check that a main.py has a /health endpoint defined."""
    main_files = list(project_dir.rglob("main.py"))
    for main_file in main_files:
        content = main_file.read_text(encoding="utf-8", errors="ignore")
        if "/health" in content:
            return CheckResult("health_endpoint", True)
    return CheckResult(
        "health_endpoint",
        False,
        "No /health endpoint found in any main.py",
        'Add GET /health endpoint to main.py that returns {"status": "ok", "version": "0.1.0"}. '
        "Render uses this for health checks.",
    )


async def _check_backend_tests(project_dir: Path) -> CheckResult:
    """Run pytest and check it passes."""
    backend_dir = project_dir / "backend"
    test_dir = backend_dir / "tests" if backend_dir.exists() else project_dir / "tests"

    if not test_dir.exists():
        return CheckResult(
            "tests",
            False,
            "No tests/ directory found",
            "Create tests/ directory with at least basic tests for main endpoints. "
            "Use pytest with httpx.AsyncClient for FastAPI testing.",
        )

    run_dir = backend_dir if backend_dir.exists() else project_dir

    try:
        result = subprocess.run(
            ["python", "-m", "pytest", "--tb=short", "-q", "--no-header"],
            cwd=str(run_dir),
            capture_output=True,
            text=True,
            timeout=120,
        )

        if result.returncode != 0:
            output = result.stdout + result.stderr
            lines = output.split("\n")
            error_lines = [
                ln for ln in lines if "FAILED" in ln or "ERROR" in ln or "assert" in ln.lower()
            ]
            error_summary = "\n".join(error_lines[:10])
            return CheckResult(
                "tests",
                False,
                f"pytest failed:\n{error_summary}",
                f"Fix failing tests. Errors:\n{error_summary}",
            )

        return CheckResult("tests", True)
    except subprocess.TimeoutExpired:
        return CheckResult(
            "tests",
            False,
            "pytest timed out after 120s",
            "Tests are taking too long. Check for infinite loops or missing mocks on external API calls.",
        )
    except FileNotFoundError:
        return CheckResult(
            "tests",
            False,
            "pytest not found — deps not installed",
            "Run pip install -e '.[dev]' in the backend directory first.",
        )


async def _check_lint(project_dir: Path) -> CheckResult:
    """Run ruff check."""
    run_dir = project_dir / "backend" if (project_dir / "backend").exists() else project_dir

    try:
        result = subprocess.run(
            ["python", "-m", "ruff", "check", ".", "--output-format=concise"],
            cwd=str(run_dir),
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            errors = result.stdout[:500]
            return CheckResult(
                "lint",
                False,
                f"ruff found issues:\n{errors}",
                f"Fix these ruff lint errors:\n{errors}\nOr run: ruff check . --fix && ruff format .",
            )
        return CheckResult("lint", True)
    except FileNotFoundError:
        return CheckResult(
            "lint", False, "ruff not found", "Install ruff: pip install ruff. Then run: ruff check . --fix"
        )


async def _check_frontend_build(project_dir: Path) -> CheckResult:
    """Run npm run build in frontend/ if it exists."""
    frontend_dir = project_dir / "frontend"
    if not frontend_dir.exists():
        return CheckResult("frontend_build", True)  # No frontend — skip

    try:
        result = subprocess.run(
            ["npm", "run", "build"],
            cwd=str(frontend_dir),
            capture_output=True,
            text=True,
            timeout=120,
            shell=True,  # Windows
        )
        if result.returncode != 0:
            error = (result.stdout + result.stderr)[:500]
            return CheckResult(
                "frontend_build",
                False,
                f"npm run build failed:\n{error}",
                f"Fix frontend build errors:\n{error}",
            )

        dist_index = frontend_dir / "dist" / "index.html"
        if not dist_index.exists():
            return CheckResult(
                "frontend_build",
                False,
                "Build succeeded but dist/index.html not found",
                "Check vite.config.js build output directory. Should output to frontend/dist/",
            )

        return CheckResult("frontend_build", True)
    except subprocess.TimeoutExpired:
        return CheckResult(
            "frontend_build",
            False,
            "npm run build timed out",
            "Frontend build is taking too long. Check for circular imports or build config issues.",
        )
