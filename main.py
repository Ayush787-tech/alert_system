import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fetchers.ats import fetch_all_ats
from fetchers.rss import fetch_rss_feeds
from fetchers.remote_apis import fetch_remote_apis
from matcher import evaluate_job
from notifier import send_instant_alert, send_daily_summary, send_bootstrap_notice

CONFIG_PATH = Path("config.json")
STATE_PATH = Path("seen_jobs.json")
RETENTION_DAYS = 60


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: dict) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def prune_old_ids(seen_ids: dict) -> dict:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)).strftime("%Y-%m-%d")
    return {k: v for k, v in seen_ids.items() if v >= cutoff}


def run_instant(config: dict, state: dict) -> None:
    raw_jobs = []
    raw_jobs.extend(fetch_all_ats(config.get("ats_boards", {})))
    raw_jobs.extend(fetch_rss_feeds(config.get("rss_feeds", [])))
    raw_jobs.extend(fetch_remote_apis())

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    seen_ids = prune_old_ids(state.get("seen_ids", {}))
    today_jobs = state.get("today_jobs", [])
    today_job_ids = {j["id"] for j in today_jobs}

    new_matches = []
    for raw in raw_jobs:
        matched = evaluate_job(raw, config)
        if not matched:
            continue
        if matched["id"] in seen_ids:
            continue
        seen_ids[matched["id"]] = today_str
        new_matches.append(matched)

    # First run protection: purani listings ek saath spam na hon
    if not state.get("initialized", False):
        new_matches.sort(key=lambda x: (x["high_match"], x["core_hits"]), reverse=True)
        send_bootstrap_notice(len(new_matches), new_matches[:5])
        state["initialized"] = True
        state["seen_ids"] = seen_ids
        save_json(STATE_PATH, state)
        print(f"Bootstrapped with {len(new_matches)} existing jobs.")
        return

    new_matches.sort(key=lambda x: (x["high_match"], x["core_hits"]), reverse=True)
    for job in new_matches:
        send_instant_alert(job)
        if job["id"] not in today_job_ids:
            today_jobs.append(job)
            today_job_ids.add(job["id"])

    state["seen_ids"] = seen_ids
    state["today_jobs"] = today_jobs
    save_json(STATE_PATH, state)
    print(f"Checked {len(raw_jobs)} jobs. Sent {len(new_matches)} new instant alerts.")


def run_summary(state: dict) -> None:
    today_jobs = state.get("today_jobs", [])
    send_daily_summary(today_jobs, state)
    state["today_jobs"] = []
    save_json(STATE_PATH, state)
    print(f"Daily summary sent for {len(today_jobs)} jobs.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["instant", "summary"], required=True)
    args = parser.parse_args()

    config = load_json(CONFIG_PATH)
    state = load_json(STATE_PATH)

    if args.mode == "instant":
        run_instant(config, state)
    else:
        run_summary(state)


if __name__ == "__main__":
    main()
