"""
DevFlow First-Time Setup Wizard
Run: python scripts/setup.py

Checks all dependencies, creates .env from .env.example,
and prepares the runtime directories.
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
ENV_EXAMPLE = ROOT / ".env.example"
ENV_FILE = ROOT / ".env"

RESET = "\033[0m"
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BOLD = "\033[1m"
CYAN = "\033[96m"


def ok(msg): print(f"  {GREEN}✓{RESET} {msg}")
def fail(msg): print(f"  {RED}✗{RESET} {msg}")
def warn(msg): print(f"  {YELLOW}⚠{RESET} {msg}")
def info(msg): print(f"  {CYAN}→{RESET} {msg}")


def section(title):
    print(f"\n{BOLD}{title}{RESET}")
    print("─" * 50)


def check_python():
    section("Python")
    version = sys.version_info
    if version >= (3, 11):
        ok(f"Python {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        fail(f"Python 3.11+ required, found {version.major}.{version.minor}")
        return False


def check_node():
    section("Node.js")
    node = shutil.which("node")
    if not node:
        fail("Node.js not found — install from https://nodejs.org/")
        return False
    result = subprocess.run(["node", "--version"], capture_output=True, text=True)
    version_str = result.stdout.strip().lstrip("v")
    try:
        major = int(version_str.split(".")[0])
        if major >= 18:
            ok(f"Node.js v{version_str}")
            return True
        else:
            fail(f"Node.js 18+ required, found v{version_str}")
            return False
    except ValueError:
        warn(f"Could not parse Node.js version: {version_str}")
        return True


def check_claude_cli():
    section("Claude Code CLI")
    for cmd in ["claude", "claude.cmd"]:
        if shutil.which(cmd):
            ok(f"Claude CLI found: {cmd}")
            return True

    npm_global = Path.home() / "AppData" / "Roaming" / "npm" / "claude.cmd"
    if npm_global.exists():
        ok(f"Claude CLI found: {npm_global}")
        return True

    fail("Claude CLI not found")
    info("Install with: npm install -g @anthropic-ai/claude-code")
    return False


def check_gh_cli():
    section("GitHub CLI (gh)")
    if not shutil.which("gh"):
        fail("gh CLI not found — install from https://cli.github.com/")
        return False

    result = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True)
    if result.returncode == 0:
        ok("gh CLI authenticated")
        return True
    else:
        fail("gh CLI not authenticated")
        info("Run: gh auth login")
        return False


def check_docker():
    section("Docker")
    if not shutil.which("docker"):
        warn("Docker not found — docker build validation will be skipped")
        return True  # non-fatal

    result = subprocess.run(["docker", "info"], capture_output=True, text=True)
    if result.returncode == 0:
        ok("Docker is running")
        return True
    else:
        warn("Docker is not running — start Docker Desktop")
        return True  # non-fatal


def check_playwright():
    section("Playwright")
    try:
        import importlib.util
        if importlib.util.find_spec("playwright") is not None:
            ok("playwright Python package installed")
        else:
            raise ImportError
    except ImportError:
        warn("playwright not installed — run: pip install playwright")
        info("Then: playwright install chromium")
        return True  # will be installed with pip install -e .

    result = subprocess.run(
        ["playwright", "install", "chromium"],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        ok("Chromium installed for Playwright")
    else:
        warn("playwright install chromium failed — run manually")
    return True


def create_env():
    section(".env Configuration")

    if ENV_FILE.exists():
        warn(".env already exists — skipping")
        return

    if not ENV_EXAMPLE.exists():
        fail(".env.example not found")
        return

    example_content = ENV_EXAMPLE.read_text(encoding="utf-8")
    print("\nCreating .env from .env.example...")
    print(f"{YELLOW}Enter values for each key (press Enter to keep placeholder):{RESET}\n")

    lines = []
    for line in example_content.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            lines.append(line)
            continue

        if "=" in stripped:
            key, default = stripped.split("=", 1)
            key = key.strip()
            default = default.strip()

            # Skip path vars — use defaults
            if key in ("PROJECTS_BASE_DIR", "CAPTURES_DIR", "GITHUB_USERNAME",
                        "MAX_FIX_ATTEMPTS", "CLAUDE_TIMEOUT_SECONDS", "RENDER_POLL_TIMEOUT_SECONDS"):
                lines.append(line)
                continue

            value = input(f"  {CYAN}{key}{RESET} [{default}]: ").strip()
            if not value:
                value = default
            lines.append(f"{key}={value}")
        else:
            lines.append(line)

    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ok(f".env created at {ENV_FILE}")


def create_directories():
    section("Runtime Directories")

    # Load PROJECTS_BASE_DIR from .env if present
    projects_dir = Path.home() / "devflow_projects"
    captures_dir = projects_dir / "_captures"

    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            if line.startswith("PROJECTS_BASE_DIR="):
                projects_dir = Path(line.split("=", 1)[1].strip())
            if line.startswith("CAPTURES_DIR="):
                captures_dir = Path(line.split("=", 1)[1].strip())

    projects_dir.mkdir(parents=True, exist_ok=True)
    captures_dir.mkdir(parents=True, exist_ok=True)
    ok(f"Projects dir: {projects_dir}")
    ok(f"Captures dir: {captures_dir}")


def print_summary(results: dict):
    section("Setup Summary")
    all_ok = all(results.values())
    for check, passed in results.items():
        if passed:
            ok(check)
        else:
            fail(check)

    print()
    if all_ok:
        print(f"{GREEN}{BOLD}✓ Setup complete!{RESET}\n")
        print("Start the backend:")
        print(f"  {CYAN}uvicorn backend.main:app --reload{RESET}\n")
        print("Start the frontend (in a new terminal):")
        print(f"  {CYAN}cd frontend && npm install && npm run dev{RESET}\n")
        print(f"Open: {CYAN}http://localhost:5173{RESET}")
    else:
        print(f"{RED}{BOLD}✗ Some checks failed — fix the issues above before running DevFlow.{RESET}")


def main():
    print(f"\n{BOLD}{CYAN}DevFlow Setup Wizard{RESET}")
    print("=" * 50)

    results = {
        "Python 3.11+": check_python(),
        "Node.js 18+": check_node(),
        "Claude CLI": check_claude_cli(),
        "gh CLI (authenticated)": check_gh_cli(),
        "Docker": check_docker(),
        "Playwright": check_playwright(),
    }

    create_env()
    create_directories()
    print_summary(results)


if __name__ == "__main__":
    main()
