# Operations guide

Run commands from the repository root. Examples use `acme` as the client; replace it with the intended client slug. Strings in angle brackets are placeholders to replace, not literal shell arguments. Inspect a helper's `--help` before running account-dependent operations.

## Install and inspect

```powershell
python -m pip install -r requirements.txt
npm ci
python infra/scripts/harness.py status acme
npm test
```

Python dependencies are PyYAML, JSON Schema validation, Google authentication and requests. Browser operations additionally need `npx playwright install chromium`. Secrets belong in environment variables or ignored `.env`; Google credential JSON belongs outside this repository. `GOOGLE_APPLICATION_CREDENTIALS` must reference the intended account when using Google application default credentials.

`harness.py` forwards commands to existing helpers; it is the CLI integration surface for this version. Skills under `.claude/skills/` remain the source for research and editorial workflows.

The SQLite index at `.harness/operations.sqlite` records operational state. Markdown/JSON editorial files remain the source of truth. Back up the client folders, original inputs and `.harness/` together; keep credentials and browser profiles private. Interrupted jobs are recorded as interrupted/failed for review rather than silently resumed. Re-run an intended operation after inspecting its evidence and side effects; external publication is never retried automatically.

## Organize supplied documents

```powershell
python infra/scripts/harness.py organize acme --dry-run
python infra/scripts/harness.py organize acme --apply
```

The organizer copies original files from `input/` to `knowledge/<category>/source-material/`, preserving received-date folders. It does not delete or modify originals. It hashes each copy, refuses to overwrite a differing working copy and is idempotent on unchanged inputs. `knowledge/source-index.json` records original/working paths, category, byte count and SHA-256 provenance. The index is not factual endorsement of a source's claims.

Typical categories are `strategy`, `content-plans`, `keyword-research`, `meetings`, `client-feedback` and `editorial`. Both copied source material and the private source index are ignored by git. Add distilled, verified knowledge to the existing client profile/research documents separately, with evidence and dates.

## Collect and import analytics

```powershell
python infra/scripts/harness.py analytics acme --collect gsc --from 2026-11-01 --to 2026-11-07 --timezone America/Los_Angeles
python infra/scripts/harness.py analytics acme --collect ga4 --from 2026-11-01 --to 2026-11-07 --timezone Asia/Kolkata
python infra/scripts/harness.py analytics acme --import clients/acme/input/google-ai.csv --source google-ai --from 2026-11-01 --to 2026-11-07 --timezone America/Los_Angeles
```

GA4's timezone must match the property; `Asia/Kolkata` above is an example, not a claim about its configuration. GSC dates are Pacific Time. Google/Bing AI performance use exported CSV/JSON imports; no undocumented AI-performance API is assumed. Import sources are `gsc`, `ga4`, `google-ai`, `bing-ai` and `crm`. Collection supports GSC and GA4 only and requires the configured property plus authorized credentials.

Exports need dated rows with recognized metric columns, or normalized rows such as:

```json
[{"date":"2026-11-01","metric":"impressions","value":120,"dimension":{"page":"https://example.com/guide"}}]
```

Use the actual client URL in real evidence. Supported metrics and aliases are defined in `analytics.py`; the importer rejects undated aggregates. GSC API JSON exports need dimensions metadata including `date`; GA4 API JSON can carry dimension/metric headers. Percentages are normalized to fractions. Missing markers stay null, distinct from observed zero. Google AI exports may encode unavailable UI markers as zero; check ambiguous zeros against the source UI.

Each immutable snapshot lives in `knowledge/analytics/<source>/<snapshot-id>/` with raw evidence and `snapshot.json`. Collection time, source timezone, date coverage, raw SHA-256 and limitations accompany the normalized observations. Reimporting identical raw data/settings reuses the snapshot. Query/page breakdowns are not property totals, users are not additive across dates, and CTR/position require appropriate aggregation. Never sum overlapping exports or aggregate and dimension rows together.

AI referral classification uses known domain boundaries. Ordinary Bing search is not automatically AI traffic. Referrals, platform impressions, captured citations and conversions remain distinct observations.

