---
name: scan
description: Scan a client for changes and update its knowledge. Re-crawls the client's website to capture new, updated and removed pages (content and URL location), folds new client inputs into the profile and facts, runs the competitor content watch and refreshes Search Console query data. No git (that is /sync). Use for "scan", "refresh the site data", "what changed on the site", "check competitors", or after onboarding.
argument-hint: "<client|all> [--skip-site] [--skip-inputs] [--skip-competitors] [--skip-gsc] [--auto]"
---

# /scan

One client at a time (`all` = every client in turn). Read and write only inside `clients/<slug>/`. Everything here writes local
knowledge files, so it runs the same way in `--auto`. It never pulls, commits or pushes; run `/sync` for that.

## 1. Client website (skip with `--skip-site`)
1. `python infra/scripts/crawl_site.py <slug>` (full crawl: sitemaps, then links). It writes `site-inventory.json`,
   `knowledge/site/pages/*.md` (page text + url, title, type, author, dates), `knowledge/site/sync-<date>.json` (diff) and updates
   `config.website` (sitemaps, sections, last_synced) and `changelog.md`.
2. Read the diff. For **new** and **updated** pages, open their page files and update the knowledge:
   - `config.website.sections[].topics` and `config.seo.clusters` (a new page may fill a cluster gap or create a new cluster);
   - mark planned topics now published by the client (match on slug/keyword) in the latest `knowledge/content-plans/*.json` and
     if it was ours and is in `final/`, run `python infra/scripts/publish.py <slug> live <folder> --url <live url> --date <published>`
     (records it as posted and queues 28/56/90-day reviews); if it is still in `draft/` or `review/`, report it, never move it to `final/`;
   - note new product claims, pricing or positioning changes in `client-profile.md` (dated), and check them against `facts.json`
     (a changed public number is a fact change: see step 2.3).
3. **Removed** pages and **errors** (404/5xx on URLs in the sitemap) go into a "Site issues" list in the summary, since they affect SEO.

## 2. Client inputs → company context (skip with `--skip-inputs`)
1. `python infra/scripts/organize_inputs.py <slug> --dry-run`. If new files exist in `input/`, run `--apply` so they get working
   copies and `source-index.json` provenance.
2. For every client answer, meeting note, transcript, edited draft or brief newer than `client-profile.md`'s last dated section, fold
   what it says into `client-profile.md` as a dated section: facts of record (client's own data), positioning changes, competitors,
   authors, objections, and items to **confirm** or **internal only** (never published as fact). Newest wins; say what it supersedes.
3. Update `knowledge/facts.json` (facts of record: `public` / `confirm` / `internal`, with `patterns` and `stale` wordings; see
   `infra/scripts/facts.py`). For every changed fact run `python infra/scripts/facts.py <slug> impact <id>` and list the drafts that
   need the change in the summary; then `facts.py <slug> index`.
4. Mirror structured changes into `config.json` (`competitors`, `product.offerings`, `product.differentiators`) and `rules.json`
   (new forbidden numbers or terms), then `python infra/scripts/validate_config.py <slug>`. Log it in `changelog.md`.

## 3. Competitor watch (skip with `--skip-competitors`)
`python infra/scripts/competitor_watch.py <slug>` reads the sitemaps of the `direct`/`both` competitors in `config.json` and writes
`knowledge/competitors/watch-<date>.md` (new and updated pages; the first run records a baseline). Put the top content-like URLs in the
summary; `/plan-content` reads the file.

## 4. Search Console (skip with `--skip-gsc`; skip quietly when `config.integrations.gsc_property` is empty and say so)
`python infra/scripts/analytics.py <slug> --collect gsc --from <28 days ago> --to <3 days ago> --timezone America/Los_Angeles --write-query-page`.
It saves the raw snapshot for `/report` and derives `knowledge/keyword-research/gsc-query-page-<to>.json`
(`[{query, page, clicks, impressions, position}]`), which `/plan-content`, `/refreshes` and `cannibalization.py` read. If the API
credentials are missing, fall back to the GSC MCP (`search_analytics`, dimensions query+page) and save the same file shape, saying in the
summary which path was used.

## 5. Summary
A table: new / updated / removed pages (with titles and URLs, top 15 each), new client inputs folded into the profile, facts changed and
drafts affected, site issues, competitor pages worth a response, GSC path used, knowledge files changed.
End with the next steps: `/sync` to commit the scan results, then usually `/plan-content <slug>`.
