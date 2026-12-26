import html
import re
import requests

TIMEOUT = 10


def _strip_html(raw: str) -> str:
    return re.sub(r"<[^>]+>", " ", html.unescape(raw or ""))


def fetch_remote_apis() -> list[dict]:
    jobs = []

    # 1. Remotive (Software Dev)
    try:
        resp = requests.get(
            "https://remotive.com/api/remote-jobs?category=software-dev",
            timeout=TIMEOUT,
        )
        if resp.status_code == 200:
            for item in resp.json().get("jobs", []):
                jobs.append({
                    "title": item.get("title", "").strip(),
                    "company": item.get("company_name", "").strip(),
                    "location": item.get("candidate_required_location", "Remote"),
                    "url": item.get("url", ""),
                    "description": _strip_html(item.get("description", "")),
                    "source": "Remotive",
                })
    except Exception as e:
        print(f"[Remotive] skipped: {e}")

    # 2. Himalayas (Startup Remote Jobs)
    try:
        resp = requests.get(
            "https://himalayas.app/jobs/api?limit=50",
            timeout=TIMEOUT,
        )
        if resp.status_code == 200:
            for item in resp.json().get("jobs", []):
                locs = item.get("locationRestrictions") or ["Worldwide Remote"]
                jobs.append({
                    "title": item.get("title", "").strip(),
                    "company": item.get("companyName", "").strip(),
                    "location": ", ".join(locs),
                    "url": item.get("applicationLink") or item.get("guid", ""),
                    "description": _strip_html(item.get("description", "")),
                    "source": "Himalayas",
                })
    except Exception as e:
        print(f"[Himalayas] skipped: {e}")

    return jobs
