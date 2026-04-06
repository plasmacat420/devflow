"""Stage 3 — Validator: runs all quality and deployment checks on a built project."""

from dataclasses import dataclass, field
from pathlib import Path

import yaml
from loguru import logger

from orchestrator.utils.windows import run_command


@dataclass
class ValidationResult:
    passed: list[str] = field(default_factory=list)
    failed: list[dict] = field(default_factory=list)

    @property
    def success(self) -> bool:
        return len(self.failed) == 0

    def add_pass(self, check: str):
        self.passed.append(check)
        logger.info(f"[PASS] {check}")

    def add_fail(self, check: str, error: str, fixable: bool = True):
        self.failed.append({"check": check, "error": error, "fixable": fixable})
        logger.warning(f"[FAIL] {check}: {error[:200]}")

    def summary(self) -> str:
        lines = [f"Validation: {len(self.passed)} passed, {len(self.failed)} failed"]
        for f in self.failed:
            lines.append(f"  FAILED: {f['check']} — {f['error'][:100]}")
        return "\n".join(lines)


async def validate_project(project_dir: Path) -> ValidationResult:
    """Run all validation checks on the built project directory."""
    result = ValidationResult()

    checks = [
        check_readme,
        check_env_example,
        check_render_yaml,
        check_github_actions,
        check_dockerfile,
        check_lint,
        check_tests,
        check_frontend_build,
    ]

    for check in checks:
        await check(project_dir, result)

    return result


async def check_readme(project_dir: Path, result: ValidationResult):
    readme = project_dir / "README.md"
    if not readme.exists():
        result.add_fail("readme", "README.md not found")
        return
    content = readme.read_text(encoding="utf-8", errors="replace")
    if len(content) < 200:
        result.add_fail("readme", f"README.md too short ({len(content)} chars, need ≥200)")
        return
    if not any(badge in content for badge in ["![", "[![", "shields.io", "badge"]):
        result.add_fail("readme", "README.md has no badges")
        return
    result.add_pass("readme")


async def check_env_example(project_dir: Path, result: ValidationResult):
    env_file = project_dir / ".env.example"
    if not env_file.exists():
        result.add_fail("env_example", ".env.example not found")
        return
    content = env_file.read_text(encoding="utf-8", errors="replace").strip()
    if not content:
        result.add_fail("env_example", ".env.example is empty")
        return
    result.add_pass("env_example")


