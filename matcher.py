import hashlib
import re
from urllib.parse import urlparse


def _has_keyword(text: str, keyword: str) -> bool:
    pattern = rf"(?<!\w){re.escape(keyword.lower())}(?!\w)"
    return re.search(pattern, text) is not None


def make_job_id(job: dict) -> str:
    parsed = urlparse(job.get("url", ""))
    clean_url = f"{parsed.netloc}{parsed.path}".lower().rstrip("/")
    raw = clean_url if clean_url else f"{job.get('company', '')}|{job.get('title', '')}".lower()
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def evaluate_job(job: dict, config: dict) -> dict | None:
    title = (job.get("title") or "").lower()
    desc = (job.get("description") or "").lower()
    loc = (job.get("location") or "").lower()
    full_text = f"{title} {desc}"

    if not title or not job.get("url"):
        return None

    # 1. Exclude non-backend / senior noise in title
    if any(_has_keyword(title, kw) for kw in config["exclude_title_keywords"]):
        return None

    # 2. Must be an internship/trainee role (check title first; RSS titles can be noisy so fallback to full_text only for RSS)
    is_intern = any(_has_keyword(title, kw) for kw in config["level_keywords"])
    if not is_intern and job.get("source") == "Google Alert":
        is_intern = any(_has_keyword(full_text, kw) for kw in config["level_keywords"])
    if not is_intern:
        return None

    # 3. Exclude geo-locked remote roles (e.g. US Only)
    if any(bad_loc in loc for bad_loc in config["exclude_locations"]):
        return None

    # 4. Must match India or Remote
    loc_check_text = loc if job.get("source") != "Google Alert" else f"{loc} {full_text}"
    if not any(_has_keyword(loc_check_text, allowed) for allowed in config["locations"]):
        return None

    # 5. Match Stack & Role
    matched_core = [kw for kw in config["core_stack"] if _has_keyword(full_text, kw)]
    matched_extra = [kw for kw in config["extra_stack"] if _has_keyword(full_text, kw)]
    is_role_match = any(_has_keyword(title, kw) for kw in config["role_keywords"])

    if not is_role_match and not matched_core:
        return None

    # Normalize display tags (deduplicate node/nodejs/node.js and cpp/c++)
    display_tags = []
    seen_norm = set()
    for tag in matched_core + matched_extra:
        norm = "C++" if tag in ("c++", "cpp") else "Node.js" if tag.startswith("node") else tag.title()
        if norm not in seen_norm:
            seen_norm.add(norm)
            display_tags.append(norm)

    is_high_match = (len(matched_core) >= 2) or ("backend" in title and len(matched_core) >= 1)

    return {
        "id": make_job_id(job),
        "title": job["title"],
        "company": job["company"],
        "location": job["location"] or "India / Remote",
        "url": job["url"],
        "source": job["source"],
        "matched_stack": display_tags[:6],
        "core_hits": len(matched_core),
        "high_match": is_high_match,
    }
