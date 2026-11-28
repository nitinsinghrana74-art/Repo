"""Adzuna - job search API covering Canada. Method: official REST API (free key)."""
import os

from scraper.sources._http import get_json
from scraper.normalise import job

API = "https://api.adzuna.com/v1/api/jobs/{country}/search/1"


def fetch(cfg: dict) -> list[dict]:
    app_id, app_key = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        print("  [Adzuna] skipped - ADZUNA_APP_ID / ADZUNA_APP_KEY not set")
        return []
    s = cfg["search"]
    out = []
    for q in s["queries"]:
        data = get_json(API.format(country=s.get("country", "ca")), {
            "app_id": app_id, "app_key": app_key, "what_phrase": q, "where": s.get("where", ""),
            "max_days_old": s.get("max_days_old", 3), "results_per_page": s.get("results_per_query", 50),
            "content-type": "application/json",
        })
        for r in (data or {}).get("results", []):
            out.append(job(
                title=r.get("title"), company=(r.get("company") or {}).get("display_name"),
                location=(r.get("location") or {}).get("display_name"), url=r.get("redirect_url"),
                posted=r.get("created"), source="Adzuna", description=r.get("description"),
                salary=_salary(r),
            ))
        print(f"  [Adzuna] '{q}': {len((data or {}).get('results', []))}")
    return out


def _salary(r: dict) -> str:
    lo, hi = r.get("salary_min"), r.get("salary_max")
    if lo and hi:
        return f"${lo:,.0f}-${hi:,.0f}" + (" (estimate)" if r.get("salary_is_predicted") == "1" else "")
    return ""