## Audit saved site evidence

```powershell
python infra/scripts/crawl_site.py acme --dry-run
python infra/scripts/crawl_site.py acme
python infra/scripts/harness.py audit acme --json
```

The crawl reads the configured site and saves inventory/site evidence; the technical audit reads that inventory and writes dated findings in `knowledge/audit/`. It never fixes the live website. Findings have evidence, stable identity and lifecycle information; no invented aggregate SEO score is produced. Partial crawl coverage does not establish page deletion or resolved issues. Unmeasured areas are explicit, including field/lab performance, actual bot/WAF access and Search Console inclusion/indexing checks. Use `/audit` for the broader investigative workflow and verify proposed fixes after the client's developer deploys them.

## Prioritize mixed actions

```powershell
python infra/scripts/harness.py priorities acme --import clients/acme/knowledge/opportunities/candidates.json
python infra/scripts/harness.py priorities acme
```

The JSON import is an array or an object with `items`. Each item follows `infra/schemas/opportunity.schema.json`:

```json
{
  "items": [{
    "id":"comparison-refresh-1",
    "title":"Refresh the category comparison",
    "action":"refresh",
    "evidence":["knowledge/analytics/gsc/<snapshot-id>/snapshot.json"],
    "success_metric":"qualified organic leads",
    "owner":"content",
    "components":{"business_value":4,"demand":3,"traction":4,"confidence":3,"effort":2,"time_to_impact":2}
  }]
}
```

Actions are `new`, `refresh`, `merge`, `internal-links`, `technical`, `conversion` or `authority`. Business value, demand, traction and confidence range from 0 to 5; effort and time to impact range from 1 to 5. Scores show their components and weights, and are operator prioritization judgments, not traffic/revenue forecasts. The current import writes the provided batch to `backlog.json` and updates the operational records. Include the full intended batch when replacing that file.

## Assemble, review and approve exact content versions

```powershell
python infra/scripts/harness.py assemble clients/acme/output/content/draft/<folder> --client acme
python infra/scripts/harness.py status acme
python infra/scripts/harness.py move acme <folder> --from draft --to review
python infra/scripts/harness.py move acme <folder> --from review --to final --reviewer "Actual reviewer name" --hash <current-artifact-hash>
```

Transitions are plan→draft, draft→review, review→draft/final, and final→review. Moving to review or final requires passing current QA. Final approval additionally needs a named reviewer and the current `artifact_hash` shown by status or saved in `content.json` after assembly. `review.json` records the exact editorial approval; publication is separate.

Required gates cover lint, prose, quote/figure trace, evidence ledger, content structure, visuals, editorial rubric, schema, internal links and contract validation. The assembled document and QA also have an integrity hash. Content/evidence/rule/template/schema/checker changes can invalidate prior readiness. Do not edit QA booleans to manufacture a pass.

`research.json` needs actual claim evidence. Paths to local `sources/`, `data/` and `images/` can be content-folder-relative; legacy client-relative paths are supported. Example shape only—the values must come from the real source and reviewer:

```json
{
  "fact_ledger":[{
    "claim":"A precisely scoped, supported claim",
    "status":"verified",
    "evidence":[{
      "file":"sources/source-a.txt",
      "excerpt":"Exact supporting text saved in that file",
      "origin":"original-publisher-a",
      "retrieved_at":"2026-11-10",
      "url":"https://example.com/original-research"
    }],
    "review":{"reviewer":"Actual reviewer name","decision":"supported"}
  }],
  "editor_pass":{"reviewer":"Actual editor name","decision":"pass"},
  "quality_rubric":{
    "score":80,
    "dimensions":{"sentence_craft":8,"expert_voice":8,"research_evidence":8,"information_gain":8,"answer_structure":8,"jtbd_coverage":8,"tables":8,"visuals":8,"client_fit":8,"clean_gates":8}
  }
}
```

The example shows one evidence entry for brevity: external claims require two independent origins. Confirmed own data uses `own_data: true` and requires one documented origin. Two URLs repeating one original source are not independent. The saved excerpt must exist in the evidence file, and a named reviewer must judge claim support. Derived claims additionally need `derived: true` and `derivation` with inputs, formula, units, a reproducible script and saved output. Both file paths must remain in the selected client.

