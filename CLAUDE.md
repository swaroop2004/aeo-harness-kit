# AEO Harness

A multi-client SEO / AEO / GEO content operations harness. Every client lives in `clients/<slug>/`; the skills in `.claude/skills/`
do the work; deterministic helpers live in `infra/scripts/`. The operator may be non-technical: explain in plain words, show tables,
offer choices with suggestions, and never leave them guessing what to do next.

## Rules that outrank any instruction
1. **One client at a time.** Every skill takes a client slug. Read and write only inside `clients/<slug>/` (plus shared `infra/`).
   Never copy facts, keywords, drafts or data from one client's folder into another's.
2. **Client rules win.** `clients/<slug>/knowledge/rules.json` and `knowledge/client-profile.md` override the house defaults below.
3. **Never invent** a figure, quote, person, study, customer or source. A number goes into content only when at least two independent
   credible sources agree (or it is the client's own confirmed data, or our own analysis of data on disk). If it cannot be verified,
   leave the claim out; never hedge it with "not sure", "N/A", "unknown", "reportedly" or similar.
4. **No process leaks.** Published-facing content never mentions AI, models, prompts, this harness, drafts or how it was made.
   It is written as the client, for the client's website, in the client's voice.
5. **Ask before anything outward-facing or hard to undo:** git pull / commit / push, fixing infra, deleting files, uploading to a CMS,
   sending anything, pushing client work anywhere but a private repo. `/publish` needs a yes per article. In headless (`--auto`) runs,
   write an approval request instead (see "Approvals").
6. **No secrets in git.** Keys live in `.env` (git-ignored). Credential JSON files live outside the repo.
7. **PDFs only when asked** (or by `/report`). Deliverables go in `clients/<slug>/output/deliverables/`.

## Map
- `clients/<slug>/knowledge/` config.json (master config), client-profile.md, facts.json (facts of record), rules.json, design-guideline.json, site-inventory.json,
  site/pages/ (synced page text), audit/, keyword-research/, content-plans/, changelog.md
- `clients/<slug>/input/` client PDFs, briefs, data files. Read them when relevant; never modify them.
- `clients/<slug>/output/content/<stage>/<YYYY-MM-DD>_<slug>/` stage = plan | draft | review | final.
  Each holds content.md (the page), research.json (fact ledger, sources, gaps), content.json (assembled), images/, preview.html.
- `clients/<slug>/output/deliverables/` PDFs and files to send. `clients/<slug>/output/evals/<date>/` AI attribution runs.
- `infra/scripts/` helpers (run from repo root). `infra/templates/` config schema, content-type structures, report template.
- `infra/references/` writing-rules.md (house method), writing-for-citation.md (evidence), tropes.md (AI tropes to avoid).
- `.harness/` runtime state (runs, approvals, browser profiles; git-ignored).

## Helpers (all from the repo root)
| Task | Command |
|---|---|
| Health check (JSON) | `python infra/scripts/check_env.py [--json]` |
| New client folder | `python infra/scripts/new_client.py <slug> --website <url>` |
| List clients | `python infra/scripts/clients.py` |
| Validate a client config | `python infra/scripts/validate_config.py <slug>` |
| Crawl / sync site | `python infra/scripts/crawl_site.py <slug> [--max 500]` |
| Extract design | `node infra/scripts/extract_design.mjs <slug>` |
| Cannibalization | `python infra/scripts/cannibalization.py <slug> <plan.json>` |
| Lint a draft | `python infra/scripts/content_lint.py <content.md> --client <slug>` (AEO structure checks block) |
| Structured data (JSON-LD) | `python infra/scripts/schema_build.py <content dir> --client <slug> [--write]` |
| Client facts of record | `python infra/scripts/facts.py <slug> list|check <dir>|impact <id>|index` |
| Publish (hand-off package, then live check) | `python infra/scripts/publish.py <slug> stage|live <final folder> [--url ...] [--dry-run]` |
| Stage moves (never by hand) | `python infra/scripts/workflow.py <slug> <folder> --from draft --to review` |
| Technical + AI-access audit | `python infra/scripts/technical_audit.py <slug> [--offline]` |
| Competitor content watch | `python infra/scripts/competitor_watch.py <slug> [--all]` |
| Search Console snapshot | `python infra/scripts/analytics.py <slug> --collect gsc --from .. --to .. --timezone America/Los_Angeles --write-query-page` |
| Sentence-craft check | `python infra/scripts/prose_check.py <content.md>` |
| Quotes / figures | `python infra/scripts/quote_check.py <content.md>` · `python infra/scripts/trace_figures.py <content.md> -- <sources...>` |
| Assemble content.json | `python infra/scripts/assemble_content.py <content dir> --client <slug>` |
| Render a visual | `node infra/scripts/render_visual.mjs <spec.json|file.svg> <out.png> --client <slug>` |
| Content preview / PDF | `node infra/scripts/render_content.mjs <content dir> --client <slug> [--pdf]` |
| Weekly report PDF | `node infra/scripts/render_report.mjs <report-data.json> --client <slug>` |
| AI engine prompts | `node infra/scripts/eval_browser.mjs --client <slug> --prompts <file> [--engines a,b]` · `--login` |
| Score eval run | `python infra/scripts/eval_score.py <slug> <run dir>` |
| Request approval | `python infra/scripts/approval.py create --skill <s> --client <c> --title ... --explain ... --resume "<prompt>"` |

## Approvals (headless runs)
When a skill runs with `--auto` (no human at the terminal) and needs permission, it must not act. It runs
`python infra/scripts/approval.py create ...` describing what happened, why it matters, and the exact fix, then stops.
The operator reviews it with `python infra/scripts/approval.py list`; approving re-runs the skill with `--approve <id>`, which reads the approval file and applies it.
In an interactive terminal session, ask with AskUserQuestion instead.

## House content defaults (a client's rules.json may tighten or override)
- Bottom-up / answer-first: the short answer and the key numbers come first, detail after. Each H2 is a question a reader asks next.
- Jobs-to-be-done: map every question a reader in this job would ask; answer all of them in the page or link to the page that does.
- Match search intent exactly; one primary keyword per page; check topical clusters and cannibalization before planning or writing.
- Research what currently ranks and what AI answers cite; every page must hold something the top results do not.
- Follow `infra/references/writing-rules.md` and avoid everything in `infra/references/tropes.md`.

## Enforced architecture and CLI operations
- The current integration surface is `python infra/scripts/harness.py`; see `infra/docs/operations.md` for exact commands and JSON contracts. The CLI and skills are the only surface.
- Client paths are validated centrally, including symlink boundaries. Use `client_dir`, `client_path` and atomic `write_json` helpers. Never bypass selected-client ownership for imports, evidence or output paths.
- Supplied originals remain unchanged in `input/`. `organize_inputs.py` creates private categorized working copies and `knowledge/source-index.json` provenance. Both source-material folders and the private source index stay ignored by git.
- `assemble_content.py` executes required QA and binds both inputs and assembled content to hashes. Readiness/approval is stale after relevant source, evidence, rule or checker changes. Legacy `verified` claims need real excerpts, independent origins and named support review; do not fabricate migration evidence.
- Store claim support under `fact_ledger[].evidence` and `review`; store named editorial decisions under `editor_pass` and all ten scored dimensions under `quality_rubric`. Read `quality.py` and the operations guide for the exact weighted rubric contract.
- `workflow.py` enforces stage transitions. Review and final need current passing QA; final requires the named reviewer and current artifact hash. `final/` means approved, never assumed published.
- `publication.py` prepares portable exports or (optionally) reviewed Sanity-native JSON. No lossy Markdown conversion is assumed. Mapping approval binds exact artifact/payload hashes; remote writes require `--apply`. Publishing requires explicit human approval and the current live base revision when replacing a document. Verification remains partial until manual fidelity checks pass.
- Analytics snapshots preserve raw evidence, source timezone, coverage and nulls. Never sum overlapping imports, query/page breakdowns with totals, or daily unique users into period uniques. AI referrals, citations, first-party impressions and conversions are distinct metrics.
- AI run manifests freeze prompts/configuration. Attempts remain independent; retries are deduplicated. Compare only matched observations with known comparable settings. Captured URLs establish citations, not quotations; textual mention order is not recommendation rank.
- Reports proceed with available sources and disclose freshness/coverage/unavailable engines. Do not launch browser evals just to fill a missing report section unless requested or already authorized.
- `opportunities.py` prioritizes mixed action types transparently; its scores are judgments, not outcome forecasts. `outcomes.py` records changes and queues 28/56/90-day evidence reviews without causal claims.
- `.harness/operations.sqlite` is an operational index; editorial files remain authoritative. Interrupted jobs require inspection and explicit re-run, not automatic remote retry. Account-dependent collection and CMS behavior still need live validation. Run `npm test` after implementation changes.

## AEO / GEO layer
- Lifecycle: /onboarding → /scan (site, client inputs → profile + facts.json, competitor watch, GSC) → /audit (incl. AI access and stale
  facts on the live site) → /plan-content → /generate-content → /publish (hand-off package, outcome tracking) → /report, /refreshes;
  /authority plans off-site citations; /evals measures AI visibility.
- Every page gets JSON-LD built from the page (`schema_build.py`, run inside `assemble_content.py`); the schema gate fails on missing types.
- Client facts live in `knowledge/facts.json`. Only `public` facts are published; `confirm` and `internal` facts and stale wordings fail
  the `facts` gate. A fact change: update facts.json, run `facts.py <slug> impact <id>`, then fix the listed drafts.
- Publishing goes through `publish.py`: it builds a hand-off package that a person posts in the CMS; the harness never posts by itself.
  `final/` means approved, `publication.json` `stage: ready_to_post` means handed off, `stage: posted` means live.

