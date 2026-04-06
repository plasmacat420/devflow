"""LinkedIn automation — unofficial API with Selenium fallback."""

import time
from pathlib import Path

from loguru import logger


async def post_to_linkedin(
    post_text: str,
    image_path: str | None,
    credentials: dict,
) -> dict:
    """
    Attempt to post to LinkedIn.
    Strategy 1: linkedin-api (unofficial Python library)
    Strategy 2: Selenium automation fallback
    """
    result = await _try_api_post(post_text, image_path, credentials)
    if result["success"]:
        return result

    logger.warning("linkedin-api failed, trying Selenium fallback")
    return await _try_selenium_post(post_text, image_path, credentials)


async def _try_api_post(post_text: str, image_path: str | None, credentials: dict) -> dict:
    """Attempt post via linkedin-api unofficial library."""
    try:
        from linkedin_api import Linkedin  # type: ignore

        api = Linkedin(credentials["email"], credentials["password"])
        full_text = post_text

        api.post(full_text)
        logger.info("LinkedIn post published via API")
        return {"success": True, "method": "api", "post_url": None, "error": None}
    except ImportError:
        return {
            "success": False,
            "method": "api",
            "post_url": None,
            "error": "linkedin-api not installed",
        }
    except Exception as e:
        logger.warning(f"linkedin-api failed: {e}")
        return {"success": False, "method": "api", "post_url": None, "error": str(e)}


async def _try_selenium_post(
    post_text: str, image_path: str | None, credentials: dict
) -> dict:
    """Selenium fallback — automates LinkedIn web UI."""
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.support.ui import WebDriverWait
        from webdriver_manager.chrome import ChromeDriverManager

        options = Options()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])

        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        wait = WebDriverWait(driver, 20)

        try:
            # Login
            driver.get("https://www.linkedin.com/login")
            wait.until(EC.presence_of_element_located((By.ID, "username"))).send_keys(
                credentials["email"]
            )
            driver.find_element(By.ID, "password").send_keys(credentials["password"])
            driver.find_element(By.CSS_SELECTOR, "[data-litms-control-urn='login-submit']").click()

            time.sleep(3)

            # Navigate to feed and click "Start a post"
            driver.get("https://www.linkedin.com/feed/")
            start_post = wait.until(
                EC.element_to_be_clickable(
                    (By.CSS_SELECTOR, "[data-control-name='share.sharebox_click']")
                )
            )
            start_post.click()
            time.sleep(2)

            # Type post text
            editor = wait.until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, ".ql-editor, [data-placeholder]")
                )
            )
            editor.click()
            editor.send_keys(post_text)
            time.sleep(1)

            # Upload image if provided
            if image_path and Path(image_path).exists():
                try:
                    image_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
                    image_input.send_keys(str(Path(image_path).resolve()))
                    time.sleep(3)
                except Exception:
                    logger.warning("Could not attach image to LinkedIn post")

            # Click Post button
            post_btn = wait.until(
                EC.element_to_be_clickable(
                    (By.CSS_SELECTOR, "[data-control-name='share.post']")
                )
            )
            post_btn.click()
            time.sleep(3)

            logger.info("LinkedIn post published via Selenium")
            return {
                "success": True,
                "method": "selenium",
                "post_url": None,
                "error": None,
            }

        finally:
            driver.quit()

    except Exception as e:
        logger.error(f"Selenium LinkedIn post failed: {e}")
        return {"success": False, "method": "selenium", "post_url": None, "error": str(e)}
