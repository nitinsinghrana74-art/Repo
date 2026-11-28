"""Learn from your decisions: the Status column you set in data/jobs.csv."""
POSITIVE = {"applied", "interested", "interview", "saved", "offer"}
NEGATIVE = {"skip", "rejected", "not relevant", "no"}


def preference_prompt(rows: list[dict], max_examples: int = 15) -> str:
    pos = [f"{r['title']} @ {r['company']}" for r in rows if r.get("status", "").lower() in POSITIVE]
    neg = [f"{r['title']} @ {r['company']}" for r in rows if r.get("status", "").lower() in NEGATIVE]
    lines = []
    if pos:
        lines += ["Jobs the candidate chose (positive signal):"] + [f"- {p}" for p in pos[-max_examples:]]
    if neg:
        lines += ["Jobs the candidate skipped (negative signal):"] + [f"- {n}" for n in neg[-max_examples:]]
    if lines:
        lines.append("Use these patterns to adjust scores for similar postings.")
    return "\n".join(lines)
