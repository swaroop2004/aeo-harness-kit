---
name: refreshes
description: Find which of a client's blog posts and guides are out of date and refresh them. Asks whether to check the blogs live on the website plus our locally approved posts, or only the locally approved posts; then checks each one against the web (newer data, changed facts, prices, product changes, new developments, what top results now cover), Search Console and the client's own site. Shows exactly what needs updating with sources, and after approval runs /generate-content in refresh mode to edit the posts. Use for "refresh", "update old blogs", "content decay", "are our posts still accurate".
argument-hint: "<client> [--scope site|local] [--max N] [--auto] [--approve <id>]"
---

# /refreshes

Read the client's `knowledge/README.md` and private `knowledge/source-index.json` when present. Check
`knowledge/client-feedback/source-material/` and `knowledge/meetings/source-material/` for product updates before research.
Preserve their provenance and verify transcript claims before using them as confirmed facts.

Read first: `CLAUDE.md` rules (never invent; two independent sources per fact; client rules win), `clients/<slug>/knowledge/client-profile.md`,
`config.json` (objective, `website.url_patterns`, `blog_location`, `brand.voice`), `rules.json`, `site-inventory.json`, the latest
`knowledge/refreshes/*/` run (do not re-check a post checked in the last 14 days unless asked) and the latest
`keyword-research/gsc-query-page-*.json`. One client at a time.

## 0. What a refresh may and may not touch (applies to every step)
A refresh edits a post that already earns rankings, links and citations. It keeps everything that identifies the page and changes only
what is out of date or missing. The client's `rules.json` can lock more, never less.

**Locked: never changed by a refresh.**
| Element | Rule |
|---|---|
| URL and slug | Never change. Rankings and backlinks live on the URL. |
| H1 / title | Keep word for word. |
| Existing H2 and H3 headings | Keep the wording and the order. New sections can be added; existing headings are not reworded, merged, reordered or deleted. |
| Author, byline, author bio, reviewer | Keep as they are. |
| `published` date | Never change. |
| Metadata | Meta title, meta description, canonical, OG/social fields, category, tags, cover image and alt: keep as they are. |
| Company context | How the client describes itself: product names, positioning lines, the "about us" or product paragraphs, CTAs and their links, and the client's own claims. Change one only when `facts.json` or the client's live site shows the old wording is now wrong, and then use the exact current wording of record. |
| Voice and format | Same voice, same person (we/you), same content type and layout. |
| Sections that earn traffic | Do not cut or shorten a section that GSC queries or AI citations point to. Add to it instead. |

**Allowed:**
- Replace an outdated fact, figure, price, plan name, law, screenshot or tool reference with the verified current one (two sources).
- Remove a claim that is wrong and cannot be re-verified.
- Add new sections (new H2s/H3s) for gaps the top results or AI answers now cover, placed where the reader would ask them.
- Add answer-first paragraphs, tables, lists or FAQ entries **under existing headings** to make them easier for AI answers to quote.
- Fix broken links. Add internal links to newer client pages. Add missing image alt text.
- Set `last_updated` to today **only when the substance changed** (a fact, a section or a removal). Never bump the date on its own.

**Needs a named yes per post (propose in the report, never apply by default):**
- Changing the H1/title, a heading or the meta title/description (for example, an old year in the title, or CTR falling while
  impressions hold). List it under "Needs approval" with the current and proposed wording and the evidence.
- Retargeting the page to a different keyword, merging it with another page, or pruning it. These change the URL or angle, so they
  are recommendations for the operator only. The skill never deletes pages, changes URLs or sets redirects.

## 1. Ask the scope (skip if `--scope` is given)
One AskUserQuestion:
- **"Website blogs + our approved blogs (Recommended)"**: every blog/guide/article page live on the site, plus our approved posts in
  `output/content/final/`.
- **"Only our approved blogs"**: just `output/content/final/*/content.md`.
`--auto`: use both.

