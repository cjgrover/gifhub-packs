"""Rules for a pack's optional source credit: sourceTitle and sourceLinks.

    "sourceTitle": "Bluey",
    "sourceLinks": [
      {"platform": "youtube", "url": "https://www.youtube.com/@BlueyOfficialChannel"},
      {"platform": "website", "url": "https://www.bluey.tv/"}
    ]

The same rules live in the app (GIFVaultCore/PackSource.swift) and the submissions Worker
(FeedbackWorker/src/packs.js): up to 5 links, https only, no credentials, ports or bare IP
addresses, and a link for a named platform has to be on that platform's site. Only the standard
library, so build_index.py can import it in CI.
"""
import re
from urllib.parse import urlsplit

MAX_TITLE = 80
MAX_LINKS = 5
MAX_URL = 300
PLATFORMS = {
    "youtube": ("youtube.com", "youtu.be"),
    "instagram": ("instagram.com",),
    "facebook": ("facebook.com", "fb.com", "fb.watch"),
    "tiktok": ("tiktok.com",),
    "x": ("x.com", "twitter.com"),
    "website": None,
}
TITLES = {"youtube": "YouTube", "instagram": "Instagram", "facebook": "Facebook", "tiktok": "TikTok", "x": "X", "website": "Website"}
HOST = re.compile(r"^[a-z0-9.-]+$")


def clean_title(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("sourceTitle must be text")
    title = " ".join(value.split())
    if len(title) > MAX_TITLE:
        raise ValueError(f"sourceTitle can be up to {MAX_TITLE} characters")
    return title


def clean_link(link):
    """Returns {"platform", "url"} or raises ValueError saying what's wrong."""
    if not isinstance(link, dict):
        raise ValueError("each source link needs a platform and a url")
    platform = str(link.get("platform", "")).lower()
    if platform not in PLATFORMS:
        raise ValueError(f"source link platform must be one of {', '.join(PLATFORMS)}")
    url = link.get("url")
    if not isinstance(url, str) or not url.strip():
        raise ValueError("source link needs a url")
    url = url.strip()
    if len(url) > MAX_URL:
        raise ValueError(f"source links can be up to {MAX_URL} characters")
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url):
        raise ValueError(f"{url!r} has spaces or control characters")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        raise ValueError(f"{url!r} isn't a valid web address") from None
    if parts.scheme.lower() != "https":
        raise ValueError(f"{url!r} must start with https://")
    host = (parts.hostname or "").lower()
    if parts.username or parts.password or port is not None:
        raise ValueError(f"{url!r} can't include a login or a port")
    if not HOST.match(host) or "." not in host or host.startswith(".") or host.endswith(".") or not re.search(r"[a-z]", host):
        raise ValueError(f"{url!r} needs a real host name")
    hosts = PLATFORMS[platform]
    if hosts and not any(host == h or host.endswith("." + h) for h in hosts):
        raise ValueError(f"{url!r} isn't a {TITLES[platform]} link; use the right platform or website")
    return {"platform": platform, "url": url}


def clean_source(title, links):
    """Returns (title, links) cleaned, or raises ValueError. Both parts are optional."""
    title = clean_title(title)
    if links is None:
        return title, []
    if not isinstance(links, list):
        raise ValueError("sourceLinks must be a list")
    if len(links) > MAX_LINKS:
        raise ValueError(f"use up to {MAX_LINKS} source links")
    out = []
    for link in links:
        clean = clean_link(link)
        if all(o["url"] != clean["url"] for o in out):
            out.append(clean)
    return title, out


def source_fields(title, links):
    """The keys to write into pack.json, index.json or a manifest; empty when there's no source."""
    title, links = clean_source(title, links)
    return {**({"sourceTitle": title} if title else {}), **({"sourceLinks": links} if links else {})}


def parse_link_arg(text):
    """platform=url, as used by the --source-link options."""
    platform, sep, url = text.partition("=")
    if not sep:
        raise ValueError("use --source-link platform=https://...")
    return clean_link({"platform": platform.strip(), "url": url.strip()})
