"""Render API v1 client."""

import asyncio

import httpx
from loguru import logger

RENDER_API_BASE = "https://api.render.com/v1"


class RenderClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    async def get_owner_id(self) -> str:
        """Fetch the authenticated owner's ID."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{RENDER_API_BASE}/owners", headers=self.headers, params={"limit": 1}
            )
            resp.raise_for_status()
            owners = resp.json()
            if not owners:
                raise RuntimeError("No Render owner found for this API key")
            return owners[0]["owner"]["id"]

    async def create_service(
        self,
        project_name: str,
        github_repo_url: str,
        owner_id: str,
        start_command: str = "uvicorn app.main:app --host 0.0.0.0 --port $PORT",
        build_command: str = "pip install -e .",
    ) -> dict:
        """Create a Render web service and return service info."""
        service_name = f"{project_name}-api"
        payload = {
            "type": "web_service",
            "name": service_name,
            "ownerId": owner_id,
            "repo": github_repo_url,
            "branch": "main",
            "autoDeploy": "yes",
            "serviceDetails": {
                "buildCommand": build_command,
                "startCommand": start_command,
                "envVars": [
                    {"key": "PYTHON_VERSION", "value": "3.11.0"},
                    {
                        "key": "CORS_ORIGINS",
                        "value": f"https://plasmacat420.github.io/{project_name}",
                    },
                ],
                "healthCheckPath": "/health",
            },
        }

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{RENDER_API_BASE}/services", headers=self.headers, json=payload, timeout=30
            )
            if resp.status_code not in (200, 201):
                raise RuntimeError(f"Render service creation failed: {resp.status_code} {resp.text}")

        data = resp.json()
        service_id = data["service"]["id"]
        service_url = f"https://{service_name}.onrender.com"
        logger.info(f"Created Render service: {service_name} ({service_id})")
        return {"id": service_id, "url": service_url, "name": service_name}

    async def wait_for_deploy(
        self, service_id: str, timeout: int = 300, poll_interval: int = 10
    ) -> bool:
        """Poll deploy status until live or timeout."""
        elapsed = 0
        async with httpx.AsyncClient() as client:
            while elapsed < timeout:
                try:
                    resp = await client.get(
                        f"{RENDER_API_BASE}/services/{service_id}/deploys",
                        headers=self.headers,
                        params={"limit": 1},
                    )
                    if resp.status_code == 200:
                        deploys = resp.json()
                        if deploys and deploys[0]["deploy"]["status"] == "live":
                            logger.info(f"Render service {service_id} is live")
                            return True
                except Exception as e:
                    logger.warning(f"Render poll error: {e}")

                await asyncio.sleep(poll_interval)
                elapsed += poll_interval

        logger.warning(f"Render deploy timed out after {timeout}s")
        return False


async def poll_until_live(url: str, timeout: int = 300) -> bool:
    """Poll GET {url}/health every 10s until 200 or timeout."""
    elapsed = 0
    async with httpx.AsyncClient() as client:
        while elapsed < timeout:
            try:
                resp = await client.get(f"{url}/health", timeout=10)
                if resp.status_code == 200:
                    logger.info(f"Service is live: {url}")
                    return True
            except Exception:
                pass
            await asyncio.sleep(10)
            elapsed += 10
    return False