## 2. Build the list
- **Website**: pages in `site-inventory.json` whose `content_type` is blog, guide, article, how-to, comparison or report, or whose path
  matches the blog/guide/compare patterns in `config.website.url_patterns` / `blog_location`. Text comes from `knowledge/site/pages/`.
  If the inventory is older than 7 days, run `python infra/scripts/crawl_site.py <slug>` first.
- **Local approved**: every `output/content/final/<folder>/content.md` (front matter gives url, target keyword, published, last_updated).
- **Merge**: a local post whose `url` is live is one item (compare the two texts; note if the live page differs from our final copy).
  A local post not yet live is checked as "unpublished".
- Show the list as a short table (title, where: site / local / both, published, last updated, age) and the count. Over `--max`
  (default 20) items: take the posts with the most decline triggers (step 3) first, then the oldest, and say which were left for the
  next run.

## 3. Analyse each post (subagents, max 4 at a time, a batch of posts each)
Each agent gets the post text, its URL, target keyword, the client profile path, the locked-elements rules in §0, and writes only
`clients/<slug>/knowledge/refreshes/<YYYY-MM-DD>/<post-slug>.json` (+ saved source excerpts in `.../sources/<post-slug>/`, git-ignored).
For every post:
- **Decline triggers** (use what is available; these thresholds are starting points, adjust to the client's own baseline):
  | Trigger | Starting threshold | Source |
  |---|---|---|
  | Clicks falling | down more than 20% over the last 90 days vs the 90 before | GSC |
  | Ranking loss | target keyword down more than 5 positions | GSC |
  | CTR falling | CTR down while impressions hold steady | GSC |
  | AI citations falling | fewer answers cite or name the page / client for its questions than in earlier eval runs | latest `output/evals/` runs |
  | Engagement or conversions falling | engagement rate or key events down from steady traffic | GA4 |
  | Stale facts | any checkable claim now outdated (facts check below) | web |
  One trigger means investigate; two or more means `refresh-now` priority. Also note: position 5 to 20 with high impressions is a
  strong refresh candidate. A post too new to have 90 days of data is judged on facts and coverage only.
- **Diagnosis**: name the likely cause, because the fix differs: newer or better competitor pages; search intent shifted (the results
  page now shows a different format: lists, tools, videos, AI Overview); stale facts; AI answers absorbing the click (impressions flat,
  clicks down); AI visibility loss (still ranks but no longer cited: usually stale facts or hard-to-quote structure); broken links.
  Label it as a likely cause, not a proven one.
- **Facts check**: list every dated or checkable claim (numbers, prices, plan names, product capabilities, laws/policies, "as of" years,
  rankings, named tools and companies). For each, search the web (WebSearch, then WebFetch the primary source) for a newer value or a change.
  A replacement fact needs two independent sources that each state it (or the client's own site / confirmed data). Unverifiable → flag for
  removal, never hedge.
- **Client truth**: compare product, pricing and positioning claims with the client's current pages in `knowledge/site/pages/`,
  `facts.json` and `client-profile.md` (renames, new plans, retired features). Only these change company-context wording (§0).
- **What ranks now**: search the target keyword; note sections, questions (PAA) and data the top 5 results and AI answers cover that the
  post lacks; new developments since `last_updated`. Gaps must add real information (data, examples, steps), not length.
- **Performance** (when GSC is available): clicks/impressions/CTR/position for the URL over the last 28 and 90 days vs the period before,
  and the queries the page ranks for (these mark the sections that earn traffic, which stay).
- **Hygiene**: year in title/meta (goes to "Needs approval", not into the edit), broken outbound links (`curl -sI`), links to pages that
  moved, internal links to newer client pages, missing image alt text, heading nesting (one H1, H2 → H3 order; report problems only).
- **Recommended action**: `refresh` (default), or flag for the operator: `retarget`, `consolidate` (thin pages competing for the same
  keyword: name them, run `infra/scripts/cannibalization.py` when a plan exists), `prune` (no traffic, no links, no rankings, and another
  page covers it better). Only `refresh` goes on to editing.
- **Verdict**: `refresh-now` (wrong or outdated facts, two or more triggers, or a clear ranking/coverage gap), `minor` (small fixes only), `ok`.
Output JSON per post: `{"title","url","source":"site|local|both","verdict","action","priority":1-5,"triggers":[{"name","value","threshold"}],
"diagnosis":"","reasons":[],"locked":{"h1","headings":[],"author","published","meta_title","meta_description"},
"updates":[{"section","current_text","issue","proposed_change","sources":[url1,url2]}],"remove":[{"current_text","why"}],
"gaps":[{"heading","why","sources":[]}],"needs_approval":[{"element","current","proposed","why","evidence"}],
"links":{"broken":[],"add_internal":[]},"gsc":{...}}`.

## 4. Show what needs refreshing
Write `knowledge/refreshes/<date>/report.md` and show in chat:
1. Summary table: **# · Post · Where · Verdict · Action · Priority · Triggers · Likely cause · What is out of date (one line) · New sections suggested · Effort (S/M/L)**.
2. For each `refresh-now` / `minor` post: the exact changes as **Current → Proposed (sources)**, removals, and gaps, so the user sees the
   content before approving. Keep `ok` posts to one line each.
3. **Needs approval**: any title, heading or metadata change, and any retarget / consolidate / prune recommendation, each with current
   wording, proposal and evidence. These are not applied unless the user approves that item by name.
4. Facts only the client can confirm go into a "Questions for the client" list, not into the copy.

## 5. Ask, then refresh
- Interactive: AskUserQuestion (multiSelect): "All flagged posts (Recommended)", the top individual posts by priority (number and title),
  "None for now". The user can type post numbers via Other. If there are "Needs approval" items, ask about them in a second
  question (multiSelect, default none).
- `--auto`: create one approval listing the flagged posts, their changes and any "Needs approval" items:
  `python infra/scripts/approval.py create --skill refreshes --client <slug> --title "Refresh N posts" --explain "<post list + changes>" --resume "/refreshes <slug> --approve {id}"`, then stop.
- `--approve <id>`: `approval.py show <id>`, refresh exactly the posts it lists (and only the "Needs approval" items it names), then
  `approval.py resolve <id> done` (or `failed`).

For each approved post, create `output/content/draft/<today>_<post-slug>/` with:
- `refresh-brief.md`: the post's findings (updates, removals, gaps, links) from step 3, its URL, target keyword, the rule
  "edit, don't rewrite", and a **Locked** block copying the current H1, every existing heading in order, author, `published` date,
  meta title and meta description verbatim, plus any "Needs approval" items the user approved (only those may change);
- `current.md`: the text being refreshed (local: copy of `final/<folder>/content.md` with its front matter; site: the page text from
  `knowledge/site/pages/` with front matter rebuilt from the inventory). Copy `images/` from the local final folder when there is one.
  Never modify `final/` or `knowledge/site/`.
Then run `/generate-content <slug> <draft folder names>`; it detects `refresh-brief.md` and works in refresh mode.

**Locked-element check (after /generate-content, before hand-back).** Compare `current.md` with the new `content.md`: the H1, the
existing headings (same wording, same order; new headings may sit between them), author, `published`, slug/URL, meta title and meta
description must match exactly unless approved. Any difference that was not approved is reverted, and the gates are re-run.

## 6. Hand back
Per refreshed post: folder, what changed (counts: facts updated, removed, sections added), the locked-element check result, gate results,
and the diff summary. Append to `knowledge/changelog.md`. Next step: review `preview.html`, then
`python infra/scripts/workflow.py <slug> <folder> --from draft --to review`, and after sign-off `/publish <slug> <folder>` with
`--change refresh` (the client publishes over the same URL).

**Measure it.** When the refresh goes live, record it with `python infra/scripts/outcomes.py <slug> --changes <changes.json> --review-as-of <date>`
(change_type `refresh`, the triggers as the hypothesis, the 28 days before as the baseline). That queues 28/56/90-day reviews. At 28 days,
compare the page's GSC queries and the AI eval results with the baseline, and report them as observations, not proof the refresh caused
the change. Suggested cadence: a light check (facts, links, AI citations) each quarter, a full check (competitors, gaps) once a year, and a
re-check sooner for any post that trips two triggers.
