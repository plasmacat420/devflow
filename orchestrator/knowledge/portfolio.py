"""
Faiz's portfolio knowledge base — used by the idea engine to pick the next project.
Update OWNER.existing_projects as new projects are built and deployed.
"""

OWNER = {
    "name": "Faiz Shaikh",
    "github_username": "plasmacat420",
    "title": "Senior AI Engineer",
    "location": "Pune, India",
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
    ],
    "existing_projects": [
        {
            "name": "mcp-server-toolkit",
            "category": "AI Infrastructure",
            "tags": ["mcp", "python", "fastapi"],
        },
        {
            "name": "rag-knowledge-base",
            "category": "Document Intelligence",
            "tags": ["rag", "langchain", "chromadb", "react"],
        },
        {
            "name": "fastapi-production-boilerplate",
            "category": "Backend",
            "tags": ["fastapi", "jwt", "rbac", "postgresql"],
        },
        {
            "name": "portfolio-voice-agent",
            "category": "Voice AI",
            "tags": ["livekit", "tts", "stt", "react"],
        },
        {
            "name": "langgraph-multi-agent",
            "category": "AI Agents",
            "tags": ["langgraph", "multi-agent", "fastapi"],
        },
        {
            "name": "llm-observability-dashboard",
            "category": "LLM Ops",
            "tags": ["observability", "fastapi", "react", "sqlite"],
        },
        {
            "name": "ai-data-analyst",
            "category": "Data",
            "tags": ["text-to-sql", "langchain", "pandas", "recharts"],
        },
        {
            "name": "devflow",
            "category": "AI Automation",
            "tags": ["automation", "pipeline", "claude-code"],
        },
    ],
    "target_roles": ["Senior AI Engineer", "Founding Engineer"],
    "linkedin": "linkedin.com/in/prepreater",
    "email": "faiz.corsair@gmail.com",
}

# Categories not yet covered — idea engine picks from these gaps
GAPS = [
    "WhatsApp AI Agent",
    "AI Code Review GitHub Action",
    "Real-time Collaborative Editor",
    "AI Document Generator",
    "K8s AI Workload Deployer",
    "Computer Vision API",
    "AI Financial Report Generator",
]

# LinkedIn post style guide — used by post_prompt.py
POST_STYLE = """
- Opens with a hook — one punchy line or a relatable problem
- Technical but accessible — explain what it does before how
- Shows architecture thinking — mentions one key engineering decision
- Ends with a CTA — link to GitHub + live demo
- Tone: confident, direct, sounds like a real engineer wrote it at 11pm
- Never sounds corporate or like a press release
- Uses real numbers where available (tests passing, latency, cost)
- 1 relevant code snippet if it fits naturally
- Max 15 hashtags, all relevant
"""