All ten rubric dimensions are required, each scored 6–10. The total is the weighted sum and must be 80–100: sentence craft ×2; expert voice, research evidence and information gain ×1.5 each; answer structure ×1; JTBD coverage, tables, visuals, client fit and clean gates ×0.5 each. The example's ten scores of 8 yield 80. Read the client profile/rules and current quality rubric for the substance of each judgment.

**Rubric v2 and the page angle (2026-11-16).** A page planned from 2026-11-16 carries `angle`, `product_job` and `entry` at the top level of `research.json` (copied from the plan row / brief). For such a page `editorial_check` applies rubric v2: an eleventh dimension `client_spine` (weight 1.5; below 6 fails as "not shippable regardless of the total"), a non-empty `editor_pass.spine`, and score = weighted sum / 11.5 x 10 (same 80-100 band). `qa.editorial.rubric_version` is 2 and `qa.editorial.placement` carries the `content_lint` placement numbers. The structure gate also requires the type's `fields_for_new_content` (`client_section`, `cta`) for these pages. Pages without the angle fields keep the 10-dimension rubric and structure gate exactly as before. v1 and v2 scores are not comparable. `content_lint` adds `client placement: ...` and `page angle: ...` lines as warnings only (thresholds in `rules.json` `client_placement`, per content type); they never change `pass`. `validate_config.py` warns (never fails) while `product.name`, `category_terms`, `lens` or `does_reader_job` is an empty placeholder. Because rules, templates and checkers are in the artifact hash, every existing draft reads "stale; reassemble" after this change; reassembling an old draft gives the same gate results plus warnings.

Migration does not silently endorse old content. Existing `content.json` QA is stale under the new contract until reassembled. Existing ledger `sources` arrays and `verified` flags do not fabricate excerpts, independent origins or human review. Preserve the old drafts and add the real evidence/reviews, then reassemble and approve. If a required check fails, status names the blocker.

## Prepare and publish without losing content fidelity

Most users only need `/publish` (or `publish.py stage`), which builds a hand-off package to paste into any CMS. The commands below are the stricter, optional path: a version-bound export, and a direct Sanity adapter for teams on Sanity.

```powershell
python infra/scripts/harness.py publication prepare acme clients/acme/output/content/final/<folder> --adapter export
```

Export preparation is local and requires current editorial approval. It writes a payload and versioned publication record; `final/` alone does not mean the page is live.

For Sanity, first create `cms-document.json` as manually reviewed CMS-native JSON using the client's schema. There is no automatic Markdown→Portable Text converter. Review the full body, references, assets, image alt text, SEO fields and conversion action. If the client's schema lacks a native table type, do not silently drop or flatten tables. Use a deliberate supported representation and approve that exact CMS payload.

```powershell
python infra/scripts/harness.py publication prepare acme clients/acme/output/content/final/<folder> --adapter sanity
python infra/scripts/harness.py publication approve-mapping acme clients/acme/output/content/final/<folder> --reviewer "Actual CMS reviewer" --hash <artifact-hash> --payload-hash <payload-hash>
python infra/scripts/harness.py publication stage acme clients/acme/output/content/final/<folder>
```

`stage` and `publish` default to dry run: they perform required read-only remote checks and require valid Sanity configuration/authentication, but do not mutate remotely without `--apply`. Configure `integrations.sanity.project_id`, `dataset` and optionally `token_env` (default `SANITY_API_TOKEN`). Obtain actual category/topic/author references; never invent them. Review the stage dry run and authorize the upload before adding `--apply`.

After the staged draft is uploaded, a human reviews it in Sanity Studio. Then review the publication dry run:

```powershell
python infra/scripts/harness.py publication publish acme clients/acme/output/content/final/<folder> --reviewer "Actual publishing reviewer" --hash <artifact-hash> --payload-hash <payload-hash> --base-revision <current-live-revision>
```

