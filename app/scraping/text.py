from urllib.parse import urlparse

import html2text

# Phrases of the pages that bot protection services show instead of the website.
BOT_PROTECTION_PHRASES = (
    "verifying you are human",
    "needs to review the security of your connection",
    "performance & security by cloudflare",
)

SOCIAL_MEDIA_DOMAINS = ("facebook.com", "instagram.com", "tiktok.com", "linktr.ee")


def html_to_text(html: str) -> str:
    """Turn HTML into compact Markdown-like text, which costs fewer tokens than HTML."""
    parser = html2text.HTML2Text()
    parser.ignore_links = False
    parser.ignore_images = True
    parser.body_width = 0
    lines = (line.strip() for line in parser.handle(html).splitlines())
    return "\n".join(line for line in lines if line)


def has_bot_protection(text: str) -> bool:
    lower_text = text.lower()
    return any(phrase in lower_text for phrase in BOT_PROTECTION_PHRASES)


def contains_any_keyword(text: str, keywords: tuple[str, ...]) -> bool:
    normalized = text.casefold()
    return any(keyword.casefold() in normalized for keyword in keywords)


def is_social_media_url(url: str | None) -> bool:
    """True for a profile page on a social network, which is not the business's own website."""
    if not url:
        return False
    if "//" not in url:
        url = f"//{url}"
    host = (urlparse(url).hostname or "").lower()
    return any(
        host == domain or host.endswith(f".{domain}") for domain in SOCIAL_MEDIA_DOMAINS
    )
