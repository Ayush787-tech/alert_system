import html
import re
import requests

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "BackendInternBot/1.0"})
TIMEOUT = 10


def _strip_html(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    return re.sub(r"<[^>]+>", " ", text)


def fetch_greenhouse(boards: list[str]) -> list[dict]:
    jobs = []
    for slug in boards:
        url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
        try:
            resp = SESSION.get(url, timeout=TIMEOUT)
            if resp.status_code != 200:
                continue
            for item in resp.json().get("jobs", []):
                jobs.append({
                    "title": item.get("title", "").strip(),
                    "company": slug.replace("-", " ").title(),
                    "location": (item.get("location") or {}).get("name", ""),
                    "url": item.get("absolute_url", ""),
                    "description": _strip_html(item.get("content", "")),
                    "source": "Greenhouse",
                })
        except Exception as e:
            print(f"[Greenhouse:{slug}] skipped: {e}")
    return jobs


def fetch_lever(boards: list[str]) -> list[dict]:
    jobs = []
    for slug in boards:
        url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
        try:
            resp = SESSION.get(url, timeout=TIMEOUT)
            if resp.status_code != 200:
                continue
            for item in resp.json():
                categories = item.get("categories") or {}
                desc = " ".join([
                    item.get("descriptionPlain", ""),
                    item.get("additionalPlain", ""),
                    " ".join(x.get("content", "") for x in item.get("lists", [])),
                ])
                jobs.append({
                    "title": item.get("text", "").strip(),
                    "company": slug.replace("-", " ").title(),
                    "location": categories.get("location", "") or item.get("workplaceType", ""),
                    "url": item.get("hostedUrl", ""),
                    "description": _strip_html(desc),
                    "source": "Lever",
                })
        except Exception as e:
            print(f"[Lever:{slug}] skipped: {e}")
    return jobs


def fetch_ashby(boards: list[str]) -> list[dict]:
    jobs = []
    for slug in boards:
        url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
        try:
            resp = SESSION.get(url, timeout=TIMEOUT)
            if resp.status_code != 200:
                continue
            for item in resp.json().get("jobs", []):
                loc = item.get("location", "")
                if item.get("isRemote"):
                    loc = f"{loc} (Remote)".strip()
                jobs.append({
                    "title": item.get("title", "").strip(),
                    "company": slug.replace("-", " ").title(),
                    "location": loc,
                    "url": item.get("jobUrl", ""),
                    "description": _strip_html(item.get("descriptionPlain") or item.get("descriptionHtml", "")),
                    "source": "Ashby",
                })
        except Exception as e:
            print(f"[Ashby:{slug}] skipped: {e}")
    return jobs


def fetch_all_ats(ats_config: dict) -> list[dict]:
    jobs = []
    jobs.extend(fetch_greenhouse(ats_config.get("greenhouse", [])))
    jobs.extend(fetch_lever(ats_config.get("lever", [])))
    jobs.extend(fetch_ashby(ats_config.get("ashby", [])))
    return jobs