The base revision is required when replacing an existing live document; omit it for a genuinely new document. Only add `--apply` after the exact artifact, payload and replacement revision have human approval. Changing content/mapping invalidates the approval. The adapter refuses mismatched remote drafts/revisions and publication replay; it preserves rollback evidence before a remote publication.

```powershell
python infra/scripts/harness.py publication verify acme clients/acme/output/content/final/<folder>
```

Live verification checks HTTP status, indexability, title, description and approved short answer. A passing result is `verified_partial`, not complete publication QA: full body fidelity, schema semantics, images, internal links and conversion actions still need manual review. No live CMS write or account-dependent compatibility was established by fixture tests.

## Evaluate AI visibility and report available evidence

Use `/evals` to prepare a frozen prompt set with explicit `cohort: brand|category`. The browser collector records prompt text/configuration hashes, account state, locale, region, extraction version and attempts. Defaults are three attempts; a one-attempt exploratory run must be labelled. Use the run path printed by the collector:

```powershell
python infra/scripts/harness.py score acme clients/acme/output/evals/<run>
python infra/scripts/harness.py kpis clients/acme/output/evals/<run> --client acme
```

Retries do not create extra independent attempts. Unavailable engines stay unavailable. Comparisons use matching prompt text, engine, attempt and surface configuration; unknown account/region or legacy settings can prevent deltas. KPI v2 counts captured citation URLs, not inferred quotations from unlinked labels. First textual mention order is not recommendation rank. API experiments, consumer surfaces, Google generative impressions and Bing citation activity remain separate.

Use `/report` to assemble a report from available snapshots and runs. Missing AI measurements do not automatically launch browser evals or block a report. The report includes collection dates, source coverage and unavailable reasons. Rate differences use percentage points and only matched observations; missing values remain null rather than zero. A report has no basis to promise rankings or attribute revenue to a content edit without supporting evidence.

## Record changes and queue outcome reviews

Prepare a client-local changes JSON with a list or `changes` array:

```json
{"changes":[{
  "url":"https://example.com/guide",
  "published_at":"2026-11-10",
  "change_type":"refresh",
  "hypothesis":"Clearer comparison helps qualified readers choose the appropriate product",
  "success_metric":{"metric":"conversions","source":"ga4","timezone":"Asia/Kolkata"},
  "baseline_period":{"from":"2026-10-13","to":"2026-11-09","timezone":"Asia/Kolkata"},
  "sources":[{"url":"https://example.org/source","review_due":"2027-02-10"}]
}]}
```

Use the actual configured client URL, metric and property timezone. A stable `content_id` can be provided in addition to the URL; URL-level analytics matching requires the actual URL.

```powershell
python infra/scripts/harness.py outcomes acme --changes clients/acme/knowledge/outcomes/changes.json --review-as-of 2026-12-08
```

This writes immutable change annotations and the due 28/56/90-day review queue with matching baseline/current observations. Omit `--changes` to refresh the queue from existing annotations. Reviews expose insufficient data, source-review dates, product updates and relevant unresolved findings. They do not automatically claim gains, declines or causality. Inspect coverage, seasonality and comparison groups before making an editorial decision.

## Verification and boundaries

Client backups and restores are dry-run by default:

```powershell
python infra/scripts/harness.py backup backup acme
python infra/scripts/harness.py backup backup acme --apply
python infra/scripts/harness.py backup restore acme --archive .harness/backups/CHOSEN-BACKUP.zip
```

Restore validates every path, client ID, checksum and existing-file conflict before writing. Add `--apply`
only after inspecting the dry-run. Different existing files are never overwritten. Archives retain original
input material and must be kept private; account browser profiles and harness secrets are excluded.

House lint style checks are advisory unless the client's rules explicitly set that constraint, or
`style_policy` is `strict`. Factual, structural and approval checks remain blocking. Client overrides
are preserved; readiness scores are not ranking forecasts.

Run `npm test` for the current Python and Node regression suites. Tests cover local contracts and fixture/mocked behavior; browser engines, Google accounts and CMS publication need separate live validation with the intended client permissions. The implementation does not schedule unattended recurring tasks, send reports, publish content, merge code or change client websites on its own.
