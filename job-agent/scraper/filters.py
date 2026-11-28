"""Fast rule-based filtering and a no-AI fallback score."""
import re


def keep(j: dict, cfg: dict) -> bool:
    f = cfg.get("filters", {}) or {}
    title = j["title"].lower()
    if not j["url"] or not title:
        return False
    if any(re.search(rf"\b{re.escape(b.lower())}\b", title) for b in f.get("blocked_keywords", [])):
        return False
    locs = [l.lower() for l in f.get("locations_any", [])]
    if locs and not any(l in j["location"].lower() for l in locs):
        return False
    return True


def keyword_score(j: dict, cfg: dict, skills: list[str]) -> int:
    """0-100 score from title match + skills mentioned. Used when no AI key is set."""
    title = j["title"].lower()
    text = f"{title} {j.get('_description', '').lower()}"
    queries = [q.lower() for q in cfg["search"]["queries"]]
    title_hit = 45 if any(q in title for q in queries) else (25 if "analyst" in title else 0)
    hits = sum(1 for s in skills if re.search(rf"\b{re.escape(s.lower())}\b", text))
    return min(100, title_hit + 8 * hits)
