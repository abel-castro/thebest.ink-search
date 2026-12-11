import logging
from dataclasses import dataclass
from urllib.parse import urlparse, urlunparse
from urllib.robotparser import RobotFileParser

import httpx
from django.conf import settings

from scraping.providers import ScrapingProvider, get_scraping_provider

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 15


@dataclass
class FetchResult:
    html: str | None
    fetched_with: str
    error: str | None = None


class PageFetcher:
    """Fetch a page with a plain HTTP request first, then with the fallback provider.

    Most small business websites answer a plain request. The fallback costs
    money (Zyte) or time (a browser), so it only runs when the plain request
    fails or is refused.
    """

    def __init__(
        self,
        fallback: ScrapingProvider | None,
        user_agent: str,
        respect_robots_txt: bool = True,
        http: httpx.Client | None = None,
    ):
        self.fallback = fallback
        self.user_agent = user_agent
        self.respect_robots_txt = respect_robots_txt
        self.http = http or httpx.Client(
            follow_redirects=True,
            timeout=TIMEOUT_SECONDS,
            headers={"User-Agent": user_agent},
        )
        self._robots: dict[str, RobotFileParser | None] = {}

    def fetch(self, url: str) -> FetchResult:
        if self.respect_robots_txt and not self.allowed_by_robots_txt(url):
            return FetchResult(
                html=None, fetched_with="none", error="disallowed_by_robots_txt"
            )

        try:
            response = self.http.get(url)
            if response.status_code == 200:
                return FetchResult(html=response.text, fetched_with="httpx")
            failure = f"status_{response.status_code}"
        except httpx.HTTPError as exc:
            failure = f"http_error:{exc.__class__.__name__}"

        logger.info(
            "Plain request for %s failed (%s), trying the fallback.", url, failure
        )
        if self.fallback is None:
            return FetchResult(html=None, fetched_with="httpx", error=failure)

        result = self.fallback.fetch(url, user_agent=self.user_agent)
        if result.html:
            return FetchResult(html=result.html, fetched_with=self.fallback.name)
        return FetchResult(
            html=None,
            fetched_with=self.fallback.name,
            error=f"status_{result.status}" if result.status else failure,
        )

    def allowed_by_robots_txt(self, url: str) -> bool:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots:
            self._robots[origin] = self._load_robots_txt(origin)
        robots = self._robots[origin]
        # A site without a readable robots.txt allows everything.
        return robots is None or robots.can_fetch(self.user_agent, url)

    def _load_robots_txt(self, origin: str) -> RobotFileParser | None:
        robots_url = urlunparse(urlparse(origin)._replace(path="/robots.txt"))
        try:
            response = self.http.get(robots_url)
        except httpx.HTTPError:
            return None
        if response.status_code != 200:
            return None
        parser = RobotFileParser()
        parser.parse(response.text.splitlines())
        return parser


def get_page_fetcher() -> PageFetcher:
    return PageFetcher(
        fallback=get_scraping_provider(),
        user_agent=settings.SCRAPER_USER_AGENT,
        respect_robots_txt=settings.RESPECT_ROBOTS_TXT,
    )
