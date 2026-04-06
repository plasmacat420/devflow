"""
DevFlow Knowledge Base — Faiz's profile.
To use DevFlow for your own profile, edit this file or create a new profile
in config/profiles/ and set DEVFLOW_PROFILE env var.
"""

OWNER = {
    "name": "Faiz Shaikh",
    "github_username": "plasmacat420",
    "title": "Senior AI Engineer",
    "location": "Pune, India",
    "email": "faiz.corsair@gmail.com",
    "linkedin": "linkedin.com/in/prepreater",
    "target_roles": ["Senior AI Engineer", "Founding Engineer"],
    "skills": [
        "LangChain",
        "LangGraph",
        "FastAPI",
        "React",
        "LiveKit",
        "WebRTC",
        "Docker",
        "AWS",
        "PostgreSQL",
        "ChromaDB",
        "MCP",
        "Python",
        "TypeScript",
        "Celery",
        "Redis",
        "Deepgram",
        "ElevenLabs",
        "Playwright",
        "GitHub Actions",
        "Groq",
        "OpenAI",
        "Anthropic Claude",
        "aiosqlite",
        "Vite",
        "TailwindCSS",
        "Recharts",
    ],
    "existing_projects": [
        {"name": "mcp-server-toolkit", "category": "AI Infrastructure"},
        {"name": "rag-knowledge-base", "category": "Document Intelligence"},
        {"name": "fastapi-production-boilerplate", "category": "Backend"},
        {"name": "portfolio-voice-agent", "category": "Voice AI"},
        {"name": "langgraph-multi-agent", "category": "AI Agents"},
        {"name": "llm-observability-dashboard", "category": "LLM Ops"},
        {"name": "ai-data-analyst", "category": "Data"},
        {"name": "devflow", "category": "AI Automation"},
    ],
}

# Post voice guide — used by post_prompt.py
POST_STYLE = """
Writing style for LinkedIn posts:
- Opens with a hook — one punchy line or a relatable problem statement
- Technical but accessible — explains what it does before how it works
- Shows architecture thinking — mentions one key engineering decision
- Uses real numbers where available (tests passing, latency, cost savings)
- One code snippet if it fits naturally — short, not overwhelming
- Ends with links to GitHub and live demo
- Tone: confident, direct, sounds like a real engineer wrote it at 11pm
- Never corporate, never a press release, never uses "excited to share"
- Max 15 hashtags, all genuinely relevant
- Length: 200-400 words
- Always ends with a CTA pointing to the live demo
"""

# Market gap categories DevFlow should target
TARGET_CATEGORIES = [
    "AI developer tooling",
    "LLM infrastructure",
    "Real-time AI applications",
    "AI automation for businesses",
    "Data intelligence tools",
    "Voice AI systems",
    "Security and compliance AI",
    "Multi-modal AI applications",
]
