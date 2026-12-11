import re
from urllib.parse import urljoin, urlparse

from lxml import etree
from lxml import html as lxml_html


def extract_links(html: str) -> list[tuple[str, str]]:
    """Return (href, link text) for every <a href> in the page."""
    if not html or not html.strip():
        return []
    try:
        tree = lxml_html.fromstring(html)
    except (etree.ParserError, etree.XMLSyntaxError):
        return []
    return [
        (link.get("href", ""), "".join(link.xpath(".//text()")).strip())
        for link in tree.xpath("//a[@href]")
    ]


def find_team_page_url(
    html: str, base_url: str, patterns: tuple[str, ...]
) -> str | None:
    """Return the first link on the same site whose text or href matches one of the patterns.

    The home page often shows only the business. The names of the people are
    on a page like "/team" or "/artists", so that page is fetched as well.
    """
    if not patterns:
        return None
    pattern = re.compile("|".join(patterns), re.IGNORECASE)
    base_host = urlparse(base_url).hostname

    for href, text in extract_links(html):
        if href.startswith(("mailto:", "tel:", "#", "javascript:")):
            continue
        url = urljoin(base_url, href)
        if urlparse(url).hostname != base_host:
            continue
        if url.rstrip("/") == base_url.rstrip("/"):
            continue
        if pattern.search(f"{href} {text}"):
            return url
    return None
