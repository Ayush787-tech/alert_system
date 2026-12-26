import html
import re
from urllib.parse import urlparse, parse_qs
import feedparser


def _clean_text(raw: str) -> str:
    return re.sub(r"<[^>]+>", "", html.unescape(raw or "")).strip()


def _unwrap_google_url(url: str) -> str:
    parsed = urlparse(url)
    if "google.com" in parsed.netloc and parsed.path == "/url":
        real = parse_qs(parsed.query).get("url")
        if real:
            return real[0]
    return url


def _guess_company(url: str) -> str:
    parsed = urlparse(url)
    path_parts = [p for p in parsed.path.split("/") if p]
    host = parsed.netloc.replace("www.", "")
    if any(ats in host for ats in ("greenhouse.io", "lever.co", "ashbyhq.com", "workable.com")):
        if path_parts:
            return path_parts[0].replace("-", " ").title()
    return host.split(".")[0].title()


def fetch_rss_feeds(feed_urls: list[str]) -> list[dict]:
    jobs = []
    for feed_url in feed_urls:
        if not feed_url or "PASTE_YOUR" in feed_url:
            continue
        try:
            parsed = feedparser.parse(feed_url)
            for entry in parsed.entries:
                real_url = _unwrap_google_url(entry.get("link", ""))
                title = _clean_text(entry.get("title", ""))
                summary = _clean_text(entry.get("summary", ""))
                jobs.append({
                    "title": title,
                    "company": _guess_company(real_url),
                    "location": "India / Remote (via Alert)",
                    "url": real_url,
                    "description": f"{title} {summary}",
                    "source": "Google Alert",
                })
        except Exception as e:
            print(f"[RSS] skipped {feed_url}: {e}")
    return jobs
