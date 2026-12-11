"""Fallback fetchers, used when a plain HTTP request does not return the page."""

import base64
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings
from pydantic import BaseModel

logger = logging.getLogger(__name__)

DEMO_SITES_DIR = Path(__file__).resolve().parent / "demo_sites"


class ScrapingResult(BaseModel):
    html: str = ""
    status: int = 0


class ScrapingProvider(ABC):
    name: str

    @abstractmethod
    def fetch(self, url: str, *, user_agent: str) -> ScrapingResult:
        """Return the HTML of the page, or an empty result when it failed."""


class ZyteScrapingProvider(ScrapingProvider):
    """Zyte API: a paid service that fetches pages through its own network and browsers."""

    name = "zyte"

    # Below this size the plain HTML is probably an empty shell that needs JavaScript.
    RENDER_THRESHOLD = 800

    def __init__(self, api_key: str):
        from zyte_api import ZyteAPI

        self.api = ZyteAPI(api_key=api_key)

    def fetch(self, url: str, *, user_agent: str) -> ScrapingResult:
        from zyte_api import RequestError

        try:
            # The plain HTML is faster and cheaper than a browser render, so try it first.
            response = self.api.get({"url": url, "httpResponseBody": True})
            status = response.get("statusCode", 0)
            try:
                html = base64.b64decode(response.get("httpResponseBody", "")).decode(
                    "utf-8"
                )
            except UnicodeDecodeError:
                html = ""

            if (
                status == 200
                and len(html) >= self.RENDER_THRESHOLD
                and not _needs_javascript(html)
            ):
                return ScrapingResult(html=html, status=status)

            response = self.api.get({"url": url, "browserHtml": True})
            return ScrapingResult(
                html=response.get("browserHtml", ""),
                status=response.get("statusCode", 0),
            )
        except RequestError as exc:
            logger.warning("Zyte could not fetch %s: %s", url, exc)
            return ScrapingResult()


class PlaywrightScrapingProvider(ScrapingProvider):
    """A local headless browser. Free, but slower and needs `playwright install`."""

    name = "playwright"

    def fetch(self, url: str, *, user_agent: str) -> ScrapingResult:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_context(user_agent=user_agent).new_page()
                response = page.goto(url, wait_until="domcontentloaded", timeout=15000)
                try:
                    page.wait_for_load_state("networkidle", timeout=10000)
                except Exception:
                    pass  # some sites keep loading forever; use what is there
                return ScrapingResult(
                    html=page.content(), status=response.status if response else 0
                )
            except Exception as exc:
                logger.warning("Playwright could not fetch %s: %s", url, exc)
                return ScrapingResult()
            finally:
                browser.close()


class DemoScrapingProvider(ScrapingProvider):
    """Serves the fictional websites in demo_sites/ for hosts ending in ".example".

    https://inkwell-tattoo.example/ reads demo_sites/inkwell-tattoo.example/index.html
    and https://inkwell-tattoo.example/team/ reads .../team.html.
    """

    name = "demo"

    def __init__(self, sites_dir: Path = DEMO_SITES_DIR):
        self.sites_dir = sites_dir

    def fetch(self, url: str, *, user_agent: str) -> ScrapingResult:
        parsed = urlparse(url)
        page = parsed.path.strip("/") or "index"
        file = self.sites_dir / (parsed.hostname or "") / f"{page}.html"
        if not file.resolve().is_relative_to(self.sites_dir) or not file.is_file():
            return ScrapingResult(status=404)
        return ScrapingResult(html=file.read_text(), status=200)


def _needs_javascript(html: str) -> bool:
    return "enable JavaScript" in html or "<noscript>" in html


def get_scraping_provider() -> ScrapingProvider | None:
    """Build the fallback named in settings.SCRAPING_PROVIDER, or None for "none"."""
    name = settings.SCRAPING_PROVIDER
    if name == "none":
        return None
    if name == "demo":
        return DemoScrapingProvider()
    if name == "playwright":
        return PlaywrightScrapingProvider()
    if name == "zyte":
        if not settings.ZYTE_API_KEY:
            raise RuntimeError("SCRAPING_PROVIDER=zyte needs ZYTE_API_KEY.")
        return ZyteScrapingProvider(api_key=settings.ZYTE_API_KEY)
    raise RuntimeError(
        f"Unknown SCRAPING_PROVIDER '{name}'. Use 'none', 'zyte', 'playwright' or 'demo'."
    )
