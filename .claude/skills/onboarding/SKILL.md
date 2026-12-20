---
name: onboarding
description: Onboard a new client into its own isolated folder. Asks about the website, monthly pages/blogs and refreshes, content types, audience, competitors, product, objective and timeline, offering researched suggestions for every answer. Then builds the client configuration (product, website structure, audience, competitors, design guideline from the site, content-type structures, initial claude-seo audit) and runs /scan. Use for "new client", "onboard", "add a client".
argument-hint: "[website-url] [--answers <file.json>] [--suggest <url>] [--update <slug>] [--auto]"
---

# /onboarding

The operator may be non-technical. Every question must come with ready-to-pick suggestions so answering takes seconds.
Never read or reuse another client's folder.

## Modes
- **Interactive** (default): ask with AskUserQuestion, as below.
- `--suggest <url>` (headless step 1): do steps 1–2 only, write the suggestions to `.harness/suggest/<slug>.json`
  (shape: `{"slug","website","name","questions":{"<key>":{"question","options":[{"label","description"}],"multi":bool}}}`), print the path, stop.
  Question keys (a headless caller renders these): `product`, `audience`, `competitors`, `content_types`, `volume_new`, `volume_refresh`,
  `objective`, `timeline`, `markets`. Give 3 to 6 options each, best first.
