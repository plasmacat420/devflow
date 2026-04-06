"""
DevFlow Setup — run this once before using DevFlow.
python scripts/setup.py
"""

import subprocess
import sys
from pathlib import Path


def check(name, cmd, install_hint):
    try:
        subprocess.run(cmd, capture_output=True, check=True)
        status = True
    except (subprocess.CalledProcessError, FileNotFoundError):
        status = False

    icon = "OK" if status else "!!"
    print(f"  [{icon}] {name}")
    if not status:
        print(f"       -> {install_hint}")
    return status


def create_env():
    env_example = Path(".env.example")
    env_file = Path(".env")

    if env_file.exists():
        print("\n  .env already exists — skipping")
        return

    if not env_example.exists():
        print("\n  .env.example not found — skipping")
        return

    print("\nSetting up .env file...")
    content = env_example.read_text(encoding="utf-8")

    keys = {
        "OPENAI_API_KEY": "OpenAI API key (platform.openai.com)",
        "GITHUB_TOKEN": "GitHub Personal Access Token (repo + workflow scopes)",
        "RENDER_API_KEY": "Render API key (dashboard.render.com -> Account -> API Keys)",
        "LINKEDIN_EMAIL": "Your LinkedIn email",
        "LINKEDIN_PASSWORD": "Your LinkedIn password",
    }

    values = {}
    for key, desc in keys.items():
        val = input(f"  {desc}: ").strip()
        values[key] = val

    for key, val in values.items():
        content = content.replace(f"{key}=", f"{key}={val}")

    # Set Windows-compatible paths
    projects_dir = Path.home() / "devflow_projects"
    content = content.replace("PROJECTS_BASE_DIR=", f"PROJECTS_BASE_DIR={projects_dir}")

    env_file.write_text(content, encoding="utf-8")
    print("  [OK] .env created")


def main():
    print("DevFlow Setup\n")
    print("Checking dependencies...\n")

    all_good = True
    all_good &= check("Python 3.11+", ["python", "--version"], "Install from python.org")
    all_good &= check("Node.js 18+", ["node", "--version"], "Install from nodejs.org")
    all_good &= check(
        "Claude CLI", ["claude", "--version"], "npm install -g @anthropic-ai/claude-code"
    )
    all_good &= check(
        "gh CLI", ["gh", "auth", "status"], "Install from cli.github.com, then: gh auth login"
    )
    all_good &= check("Docker", ["docker", "info"], "Install Docker Desktop from docker.com")
    all_good &= check("git", ["git", "--version"], "Install from git-scm.com")

    print("\nInstalling Python dependencies...")
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-e", ".[dev]", "-q"],
        check=True,
    )
    print("  [OK] Python deps installed")

    print("\nInstalling Playwright browsers...")
    subprocess.run(
        [sys.executable, "-m", "playwright", "install", "chromium"],
        check=True,
    )
    print("  [OK] Playwright chromium installed")

    print("\nInstalling frontend dependencies...")
    subprocess.run(["npm", "install"], cwd="frontend", shell=True, check=True)
    print("  [OK] Frontend deps installed")

    # Create projects directory
    projects_dir = Path.home() / "devflow_projects"
    projects_dir.mkdir(exist_ok=True)
    (projects_dir / "_captures").mkdir(exist_ok=True)
    print(f"\n  [OK] Projects directory: {projects_dir}")

    create_env()

    print("\n" + "=" * 50)
    if all_good:
        print("DevFlow is ready!")
    else:
        print("Some dependencies missing — install them then re-run setup")

    print("\nTo start DevFlow:")
    print("  Terminal 1: uvicorn backend.main:app --reload --port 8000")
    print("  Terminal 2: cd frontend && npm run dev")
    print("  Open: http://localhost:5173")


if __name__ == "__main__":
    main()
