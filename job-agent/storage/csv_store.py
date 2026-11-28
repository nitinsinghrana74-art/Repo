"""Tracker in data/jobs.csv (opens in Excel / Google Sheets) plus a Markdown digest of new matches."""
import csv
from pathlib import Path

from scraper.normalise import FIELDS

DATA = Path(__file__).resolve().parent.parent / "data"
CSV = DATA / "jobs.csv"
DIGEST = DATA / "digest.md"


def _safe(v) -> str:
    """Neutralise spreadsheet formulas in scraped text (CSV injection)."""
    s = str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


def load() -> list[dict]:
    if not CSV.exists():
        return []
    with CSV.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def key(j: dict) -> str:
    return j.get("url") or f"{j.get('title')}|{j.get('company')}".lower()


def save(new: list[dict]) -> tuple[list[dict], int]:
    """Append jobs not seen before (by URL, then title+company). Returns (added rows, skipped count)."""
    DATA.mkdir(parents=True, exist_ok=True)
    rows = load()
    seen = {key(r) for r in rows} | {f"{r.get('title')}|{r.get('company')}".lower() for r in rows}
    added = []
    for j in new:
        tc = f"{j['title']}|{j['company']}".lower()
        if key(j) in seen or tc in seen:
            continue
        seen |= {key(j), tc}
        added.append({k: _safe(j.get(k, "")) for k in FIELDS})
    with CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows + added)
    return added, len(new) - len(added)


def write_digest(added: list[dict], top_n: int, run_date: str) -> None:
    def score(r):
        try:
            return int(r["ai_score"])
        except (ValueError, TypeError):
            return -1
    top = sorted(added, key=score, reverse=True)[:top_n]
    lines = [f"# New job matches - {run_date}", "",
             f"{len(added)} new jobs found; top {len(top)} below. Set the **status** column in "
             "`jobs.csv` to Applied / Interested / Skip so future scores learn from you.", "",
             "| Score | Role | Company | Location | Salary | Why |", "|---:|---|---|---|---|---|"]
    for r in top:
        t = r["title"].replace("|", "/")
        lines.append(f"| {r['ai_score'] or '-'} | [{t}]({r['url']}) | {r['company'].replace('|', '/')} | "
                     f"{r['location'].replace('|', '/')} | {r['salary'] or ''} | {r['ai_notes'].replace('|', '/')} |")
    DIGEST.write_text("\n".join(lines) + "\n", encoding="utf-8")
