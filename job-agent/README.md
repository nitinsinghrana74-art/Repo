# Job Agent

Finds new jobs every morning, scores each one against your profile, and keeps a tracker you can open in Excel. It follows ECC's `data-scraper-agent` pattern: **collect → filter → score → store**, run free on GitHub Actions.

It does **not** submit applications. You review the shortlist and apply yourself. Bots that auto-submit break LinkedIn's and Indeed's rules and get accounts restricted.

```
Adzuna API (Canada) ─┐
Greenhouse / Lever / ├─► filters + de-duplication ─► AI fit score (Gemini, optional) ─► data/jobs.csv
Ashby company boards ┘                                  or keyword score              data/digest.md
```

## Set up (about 10 minutes)

1. **Create a PRIVATE GitHub repo** and copy the contents of this folder to its root. The results reveal that you're job hunting, so keep them private.
2. In the private copy, delete the last two lines of `.gitignore` (`profile/context.md` and `data/`).
3. Copy `profile/context.example.md` to `profile/context.md` and describe yourself. Leave out your phone and email.
4. Get free API keys:
   - Adzuna: <https://developer.adzuna.com/> (gives an App ID and an App Key)
   - Gemini (optional, for smarter scoring): <https://aistudio.google.com/apikey>
5. In the repo: **Settings → Secrets and variables → Actions → New repository secret**. Add `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` and optionally `GEMINI_API_KEY`.
6. **Actions → Job Agent → Run workflow** for a first run. After that it runs daily at about 6 AM Toronto time.

## Daily use

1. Open `data/digest.md` on GitHub. It lists the top new jobs, with a score and a reason for each.
2. Apply to the good ones. Paste the link into Claude to get a fit review and resume tailoring through Develop21.
3. In `data/jobs.csv`, set **status** to `Applied`, `Interested` or `Skip`. Future scores learn from those choices.

## Customise (`config.yaml`)

- `search.queries`: job titles; `search.where`: a city or province; `max_days_old`: how recent
- `companies`: employers to watch directly. Use the board name from their careers URL, e.g. `jobs.lever.co/<name>`
- `filters.blocked_keywords` / `locations_any`: rules applied before scoring
- `priorities` and `skills`: what counts as a good fit
- `ai.min_score`: hide weak matches

## Run locally

```bash
pip install -r requirements.txt
cp .env.example .env        # add your keys
python -m scraper.main --demo   # sample data, no keys needed
python -m scraper.main          # live
```

## Safety built in

- Scraped text is treated as untrusted. It goes to the AI only as delimited data, never as instructions, so a posting can't change how jobs are scored.
- Spreadsheet formulas in scraped text are neutralised before saving to CSV.
- It only follows `https` job links and doesn't visit links found inside postings.
- It pauses between requests and only uses official public APIs. LinkedIn and Indeed aren't scraped.
