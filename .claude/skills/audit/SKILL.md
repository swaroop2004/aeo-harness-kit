---
name: audit
description: Run a full website SEO + AI-search audit for an existing client (or any URL) without going through onboarding. Uses claude-seo's audit plus the harness's own checks (redirects and old domains, robots.txt for AI crawlers, llms.txt, schema, titles/meta, thin and duplicate pages, internal links, Core Web Vitals), compares with the previous audit to show what was fixed and what is new, and saves a dated report into the client's knowledge. Use for "audit", "site audit", "re-audit", "check the website", "SEO health".
argument-hint: "<client | url> [--pages N] [--auto]"
---

# /audit

The operator may be non-technical: plain words, tables, a clear next step. One client at a time; never read another client's folder.
Onboarding runs this same audit once; `/audit` is the stand-alone version for any time after (monthly, after a redesign, before a pitch).

## 1. Target
- **Client slug** (`clients/<slug>/` exists): audit `config.client.website`, plus every domain in `config.brand.domains`
  (old domains, app/docs subdomains) for redirects only.
- **URL with no client folder**: ask (AskUserQuestion) "Create a client folder for this site (Recommended)" → run
  `python infra/scripts/new_client.py <slug> --website <url> --name "<brand>"` and continue as a client; or "Just audit it" → write
  the report to `.harness/audits/<domain>/<date>-audit.md` only and touch nothing under `clients/`. `--auto`: create the client folder.
- **Nothing given**: list clients (`python infra/scripts/clients.py`) and ask which one.

## 2. Fresh site data
If `knowledge/site-inventory.json` is missing or `config.website.last_synced` is older than 7 days, run
`python infra/scripts/crawl_site.py <slug>` first (`--max <N>` when `--pages N` is given). The audit reads page text from
`knowledge/site/pages/` and the inventory; it never edits them.

## 3. Run the audit (background subagent; keeps file dumps out of the main thread)
First run `python infra/scripts/technical_audit.py <slug>` against the saved inventory. This writes
`knowledge/audit/<date>-technical.json` and `.md` with stable findings, first-seen dates, coverage, evidence,
owners and resolution history. It also fetches robots.txt and llms.txt live and records AI-access findings
(`ai_search_bot_blocked` critical, `ai_training_bots_blocked`, `llms_txt_missing`, `org_schema_missing`, `robots_no_sitemap`) and
`stale_fact_on_site`: superseded client facts from `knowledge/facts.json` still on the live pages or in llms.txt (AI engines quote
those surfaces, so these go to the client as content fixes). `--offline` skips the live fetch. It does not invent a numeric SEO score. A partial crawl cannot resolve
an issue on an unobserved page. Treat inherited legacy inventory fields as observations from their crawl date.
The crawler respects robots.txt, limits requests and retries, records response headers/redirects, retains
unobserved pages as stale, confirms removals only with 404/410, and never deletes page snapshots.
Browser rendering blocks off-site resources and extra navigation; failures retain the raw HTTP observation.
DNS targets are checked but not pinned; this is not a hostile-DNS security boundary.

Spawn one agent with: the target URL, the client context in two lines (what the site is, any rename/old domains from `config.brand`),
the paths to `knowledge/site/pages/` and `site-inventory.json` (read-only), and the output path
`clients/<slug>/knowledge/audit/<YYYY-MM-DD>-audit.md` (write nothing else; move any file claude-seo writes elsewhere into that folder).
The agent runs the claude-seo audit (`~/.claude/skills/seo/SKILL.md` and `seo-audit`; if unavailable, follow them manually) and also checks:
- **Redirects**: every domain/subdomain in `brand.domains`, http and https, www and bare: one 301 hop, path kept, no chains, no 302s.
  Old sitemaps still live on old domains.
- **AI search access**: robots.txt rules for GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot, PerplexityBot, Google-Extended, Bingbot;
  `llms.txt` / `llms-full.txt` (present, size, useful index); WAF blocks on bot user agents.
- **Indexability**: status codes for every sitemap URL, canonicals, noindex, sitemap vs crawl differences, orphan pages.
- **On-page**: missing, duplicate or over-length titles (>60) and meta descriptions (>160), H1s, demo/placeholder text left on pages.
- **Content**: thin pages (<300 unique words), near-duplicate templates, pages with no internal links in, stale years in titles.
- **Schema**: Organization / WebSite / SoftwareApplication / Article / FAQ / Breadcrumb presence and errors; `sameAs`, `alternateName`
  for old brand names.
- **Performance**: PageSpeed Insights (mobile) for home + 3 key templates; if rate-limited, a Playwright lab run, labelled as lab data.
- **Brand consistency**: old names, emails or social links left over from a rename.
It returns a summary under 300 words: measured critical issues, up to 6 warnings, top 5 opportunities, each one
line with its evidence (URL or measured value). Nothing unmeasured is reported as a number; it goes under "Not measured".
Title lengths and word counts are advisory house heuristics, never standalone SEO failure criteria.
FAQ/HowTo schema is not a Google rich-result objective. `llms.txt` is optional and not a Google ranking requirement.
Confirm Search Console's Search generative AI inclusion setting with actual property access; leave it unmeasured if unavailable.

## 4. Compare with the last audit
Read the newest earlier file in `knowledge/audit/` and `config.audit`. Classify every issue as **fixed**, **still open** (with how long:
first seen date) or **new**; retain **not rechecked** for unobserved pages. First audit for this client: say so and skip the comparison.

## 5. Save
- `config.audit`: `date, tool, critical, warnings, opportunities, good, not_measured, report`, plus
  `fixed` / `new` lists when there was an earlier audit. Keep the rest of `config.json` untouched; run
  `python infra/scripts/validate_config.py <slug>` afterwards.
- `client-profile.md` → replace the "Audit headline" section (dated) with 4–6 lines: biggest problems, what improved, what it
  means for content.
- `knowledge/changelog.md`: one line.
- PDF only if asked: turn the report into on-brand HTML (colours and fonts from `design-guideline.json`) and print it with Playwright
  to `output/deliverables/<date>_site-audit.pdf`.

## 6. Show the user
1. Evidence coverage and issue counts, then one table: **Area · Issue · Evidence · Why it matters · Who fixes it** (developer / content / client), with
   status **New / Still open / Fixed / Not rechecked** when there was an earlier audit. Critical first, max 15 rows; the rest are in the report file.
2. "Already good" in one line.
3. Next steps: content-side issues (thin pages, missing pages, stale content) → suggest `/refreshes <slug>` or `/plan-content <slug>`;
   developer-side issues → offer to write a short fix list for the client's developer (`output/deliverables/<date>_dev-fixes.md`).
   Import every open critical/warning finding into the backlog as `technical` items (`opportunities.py <slug> --import`), so
   `/plan-content` weighs them against new pages; the next audit marks them Fixed or Still open. Off-site and entity gaps → `/authority <slug>`.

## --auto (headless)
No questions. Run steps 1–5, then create one approval only if the operator must act on something (for example "Send the developer fix
list"): `python infra/scripts/approval.py create --skill audit --client <slug> --title "..." --explain "..." --resume "/audit <slug>"`.

## Rules
- Never change the client's website, sitemaps or robots.txt; the audit only reads them.
- Never invent scores or metrics. Lab data is labelled as lab data. Unmeasured items go under "Not measured".
