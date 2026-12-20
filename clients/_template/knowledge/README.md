# Client knowledge index

Read this before searching `../input/`. Originals in `input/` never change; `organize_inputs.py` makes working copies here.

| Path | What it holds | Written by |
|---|---|---|
| `client-profile.md` | Positioning, audience, voice, term lock, dated client answers and meeting notes | /onboarding, /sync |
| `facts.json` | Facts of record (public / confirm / internal) with patterns and stale wordings | /sync, `facts.py` |
| `config.json`, `rules.json`, `design-guideline.json` | Master config, lint rules, design | /onboarding |
| `client-feedback/`, `meetings/`, `strategy/`, `editorial/` | Organized copies of client inputs (`source-material/`) | `organize_inputs.py` |
| `site/`, `site-inventory.json` | Crawled pages and the site inventory | `crawl_site.py` |
| `audit/` | Technical + AI-access audits (incl. stale facts on the live site) | /audit |
| `keyword-research/` | Semrush pulls and `gsc-query-page-*.json` | /plan-content, /sync |
| `content-plans/` | Plans and candidates | /plan-content |
| `competitors/` | Sitemap snapshots and `watch-<date>.md` | `competitor_watch.py` |
| `authority/` | Off-site plans and drafts | /authority |
| `opportunities/`, `outcomes/`, `analytics/` | Backlog, 28/56/90-day reviews, analytics snapshots | `opportunities.py`, `publish.py`/`outcomes.py`, `analytics.py` |
