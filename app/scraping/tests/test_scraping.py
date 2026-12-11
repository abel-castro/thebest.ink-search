import httpx

from scraping.fetch import PageFetcher
from scraping.links import find_team_page_url
from scraping.providers import DemoScrapingProvider, ScrapingProvider, ScrapingResult
from scraping.text import (
    contains_any_keyword,
    has_bot_protection,
    html_to_text,
    is_social_media_url,
)

PATTERNS = (r"artists?", r"team")


def test_find_team_page_url_resolves_relative_links():
    html = '<a href="/">Home</a><a href="/our-artists/">Meet them</a>'
    assert find_team_page_url(html, "https://studio.test/", PATTERNS) == (
        "https://studio.test/our-artists/"
    )


def test_find_team_page_url_matches_link_text():
    html = '<a href="/page-7">Our <b>Team</b></a>'
    assert (
        find_team_page_url(html, "https://studio.test", PATTERNS)
        == "https://studio.test/page-7"
    )


def test_find_team_page_url_ignores_other_sites_and_mail_links():
    html = (
        '<a href="mailto:team@studio.test">Mail the team</a>'
        '<a href="https://instagram.com/artists">Instagram artists</a>'
    )
    assert find_team_page_url(html, "https://studio.test/", PATTERNS) is None


def test_find_team_page_url_handles_empty_html():
    assert find_team_page_url("", "https://studio.test/", PATTERNS) is None


def test_html_to_text_drops_empty_lines_and_images():
    text = html_to_text("<h1>Title</h1><p></p><img src='x.png'><p>Body</p>")
    assert text == "# Title\nBody"


def test_text_checks():
    assert has_bot_protection("Please wait. Verifying you are human.")
    assert not has_bot_protection("A tattoo studio")
    assert contains_any_keyword("TÄTOWIERUNG in Wien", ("tätowierung",))
    assert not contains_any_keyword("Piercing studio", ("tattoo",))
    assert is_social_media_url("https://www.instagram.com/studio")
    assert is_social_media_url("facebook.com/studio")
    assert not is_social_media_url("https://studio.test")


class RecordingFallback(ScrapingProvider):
    name = "recording"

    def __init__(self, html="<p>from fallback</p>"):
        self.html = html
        self.urls = []

    def fetch(self, url, *, user_agent):
        self.urls.append(url)
        return ScrapingResult(html=self.html, status=200 if self.html else 403)


def client_for(routes: dict[str, httpx.Response]) -> httpx.Client:
    def handler(request):
        return routes.get(str(request.url), httpx.Response(404))

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_fetcher_uses_plain_request_when_it_works():
    fallback = RecordingFallback()
    fetcher = PageFetcher(
        fallback=fallback,
        user_agent="tests",
        http=client_for(
            {"https://studio.test/": httpx.Response(200, text="<p>plain</p>")}
        ),
    )

    result = fetcher.fetch("https://studio.test/")

    assert result.html == "<p>plain</p>"
    assert result.fetched_with == "httpx"
    assert fallback.urls == []


def test_fetcher_uses_fallback_when_plain_request_is_refused():
    fallback = RecordingFallback()
    fetcher = PageFetcher(
        fallback=fallback,
        user_agent="tests",
        http=client_for({"https://studio.test/": httpx.Response(403)}),
    )

    result = fetcher.fetch("https://studio.test/")

    assert result.html == "<p>from fallback</p>"
    assert result.fetched_with == "recording"


def test_fetcher_reports_error_when_everything_fails():
    fetcher = PageFetcher(
        fallback=RecordingFallback(html=""),
        user_agent="tests",
        http=client_for({}),
    )

    result = fetcher.fetch("https://studio.test/")

    assert result.html is None
    assert result.error == "status_403"


def test_fetcher_respects_robots_txt():
    fallback = RecordingFallback()
    fetcher = PageFetcher(
        fallback=fallback,
        user_agent="tests",
        http=client_for(
            {
                "https://studio.test/robots.txt": httpx.Response(
                    200, text="User-agent: *\nDisallow: /"
                )
            }
        ),
    )

    result = fetcher.fetch("https://studio.test/team/")

    assert result.html is None
    assert result.error == "disallowed_by_robots_txt"
    assert fallback.urls == []


def test_demo_provider_serves_demo_sites_only():
    provider = DemoScrapingProvider()

    assert (
        "Inkwell"
        in provider.fetch("https://inkwell-tattoo.example/", user_agent="x").html
    )
    assert (
        "Mara"
        in provider.fetch("https://inkwell-tattoo.example/team/", user_agent="x").html
    )
    assert (
        provider.fetch(
            "https://inkwell-tattoo.example/../../etc/passwd", user_agent="x"
        ).html
        == ""
    )
    assert provider.fetch("https://unknown.example/", user_agent="x").status == 404
