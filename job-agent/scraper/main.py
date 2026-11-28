"""Collect -> filter -> score -> store. Run: python -m scraper.main  (add --demo for sample data)."""
import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from ai.memory import preference_prompt  # noqa: E402
from scraper.filters import keep, keyword_score  # noqa: E402
from scraper.normalise import job  # noqa: E402
from scraper.sources import adzuna, ats_boards  # noqa: E402
from storage import csv_store  # noqa: E402

SOURCES = [("Adzuna", adzuna.fetch), ("Company boards", ats_boards.fetch)]


def demo_jobs() -> list[dict]:
    raw = json.loads((ROOT / "fixtures" / "sample_jobs.json").read_text())
    return [job(**r) for r in raw]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="use fixtures/sample_jobs.json instead of live sources")
    args = ap.parse_args(argv)
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())

    # 1. collect
    jobs = []
    if args.demo:
        jobs = demo_jobs()
        print(f"  [Demo] {len(jobs)} sample jobs")
    else:
        for name, fetch in SOURCES:
            try:
                jobs += fetch(cfg)
            except Exception as e:  # one broken source must not stop the run
                print(f"  [{name}] FAILED: {e}")

    # 2. filter + de-duplicate within this run, and against the tracker
    seen, fresh = {csv_store.key(r) for r in csv_store.load()}, []
    for j in jobs:
        if keep(j, cfg) and csv_store.key(j) not in seen:
            seen.add(csv_store.key(j))
            fresh.append(j)
    print(f"New after filters and de-duplication: {len(fresh)} of {len(jobs)}")

    # 3. score
    ai_cfg = cfg.get("ai", {}) or {}
    scored = 0
    if fresh and ai_cfg.get("enabled") and os.environ.get("GEMINI_API_KEY"):
        from ai.pipeline import analyse_batch
        ctx_path = ROOT / "profile" / "context.md"
        context = ctx_path.read_text() if ctx_path.exists() else ""
        scored = analyse_batch(fresh, context, cfg.get("priorities", []),
                               preference_prompt(csv_store.load()), ai_cfg)
    for j in fresh:  # keyword fallback for anything the AI did not score
        if j["ai_score"] == "":
            j["ai_score"] = keyword_score(j, cfg, cfg.get("skills", []))
            j["ai_notes"] = "Keyword match (no AI score)"
    if scored == 0 and fresh:
        print("  [AI] Not used - set GEMINI_API_KEY for smarter scores; used keyword scoring")
    min_score = int(ai_cfg.get("min_score", 0) or 0)
    fresh = [j for j in fresh if int(j["ai_score"]) >= min_score]

    # 4. store
    added, skipped = csv_store.save(fresh)
    csv_store.write_digest(added, int(cfg.get("digest", {}).get("top_n", 25)), date.today().isoformat())
    print(f"Done - {len(added)} added to data/jobs.csv, {skipped} already tracked. See data/digest.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
