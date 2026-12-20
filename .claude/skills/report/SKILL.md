---
name: report
description: Build an evidence-backed weekly or custom-period client report from available Google Search Console, GA4, first-party AI performance exports, content activity and versioned AI visibility runs. Missing sources never block a report or become zero.
argument-hint: "<client> [--from YYYY-MM-DD --to YYYY-MM-DD] [--auto]"
---

# /report

## 0. Fixed structure (read first)
If `clients/<client>/knowledge/report-template.md` exists, it is the structure of record and outranks the defaults below. Every report
reproduces it exactly: same pages, section order, numbering, titles, sub-section titles, column headers, fixed row labels and row
order. **Only dates, numbers, statuses and notes change from week to week.** Do not add, drop, rename, merge or reorder sections,
columns or fixed rows, and do not add highlights, next steps or extra sections the template does not have. Fixed rows with no data this
week stay in place with blank cells (never "not tracked", "N/A" or 0). Data lists (pages, keywords, competitors, channels) grow or
shrink with the data. Build the report from last week's working data as a copy and replace only the values. Before handing back,
compare the rendered PDF page by page with the template PDF named in `report-template.md` and list any structural difference; fix it
rather than explain it. If something cannot be measured or shown in the template's shape, keep the row blank and say so in chat.
Change the structure only when the operator asks, and update `report-template.md` first.

## 0b. House rules (apply every time)
Check each one before handing a report back.
- **Number format:** never more than 2 digits after the decimal point anywhere in the report. Percentages usually 0 decimals
  (`27%`), percentage-point changes and positions 1 (`+1.4 pts`, `10.1`). Round in the data you hand the renderer, and scan the
  rendered text for numbers with 3 or more decimals before handing back.
- **Every engine in every AI section:** each AI engine measured that week (for example ChatGPT, Gemini, Claude, Google AI Mode and
  Perplexity) gets its row or column in every AI section: coverage, KPIs, question analytics and competitor tables. An engine is left
  blank only when it truly was not measured, and the chat summary says why.
- **Same setup every week** (when evals are part of the job): same engines, same account states (logged in or out), one fresh page
  load per question. If an account hits a limit part-way, finish on another account and note it on the affected rows and in the
  coverage note.
- **AI totals count every engine measured that week**, not only the engines behind the client's target. Earlier trend columns stay
  as published, with a one-line note under the table.
- **First week of an engine:** Previous and Change cells blank, status "First week measured", coverage note says there is no
  previous week. **Partial run:** blank the affected cells (never "0 of 24") and keep it out of totals and competitor tables.
- **Versions:** a rebuild of an existing report is saved as `<to>_weekly-report_vN.pdf`; earlier versions stay. Add a line to the
  client's `knowledge/changelog.md` for each version.
- **Build from last week's working data:** copy last week's `output/deliverables/.data/<last to>/report-data.json` and change only
  dates and values, so the structure stays fixed.
- **Final check:** read the rendered PDF page by page and also scan its text for numbers with 3+ decimals and for engine
  columns that are empty when that engine was measured.

## 1. Select comparable periods
Default to the last complete Monday–Sunday in the client's configured timezone and the preceding same-length period. With explicit dates, compare the immediately preceding same-length period. Record each source's own timezone: GSC dates are Pacific Time; GA4 uses the property timezone. Do not silently reinterpret daily buckets between timezones.

Check actual available dates. If collection is incomplete, either compare matched complete weekdays in both periods and disclose the adjustment, or present the incomplete data with explicit coverage and no misleading comparative claim. Do not infer completeness from the requested end date.

## 2. Collect and preserve evidence
Use existing MCP integrations where available. Read `config.integrations` for the intended properties. If identifiers are missing, request them; continue independent sections from available sources. Never invent credentials or query a different client's property.

The current-tools/open-source collector is:

```
python infra/scripts/analytics.py <client> --collect gsc --from YYYY-MM-DD --to YYYY-MM-DD --timezone America/Los_Angeles
python infra/scripts/analytics.py <client> --collect ga4 --from YYYY-MM-DD --to YYYY-MM-DD --timezone <GA4-property-timezone>
python infra/scripts/analytics.py <client> --import clients/<client>/input/<export.csv> --source google-ai --from YYYY-MM-DD --to YYYY-MM-DD --timezone America/Los_Angeles
```

Supported sources are `gsc`, `ga4`, `google-ai`, `bing-ai`, and `crm`. Google/Bing AI performance are export imports; do not assume API support. The collector stores immutable raw evidence and normalized `snapshot.json` observations under `knowledge/analytics/<source>/<snapshot-id>/`. Preserve snapshot IDs, provenance, collection time, coverage and source timezone in report working data.

