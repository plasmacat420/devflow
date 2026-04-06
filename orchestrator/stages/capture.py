"""Stage 6 — Capture: Playwright screenshot + 30s demo video."""

import asyncio
from datetime import datetime, timezone
from pathlib import Path

from loguru import logger


async def capture_demo(
    pages_url: str,
    project_name: str,
    output_dir: Path,
) -> dict:
    """
    1. Launch Playwright Chromium (headless)
    2. Navigate to pages_url and wait for networkidle
    3. Take full-page screenshot
    4. Record 30s video using Playwright's built-in recorder
    5. Return paths and metadata

    Windows note: Playwright installs to %USERPROFILE%/AppData/Local/ms-playwright
    Run once: playwright install chromium
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    screenshot_path = output_dir / f"{project_name}_screenshot.png"
    video_dir = output_dir / f"{project_name}_video"
    video_dir.mkdir(parents=True, exist_ok=True)

    from playwright.async_api import async_playwright

    page_title = project_name
    captured_at = datetime.now(timezone.utc).isoformat()

    try:
        async with async_playwright() as p:
            # --- Screenshot ---
            browser = await p.chromium.launch(headless=True)
            try:
                page = await browser.new_page(viewport={"width": 1920, "height": 1080})
                await page.goto(pages_url, wait_until="networkidle", timeout=30000)
                await asyncio.sleep(3)  # let animations settle

                page_title = await page.title() or project_name
                await take_screenshot(page, screenshot_path)
                logger.info(f"Screenshot saved: {screenshot_path}")
            finally:
                await browser.close()

            # --- Video ---
            video_path = await record_video(p, pages_url, video_dir, project_name, duration=30)
            logger.info(f"Video saved: {video_path}")

    except Exception as e:
        logger.error(f"Playwright capture failed: {e}")
        # Return partial results — non-fatal
        return {
            "screenshot_path": str(screenshot_path) if screenshot_path.exists() else None,
            "video_path": None,
            "page_title": page_title,
            "captured_at": captured_at,
            "error": str(e),
        }

    return {
        "screenshot_path": str(screenshot_path),
        "video_path": str(video_path) if video_path else None,
        "page_title": page_title,
        "captured_at": captured_at,
    }


async def take_screenshot(page, output_path: Path):
    """Full-page screenshot at 1920x1080."""
    await page.screenshot(path=str(output_path), full_page=True)


async def record_video(p, pages_url: str, output_dir: Path, project_name: str, duration: int = 30):
    """
    Record a video of the page using Playwright's built-in video recording.
    Returns the path to the saved .webm file.
    """
    browser = await p.chromium.launch(headless=True)
    try:
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            record_video_dir=str(output_dir),
            record_video_size={"width": 1920, "height": 1080},
        )
        page = await context.new_page()
        await page.goto(pages_url, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(3)

        # Gentle scroll to show the page
        await page.evaluate(
            """
            async () => {
                await new Promise(resolve => {
                    let totalHeight = 0;
                    const distance = 100;
                    const timer = setInterval(() => {
                        window.scrollBy(0, distance);
                        totalHeight += distance;
                        if (totalHeight >= document.body.scrollHeight) {
                            clearInterval(timer);
                            resolve();
                        }
                    }, 200);
                });
            }
        """
        )

        await asyncio.sleep(duration - 5)
        await context.close()  # This finalises the video

        # Find the recorded video file
        video_files = list(output_dir.glob("*.webm"))
        if video_files:
            final_path = output_dir.parent / f"{project_name}_demo.webm"
            video_files[0].rename(final_path)
            return final_path
        return None
    finally:
        await browser.close()
