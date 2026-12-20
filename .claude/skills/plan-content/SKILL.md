---
name: plan-content
description: Plan a client's next batch of content (new pages and refreshes) from its objective, cadence, content types and structures, live site inventory, Search Console data and Semrush keyword research. Outputs a table with topic, content type, primary keyword, volume/difficulty, search intent, the reader's job/question, cluster, cannibalization check and the reason each piece moves the objective fastest. Then offers to run /generate-content on the chosen topics. Use for "plan content", "what should we write", "content calendar", "topics for this month".
argument-hint: "<client> [--month YYYY-MM] [--count N] [--refresh N] [--auto]"
---

# /plan-content

## Business opportunity backlog
Before filling a content quota, read `knowledge/opportunities/backlog.json`, the latest technical-audit findings,
`knowledge/analytics/` snapshots, `knowledge/outcomes/reviews/` (28/56/90-day results of published pages), the newest
`knowledge/competitors/watch-*.md` (competitor pages that are new or updated since the last check: topics they are now covering)
and `knowledge/authority/*-plan.md` when present. Consider technical repairs,
conversion changes, internal links, consolidation and genuine authority opportunities alongside new content.
Use `opportunities.py <client> --import <client-local candidates.json>` to persist ranked candidates; follow
`infra/schemas/opportunity.schema.json`. Scores expose business value, measured demand, current traction,
evidence confidence, estimated effort and time to impact. Label judgments as estimates, never traffic forecasts.
Every candidate names a persona/intent/product or its applicable site-wide scope, evidence, owner and success metric.
Do not convert every AI prompt variation into a new page. Confirm shared intent and actual page coverage first.

Read `knowledge/README.md` and the private `knowledge/source-index.json` when present. Strategy and forecasts live in
`knowledge/strategy/source-material/`, client answers in `knowledge/client-feedback/source-material/`, and sales/support
meeting notes in `knowledge/meetings/source-material/`. Use the index to locate originals; forecasts are not measured outcomes.

Read first: `clients/<slug>/knowledge/client-profile.md`, `config.json` (objective, timeline, cadence, content_types,
content_structures, seo.clusters, competitors), `site-inventory.json`, the latest `content-plans/*.json` (do not re-plan what is already
planned or drafted), `output/content/*/` folder names, the latest `keyword-research/gsc-query-page-*.json`, and the newest
`output/evals/*/scorecard.json` if any (prompts where competitors are cited and the client is not are strong candidates).

Counts: new = `--count` or `cadence.new_per_month`; refreshes = `--refresh` or `cadence.refreshes_per_month`.

## 1. Keyword research (Semrush MCP; save raw results to `knowledge/keyword-research/<date>-<seed>.json`)
- Seeds: product terms, `seo.seed_topics`, cluster pillars, competitor names (for comparison/alternative topics), audience jobs.
- For each seed: keyword overview, related keywords, phrase-match questions, keyword difficulty, intent; competitor organic keywords
  and keyword gap (where 2+ competitors rank top 20 and the client does not).
- No Semrush? Say so, use GSC queries + WebSearch autocomplete/PAA, and mark volume as "not measured". Never invent volumes.

## 2. Refresh candidates (from data, not guesses)
- GSC: pages with high impressions but position 5 to 20, or clicks falling vs the previous period.
- Inventory: pages older than 12 months on topics that still have demand, thin pages (<600 words) on valuable queries, pages with
  facts that have changed (product, pricing, year in title).
- The latest `knowledge/refreshes/<date>/report.md` (from /refreshes): its `refresh-now` posts not yet refreshed come first.

## 3. Topical authority map
Group keywords into clusters (pillar + subtopics). Prefer topics that complete a cluster the client already started, or that open the
cluster most tied to the objective. Note the pillar each new page links to.

## 4. Shortlist, then check cannibalization
Write candidates to `knowledge/content-plans/<date>-candidates.json` as
`[{"id","title","primary_keyword","secondary_keywords","action":"new|refresh","refresh_url","content_type","slug"}]` and run
`python infra/scripts/cannibalization.py <slug> <that file> --gsc <latest gsc file> --json`.
High risk → turn into a refresh of the existing page, merge, or change the angle/keyword. Medium → state how this page differs.

## 5. Rank and fill the batch
Score each candidate on: fit to the objective (AI citation / traffic / signups), speed to impact (low KD, existing authority in the cluster,
refresh of a page already ranking), business value (closeness to the product), and information-gain potential. Choose the type from what
ranks for the keyword (search the keyword: comparisons rank → comparison page). Respect the client's chosen content types and the counts.

**Reports need data you can actually get.** Before choosing a report topic, name its dataset and confirm it is
openly downloadable now (one request, honest client). A report that depends on reading competitors' stores is fragile: many
online stores refuse automated reads, and the report then has to be dropped.

## 6. Output
Show one table, newest-first priority:

| # | Topic / working title | New or refresh | Type | Primary keyword | Volume · KD | Search intent | Reader's question (JTBD) | Cluster → pillar | Why this, and how it moves the objective fastest | Cannibalization | Target date |
|---|---|---|---|---|---|---|---|---|---|---|---|

Below it: the cluster map in 3 to 6 lines and anything the client should supply (data, SME quotes, permissions).

Save:
- `knowledge/content-plans/<date>-plan.json` (other tools read this exact shape) and `<date>-plan.md` (the table):
  `{"client","created","month","items":[{"id","title","action":"new|refresh","refresh_url","content_type","slug","primary_keyword",
  "secondary_keywords","volume","kd","search_intent","jtbd","cluster","pillar","why","cannibalization":{"risk","note"},"priority","target_date",
  "angle","product_job","entry"}]}`
- One stub folder per row: `output/content/plan/<target-date>_<slug>/brief.md` with the row, the questions to answer, competitor URLs
  to beat, internal links to include, and the structure file for its type.
- **Page angle on every row and brief (2026-11-16).** Three fields, written into the plan row AND at the top of `brief.md`:
  `angle` (the claim this page argues from the client's lens, one sentence: what the client believes about this question, from
  `config.json` `product.lens`), `product_job` (the reader's job this page is about and how the product does it, from
  `product.does_reader_job`), `entry` (where the product enters: the core section "How <product> does <job>" and its position, e.g.
  "core section 2 of 5"; reports: "What this means for <reader>"). Both the category term early AND the brand/product in the core
  are required. When a value is not known yet, write a visible placeholder `FILL: <what is needed>` (e.g. `FILL: which job of the
  reader this page shows the product doing`); never leave it blank and never guess. These placeholders live in the plan and brief
  only, for the operator to fill; /generate-content copies the fields into research.json, and the published page never shows one.
- Append a line to `knowledge/changelog.md`.

## 7. Hand-off
Ask (AskUserQuestion, multiSelect) which topics to generate now: "All (Recommended)", or individual rows by number and title, or
"None yet". Then run `/generate-content <slug> <ids>`. In `--auto`, stop after saving and print the ids.
