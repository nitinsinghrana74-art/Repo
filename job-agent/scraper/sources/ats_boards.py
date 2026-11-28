"""Company job boards via their official public APIs: Greenhouse, Lever, Ashby."""
from scraper.sources._http import get_json
from scraper.normalise import job


def fetch(cfg: dict) -> list[dict]:
    c = cfg.get("companies", {}) or {}
    keep = [k.lower() for k in c.get("title_must_contain_any", [])]
    out = []
    for board in c.get("greenhouse") or []:
        data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", {"content": "true"})
        for r in (data or {}).get("jobs", []):
            out.append(job(title=r.get("title"), company=board, location=(r.get("location") or {}).get("name"),
                           url=r.get("absolute_url"), posted=r.get("updated_at"), source="Greenhouse",
                           description=r.get("content")))
    for board in c.get("lever") or []:
        data = get_json(f"https://api.lever.co/v0/postings/{board}", {"mode": "json"})
        for r in data or []:
            out.append(job(title=r.get("text"), company=board, location=(r.get("categories") or {}).get("location"),
                           url=r.get("hostedUrl"), posted=r.get("createdAt"), source="Lever",
                           description=r.get("descriptionPlain")))
    for board in c.get("ashby") or []:
        data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
        for r in (data or {}).get("jobs", []):
            out.append(job(title=r.get("title"), company=board, location=r.get("location"),
                           url=r.get("jobUrl"), posted=r.get("publishedAt"), source="Ashby",
                           description=r.get("descriptionPlain")))
    if keep:
        out = [j for j in out if any(k in j["title"].lower() for k in keep)]
    if any(c.get(k) for k in ("greenhouse", "lever", "ashby")):
        print(f"  [Company boards] {len(out)} matching titles")
    return out