async def check_render_yaml(project_dir: Path, result: ValidationResult):
    render_file = project_dir / "render.yaml"
    if not render_file.exists():
        result.add_fail("render_yaml", "render.yaml not found at project root")
        return

    try:
        data = yaml.safe_load(render_file.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        result.add_fail("render_yaml", f"render.yaml is invalid YAML: {e}")
        return

    services = data.get("services", [])
    if not services:
        result.add_fail("render_yaml", "render.yaml has no services defined")
        return

    svc = services[0]
    checks_passed = True

    if svc.get("type") != "web":
        result.add_fail("render_yaml", f"Service type must be 'web', got '{svc.get('type')}'")
        checks_passed = False

    if not svc.get("startCommand") and not svc.get("startCommand"):
        result.add_fail("render_yaml", "render.yaml missing startCommand")
        checks_passed = False

    if not svc.get("healthCheckPath"):
        result.add_fail("render_yaml", "render.yaml missing healthCheckPath")
        checks_passed = False

    name = svc.get("name", "")
    if not name.endswith("-api"):
        result.add_fail("render_yaml", f"Service name must end with '-api', got '{name}'")
        checks_passed = False

    if checks_passed:
        result.add_pass("render_yaml")


async def check_github_actions(project_dir: Path, result: ValidationResult):
    workflows_dir = project_dir / ".github" / "workflows"
    if not workflows_dir.exists():
        result.add_fail("github_actions", ".github/workflows/ directory not found")
        return

    required_workflows = ["ci.yml", "docker-publish.yml", "pages.yml"]
    all_ok = True

    for wf_name in required_workflows:
        wf_path = workflows_dir / wf_name
        if not wf_path.exists():
            result.add_fail("github_actions", f"Missing workflow: {wf_name}")
            all_ok = False
            continue

        try:
            data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            result.add_fail("github_actions", f"{wf_name} is invalid YAML: {e}")
            all_ok = False
            continue

        if "on" not in data:
            result.add_fail("github_actions", f"{wf_name} missing 'on' trigger")
            all_ok = False

        if "jobs" not in data or not data["jobs"]:
            result.add_fail("github_actions", f"{wf_name} has no jobs defined")
            all_ok = False

    if all_ok:
        result.add_pass("github_actions")


async def check_dockerfile(project_dir: Path, result: ValidationResult):
    # Check backend/ first, then root
    candidates = [project_dir / "backend" / "Dockerfile", project_dir / "Dockerfile"]
    dockerfile = next((p for p in candidates if p.exists()), None)

    if not dockerfile:
        result.add_fail("dockerfile", "Dockerfile not found in backend/ or project root")
        return

    content = dockerfile.read_text(encoding="utf-8", errors="replace")
    issues = []

    if "FROM python" not in content:
        issues.append("Missing 'FROM python' base image")
    if "EXPOSE" not in content:
        issues.append("Missing EXPOSE instruction")
    if "CMD" not in content and "ENTRYPOINT" not in content:
        issues.append("Missing CMD or ENTRYPOINT")

    if issues:
        result.add_fail("dockerfile", "; ".join(issues))
    else:
        result.add_pass("dockerfile")


async def check_lint(project_dir: Path, result: ValidationResult):
    """Run ruff check on the project."""
    code, stdout, stderr = await run_command(
        ["ruff", "check", ".", "--output-format=concise"],
        cwd=project_dir,
        timeout=60,
    )
    if code != 0:
        output = (stdout + stderr).strip()[:500]
        result.add_fail("lint", f"ruff found issues:\n{output}", fixable=True)
    else:
        result.add_pass("lint")


async def check_tests(project_dir: Path, result: ValidationResult):
    """Run pytest in the project."""
    # Prefer backend/ subdirectory if tests live there
    test_dirs = ["tests", "backend/tests", "test"]
    test_dir = next(
        (project_dir / d for d in test_dirs if (project_dir / d).exists()),
        None,
    )

    if not test_dir:
        # No tests directory — soft fail
        result.add_fail("tests", "No tests/ directory found", fixable=True)
        return

    code, stdout, stderr = await run_command(
        ["python", "-m", "pytest", "--tb=short", "-q", str(test_dir)],
        cwd=project_dir,
        timeout=120,
    )

    if code != 0:
        output = (stdout + stderr).strip()[:800]
        result.add_fail("tests", f"pytest failed:\n{output}", fixable=True)
    else:
        result.add_pass("tests")


async def check_frontend_build(project_dir: Path, result: ValidationResult):
    """Run npm run build in frontend/ if it exists."""
    frontend_dir = project_dir / "frontend"
    if not frontend_dir.exists():
        # No frontend — not a failure for API-only projects
        result.add_pass("frontend_build (skipped — no frontend/)")
        return

    pkg = frontend_dir / "package.json"
    if not pkg.exists():
        result.add_fail("frontend_build", "frontend/package.json not found")
        return

    # Install deps first
    code, _, stderr = await run_command(
        ["npm", "install", "--prefer-offline"],
        cwd=frontend_dir,
        timeout=120,
    )
    if code != 0:
        result.add_fail("frontend_build", f"npm install failed: {stderr[:300]}")
        return

    code, stdout, stderr = await run_command(
        ["npm", "run", "build"],
        cwd=frontend_dir,
        timeout=120,
    )
    if code != 0:
        output = (stdout + stderr).strip()[:500]
        result.add_fail("frontend_build", f"npm run build failed:\n{output}", fixable=True)
    else:
        result.add_pass("frontend_build")
