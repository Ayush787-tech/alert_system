import html
import json
import os
import time
from datetime import datetime, timezone, timedelta
import requests

IST = timezone(timedelta(hours=5, minutes=30))


def _tg_send(text: str, reply_markup: dict | None = None) -> bool:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup

    resp = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json=payload,
        timeout=15,
    )
    if resp.status_code != 200:
        print(f"[Telegram Error] {resp.status_code}: {resp.text}")
        return False
    return True


def send_instant_alert(job: dict) -> None:
    badge = "🔥 <b>HIGH MATCH — Backend Intern</b>" if job["high_match"] else "🆕 <b>New Intern Opening</b>"
    stack_line = (
        f"🛠 <b>Stack:</b> {html.escape(' • '.join(job['matched_stack']))}\n"
        if job["matched_stack"]
        else ""
    )
    msg = (
        f"{badge}\n\n"
        f"<b>{html.escape(job['title'])}</b>\n"
        f"🏢 {html.escape(job['company'])}\n"
        f"📍 {html.escape(job['location'])}\n"
        f"{stack_line}"
        f"📡 <i>Source: {html.escape(job['source'])}</i>"
    )
    keyboard = {
        "inline_keyboard": [[{"text": "Apply Now ↗", "url": job["url"]}]]
    }
    _tg_send(msg, reply_markup=keyboard)
    time.sleep(0.5)


def send_bootstrap_notice(total_seen: int, sample_jobs: list[dict]) -> None:
    lines = [
        f"✅ <b>Job Alert Bot Active!</b>",
        f"Tracked <b>{total_seen}</b> existing openings (spam rokne ke liye purani jobs skip ki hain).",
        "Ab se koi bhi nayi matching Backend Intern opening aate hi turant alert aayega.\n",
    ]
    if sample_jobs:
        lines.append("<b>Latest active matches (sample):</b>")
        for idx, j in enumerate(sample_jobs[:5], 1):
            lines.append(
                f"{idx}. <a href=\"{html.escape(j['url'])}\">{html.escape(j['title'])}</a> — {html.escape(j['company'])}"
            )
    _tg_send("\n".join(lines))


def _ensure_telegraph_token(state: dict) -> str:
    if state.get("telegraph_token"):
        return state["telegraph_token"]
    resp = requests.post(
        "https://api.telegra.ph/createAccount",
        data={"short_name": "InternBot", "author_name": "Backend Intern Digest"},
        timeout=15,
    ).json()
    token = resp["result"]["access_token"]
    state["telegraph_token"] = token
    return token


def _publish_telegraph_page(jobs: list[dict], date_str: str, state: dict) -> str | None:
    try:
        token = _ensure_telegraph_token(state)
        high = [j for j in jobs if j["high_match"]]
        others = [j for j in jobs if not j["high_match"]]

        nodes = [
            {"tag": "p", "children": [f"Total {len(jobs)} Backend / SWE Intern openings found today ({date_str})."]}
        ]

        def add_section(heading: str, items: list[dict]):
            if not items:
                return
            nodes.append({"tag": "h3", "children": [heading]})
            for j in items:
                stack = f" | Stack: {', '.join(j['matched_stack'])}" if j["matched_stack"] else ""
                nodes.append({
                    "tag": "p",
                    "children": [
                        {"tag": "b", "children": [f"{j['company']} — {j['title']}"]},
                        {"tag": "br"},
                        f"📍 {j['location']}{stack} ",
                        {"tag": "a", "attrs": {"href": j["url"]}, "children": ["[Apply Now →]"]},
                    ],
                })

        add_section("🔥 High Match (Core Stack)", high)
        add_section("📌 Other Backend / SWE Internships", others)

        resp = requests.post(
            "https://api.telegra.ph/createPage",
            data={
                "access_token": token,
                "title": f"Backend Intern Openings — {date_str}",
                "author_name": "Job Alert Bot",
                "content": json.dumps(nodes),
            },
            timeout=15,
        ).json()
        return resp["result"]["url"]
    except Exception as e:
        print(f"[Telegraph Error] {e}")
        return None


def send_daily_summary(jobs: list[dict], state: dict) -> None:
    date_str = datetime.now(IST).strftime("%d %b %Y")
    if not jobs:
        _tg_send(f"📋 <b>Daily Summary ({date_str})</b>\nAaj koi nayi matching Backend Intern opening nahi mili. Bot active hai ✅")
        return

    jobs.sort(key=lambda x: (x["high_match"], x["core_hits"]), reverse=True)

    # 5 ya kam jobs -> direct single Telegram message
    if len(jobs) <= 5:
        lines = [f"📋 <b>Daily Backend Intern Summary ({date_str})</b>\n"]
        for i, j in enumerate(jobs, 1):
            star = "🔥 " if j["high_match"] else ""
            stack = f" ({', '.join(j['matched_stack'][:3])})" if j["matched_stack"] else ""
            lines.append(
                f"{i}. {star}<b>{html.escape(j['company'])}</b> — "
                f"<a href=\"{html.escape(j['url'])}\">{html.escape(j['title'])}</a>{html.escape(stack)}\n"
                f"   📍 {html.escape(j['location'])}"
            )
        _tg_send("\n".join(lines))
        return

    # 5 se zyada jobs -> clean single-page Telegraph link
    page_url = _publish_telegraph_page(jobs, date_str, state)
    high_count = sum(1 for j in jobs if j["high_match"])

    if page_url:
        msg = (
            f"📋 <b>Daily Backend Intern Summary ({date_str})</b>\n\n"
            f"• Total Openings: <b>{len(jobs)}</b>\n"
            f"• 🔥 High Match (Core Stack): <b>{high_count}</b>\n\n"
            f"Saari openings + direct apply links ek hi clean page par ready hain:"
        )
        keyboard = {"inline_keyboard": [[{"text": "Open Single-Page Summary 📄", "url": page_url}]]}
        _tg_send(msg, reply_markup=keyboard)
    else:
        # Fallback agar Telegraph fail ho
        lines = [f"📋 <b>Daily Summary ({date_str}) — Top 15</b>\n"]
        for i, j in enumerate(jobs[:15], 1):
            lines.append(f"{i}. <b>{html.escape(j['company'])}</b> — <a href=\"{html.escape(j['url'])}\">{html.escape(j['title'])}</a>")
        _tg_send("\n".join(lines))