- `--answers <file>` (headless step 2): answers come from the file (`website`, `slug` + the question keys; multi-select answers are arrays).
  Skip asking; run steps 4–8 (re-run step 2's crawl/Semrush lookups only if `clients/<slug>` is missing).
- `--update <slug>`: re-ask only the questions the user wants to change (offer the current value as the first option), then re-run
  the affected build steps.
- `--auto`: never ask; anything missing becomes a sensible default recorded under `config.objective.notes` as "assumed".

## 1. Website first
If no URL was given, ask for it (free text via "Other"; offer no fake options). Normalise to `https://domain`. Derive the slug from
the domain (`acme.com` → `acme`); if `clients/<slug>` exists, ask whether to update it (`--update`) or pick another slug.

## 2. Research the suggestions (before asking anything else)
Quick, parallel where possible:
- `python infra/scripts/new_client.py <slug> --website <url> --name "<brand>"` (creates the isolated folder from `_template`).
- `python infra/scripts/crawl_site.py <slug> --max 150` (quick pass; /scan does the full crawl later).
- Read the homepage, pricing/product pages and about page from `knowledge/site/pages/`.
- Semrush MCP: domain overview, top organic keywords, organic competitors (database from the site's main market; default `us`).
  If Semrush is not connected, use WebSearch for "<brand> competitors" / "<brand> alternatives" and say Semrush would sharpen this.
- Infer: product summary, likely personas, existing content types and volume per month (from dates in the inventory), likely goal.

## 3. Ask (one AskUserQuestion call with up to 4 questions, then a second call for the rest)
Each option label is short; the description says why it is suggested (evidence from the site or Semrush). Put the best guess
first with "(Recommended)". The user can always pick "Other" to type.
1. **product**: what we are promoting. 2 to 4 one-line summaries drawn from the site (main product, a specific product line, the whole platform).
2. **audience** (multi): 3 to 4 personas inferred from the site's copy, case studies, and pricing tiers (role + company type).
3. **competitors** (multi): top Semrush organic competitors + competitors named on the site or in "alternatives" searches (name + domain).
4. **content_types** (multi): blogs, guides, comparisons, reports (original research), glossary, how-to, case studies, landing/use-case
   pages. Pre-select what the site already publishes and what the competitors rank with.
5. **volume_new**: new pages/blogs per month: 4 / 8 / 12 / 20 (recommend from current publishing pace and goal).
6. **volume_refresh**: refreshes per month: 2 / 4 / 8 / 0 (recommend more when the site has many pages older than 12 months).
7. **objective**: e.g. "Get cited in AI answers for <category>", "Grow organic signups/demos", "Own topical authority in <topic>",
   "Recover lost traffic". Tailor the wording to the site.
8. **timeline**: 30 days / 90 days / 6 months / 12 months, plus key dates if any (launch, funding, events).
Optional ninth question if unclear from the site: **markets/language** (US English, UK, India, global).

## 4. Build the configuration (`knowledge/config.json`, template `infra/templates/config.template.json`)
Fill every field you can verify; leave a field empty rather than guess.
- `client`, `brand.aliases` (brand name variants as people type them), `brand.domains`, `brand.voice` (tone, person, spelling, do/don't,
  inferred from 3+ existing pages; quote short examples in `client-profile.md`).
- `product` (summary, offerings, pricing model, differentiators). `proof_points_confirmed` only for numbers the client's site states
  plainly and consistently; if its pages disagree, leave them out and add a question for the client in `client-profile.md`.
- `audience`, `competitors` (name, domain, type), `objective`, `timeline`, `cadence`.
- `content_types` + `content_structures`: copy each chosen type from `infra/templates/content-structures/<type>.json`, then adapt the
  fields to what the client's CMS/page actually shows (look at a live page of that type: author box? updated date? table support?
  category/tag?). Record the live example URL under `example_url`.
- `website`: blog location, resources/pages location, URL patterns per content type (`/blog/{slug}`), CMS if detectable
  (meta generator, `/wp-json`, Webflow/Framer/Next.js markers), sections with topics (from the crawl).
- `seo`: Semrush database, seed topics, first-pass clusters (pillar → subtopics) from the site + Semrush keywords, priority keywords.
- `integrations`: GSC property and GA4 property if the MCPs can see them (ask the user to pick if several match).

## 5. Design guideline
`node infra/scripts/extract_design.mjs <slug>` (homepage + one blog/resource page: `--pages /,/blog`). Look at the screenshots it saved
in `knowledge/design/` and correct any colour it picked wrongly (e.g. a cookie banner's colour). Add a `usage` note for covers, diagrams
and PDFs. This file drives every cover, diagram, preview and PDF.

## 6. Initial audit (claude-seo)
Run the claude-seo audit on the site (`/seo audit <url>`; if the skill is unavailable, follow its SKILL.md at
`~/.claude/skills/seo/` manually or fall back to the crawl data). Save the report into `knowledge/audit/<date>-audit.md` (move any
files it writes elsewhere into this folder). Then run `python infra/scripts/technical_audit.py <slug>` (stable findings, AI-crawler
access, llms.txt, Organization schema, stale facts on the site). Summarise in `config.audit`: critical issues, warnings, top
opportunities. Do not record an invented score; quote a tool's own score only with the tool's name.
Copy `clients/_template/knowledge/style-of-record.md` and fill it from the client's best existing pages (or leave the reference
list empty until the first pieces are approved). Seed `knowledge/facts.json` from the client's confirmed answers (status `public`) and anything said privately (`internal`) or still to
confirm (`confirm`), and `brand.authors` / `brand.same_as` in `config.json` for the schema builder.

## 7. Client rules + profile
- `knowledge/rules.json`: only client-specific overrides of `infra/templates/rules.default.json`, e.g. `internal_domains`,
  `url_pattern`, `length_bands`, `blocked_names`, `forbidden_patterns` for claims the client must never make.
- `knowledge/client-profile.md`: one page a teammate reads first: who they are, what we promote, audience and their jobs/questions,
  competitors and how they differ, objective + timeline + cadence, site structure, voice with examples, design summary, audit headline,
  open questions for the client.
- Validate: `python infra/scripts/validate_config.py <slug>` must say VALID; fix what it lists.

## 8. Sync and hand-off
Run `/scan <slug>` (the full crawl and change log), then offer `/sync` to commit the new client folder. Then show the user a short summary table of the config and the next step:
"Run `/plan-content <slug>` to get this month's topics."