- **GSC:** clicks, impressions, CTR, position, daily trends, query/page opportunities and losses. Do not sum query/page breakdowns and property totals together. Derive aggregate CTR from aggregate clicks/impressions, not the mean of daily CTRs. Position needs the correct impression weighting and scope.
- **GA4:** sessions, engaged sessions, users and key events where available; landing-page outcomes and source breakdowns. Do not sum daily users into a period unique-user count. Keep ordinary `bing.com` search separate from AI referrals; use the collector's domain-boundary classifier for known AI sources. Missing referrers are an attribution limitation, not zero AI influence.
- **First-party AI reports:** Google generative AI impressions and Bing citation activity remain separate metrics with their platform coverage. Google exports may encode unavailable markers as zero; verify ambiguous zeros against the UI before describing them as observed absence.
- **Business outcomes:** include qualified leads, pipeline or revenue only when supplied by the intended client's CRM/dashboard. Keep measured outcomes separate from attribution assumptions.
- **Content:** use publication records and live verification for published/refreshed pages. A folder in `final/` means approved, not published. Count planned, drafted and reviewed content separately.
- **Consumer AI observations:** use the newest relevant `scorecard.json` and `kpis.json` with the actual run date and coverage. Do not automatically launch browser evals merely because a report lacks an eval run. Run `/evals` only when explicitly requested or already authorized as part of the job. A blocked engine or missing run never blocks the report.

- **Microsoft Clarity (when `config.integrations.clarity_project` is set, or the template has a Clarity section):**
  - *Numbers* come from the `clarity` MCP (`query-analytics-dashboard`, natural-language query naming the project, the exact report
    dates and the page URL, e.g. "scroll depth, rage clicks and dead clicks for https://example.com/ from 2026-12-07 to 2026-12-12").
    Ask for the previous week the same way. Save each answer to `.data/<to>/clarity/<page-slug>_<week>.json`. Clarity reports in UTC;
    note that in source coverage. If the answer covers a different range than asked (the old export API only gives the last 1 to 3
    days), do not use it as the week's figure: leave the cells blank and say so in chat.
  - *Heatmap images* are not available through the MCP or API. Take them from the Clarity dashboard in a browser signed in to
    clarity.microsoft.com (a browser automation MCP if you have one, otherwise ask the operator): open the project → Heatmaps → the page → set the date filter to the custom report
    range → Click (and Scroll for the homepage) → screenshot only the heatmap panel. Save to `.data/<to>/clarity/<page-slug>_click.png`
    / `_scroll.png`. If Clarity is not signed in, ask the operator to sign in once; if it still fails, leave the boxes empty and say so.
  - Never put session recordings, user IDs or IP data into the report.

If a collector or integration fails, continue other sections and record a concise unavailable-source reason. Never expose credentials or raw error dumps in the client report.

## 3. Interpret visibility correctly
Prefer scorecard v2 and KPI v2. `cited_own_site` counts answers with captured owned-domain citation URLs; it does not establish that an answer quoted the site. Unlinked chips and source labels are not validated citations. Older `quoted_own_site` values mixed labels and URLs and must not be relabelled as verified citations.

Report valid samples and failures per engine. A missing or blocked engine is unavailable, not 0% visibility. `first_mention_order` is textual appearance order, not recommendation rank. Brand mention prevalence across answers is not an exclusive market share and need not sum to 100% across competitors.

Use `vs_previous` only when `comparable` is true and `matched_answers` is positive. It compares matched prompt text, engine, attempt and surface configuration; disclose the matched count and coverage changes. Rate differences are percentage points. Unknown account state/region or legacy configurations may prevent comparison. Descriptive intervals do not eliminate correlation between repeated prompts.

Evaluate wrong client claims against confirmed client evidence. Label observational before/after changes as associations; do not claim that a content edit caused ranking, citation, or revenue changes without an appropriate experiment.

## 4. Assemble report-data.json
Save working files under `clients/<client>/output/deliverables/.data/<to>/`. The renderer accepts the existing `period`, `compare`, `gsc`, `ga4`, `content`, `highlights` and custom `sections` fields. CTR values must be fractions (0.02 means 2%).

Set `evals` to the scorecard object, with optional `kpis` v2, `measured_at`, `planned_engines`, and `unavailable_engines: [{"engine":"...","reason":"..."}]`. Preserve its `totals`, `by_engine`, `coverage`, `warnings`, `run`, and `vs_previous` fields rather than manually recomputing rates.

Add `source_coverage: [{"source","status","collected_at","latest_observed_date","timezone","note"}]` for each requested source, including unavailable/partial ones. Concise coverage limitations belong in the report as well as the operator summary; readers must understand missing evidence.

Include only measured metric tiles and rows. Keep missing numeric values null, distinct from observed zero. Write 3–5 evidence-backed highlights where the data supports them; omit invented explanations. Recommendations go in the operator summary unless the user requested them in the report.

Comparison tables use Previous | Current | Change, with units explicit. For two metric pairs, label each pair. Do not print a comparative delta when only one period is available.

## 5. Render and verify
```
node infra/scripts/render_report.mjs clients/<client>/output/deliverables/.data/<to>/report-data.json --client <client>
```

The PDF goes to `output/deliverables/<to>_weekly-report.pdf`. Use `--html-only` for a preliminary HTML check. Verify actual rendered pages when producing a PDF: readable tables, aligned numeric columns, no clipped text, true dates, visible coverage notes, no zero standing in for unavailable data, and no unsupported quotation/rank/causality claim. Do not send the report externally.

Summarize the important outcomes, matched comparisons, source gaps, next actions and final artifact path in chat.
