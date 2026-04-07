"""Application configuration — loaded from .env file."""

from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # LLM — Groq (primary) or OpenAI fallback
    GROQ_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    LLM_PROVIDER: str = "groq"          # "groq" | "openai"
    LLM_MODEL: str = "llama-3.3-70b-versatile"

    # GitHub
    GITHUB_TOKEN: str = ""

    # Render
    RENDER_API_KEY: str = ""

    # LinkedIn — not used; user posts manually via copy-to-clipboard
    LINKEDIN_EMAIL: str = ""
    LINKEDIN_PASSWORD: str = ""

    # Paths — Windows compatible via pathlib
    PROJECTS_BASE_DIR: str = str(Path.home() / "devflow_projects")
    CAPTURES_DIR: str = str(Path.home() / "devflow_projects" / "_captures")
    DATABASE_PATH: str = "./devflow.db"

    # Pipeline
    GITHUB_USERNAME: str = "plasmacat420"
    MAX_FIX_ATTEMPTS: int = 3
    CLAUDE_TIMEOUT_SECONDS: int = 1800
    RENDER_POLL_TIMEOUT_SECONDS: int = 300

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
