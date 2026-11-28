"""One schema for every source. All fields are untrusted text from third-party sites."""
import html
import re
from datetime import datetime, timezone

from bs4 import BeautifulSoup

FIELDS = ["date_found", "status", "ai_score", "title", "company", "location", "salary", "posted",
          "source", "url", "ai_summary", "ai_notes"]


def clean(text, limit: int = 300) -> str:
    """Strip HTML and control characters; collapse whitespace; cap length."""
    if text is None:
        return ""
    s = str(text)
    if "<" in s or "&lt;" in s:
        s = BeautifulSoup(html.unescape(s), "lxml").get_text(" ")
    s = re.sub(r"[\x00-\x1f\x7f]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def _posted(v) -> str:
    if isinstance(v, (int, float)):  # Lever: epoch milliseconds
        return datetime.fromtimestamp(v / 1000, timezone.utc).date().isoformat()
    return clean(v, 25)[:10]


def job(title, company, location, url, posted, source, description="", salary="") -> dict:
    return {
        "date_found": datetime.now(timezone.utc).date().isoformat(),
        "status": "New",
        "ai_score": "",
        "title": clean(title, 150),
        "company": clean(company, 100),
        "location": clean(location, 100),
        "salary": clean(salary, 60),
        "posted": _posted(posted),
        "source": source,
        "url": clean(url, 500) if str(url or "").startswith("https://") else "",
        "ai_summary": "",
        "ai_notes": "",
        "_description": clean(description, 1500),   # used for scoring, never stored
    }
