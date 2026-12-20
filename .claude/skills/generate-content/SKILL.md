---
name: generate-content
description: Write research-heavy first drafts for a client's planned topics, shaped by the content type's structure (blog, guide, comparison, report with original research, glossary, how-to, case study, landing). Answer-first and bottom-up, built around the reader's jobs and questions and the search intent, written as the client publishing on its own site, with every fact verified by two sources. Produces content.md, a content.json with all fields, an on-brand cover and in-content diagrams/tables/charts. Use after /plan-content, or for "write", "draft", "generate content", "refresh this page".
argument-hint: "<client> <plan ids (1,3,4) | plan folder name | \"topic\" | refresh-url> [--auto] [--single]"
---

# /generate-content

Read before writing (every time): `infra/references/writing-rules.md` (the method), `infra/references/writing-for-citation.md` (what AI engines cite), `infra/references/tropes.md`, `clients/<slug>/knowledge/client-profile.md`, `rules.json`,
`config.json` → `content_structures.<type>`, `brand.voice`, `design-guideline.json`, the plan row / `brief.md`, and anything relevant in
`clients/<slug>/input/`. Client rules beat the house rules.

**Style of record (required when present):** `clients/<slug>/knowledge/style-of-record.md` fixes the tone, the page structure and the
Key takeaways rules, and names the reference pieces to read in full before writing (the client's best published pages). Every
new piece and refresh matches it; writers get it in their brief and the judge scores `client_fit` against it. Facts, positioning and
terms still come from `client-profile.md` and `facts.json`. If a client has no style-of-record yet, create one from its first approved
pieces and ask the operator to confirm it.

**Client answers and meeting notes are required reading, not optional:** every file in `knowledge/client-feedback/source-material/`
and `knowledge/meetings/source-material/` (or their originals in `input/<date>/`). Newest wins where they disagree; items marked
"confirm" or "internal only" in `client-profile.md` never go into a page as fact. Pick the byline from the profile's authors-by-type
table. Client facts come from `knowledge/facts.json`: use only `public` facts, add `"fact_id"` to their `fact_ledger` entries,
and check with `python infra/scripts/facts.py <slug> check <dir>` (also run inside `assemble_content.py`). If a client answer or meeting note is newer than `client-profile.md`'s matching section, stop and fold it into the profile
first (dated), then write.

For several topics, run one subagent per topic in parallel (max 4 at a time), each given this file, the paths above and its one brief.
Each writes only inside its own content folder. Writer subagents run on the strongest available model (`model: "opus"`).

## Quality bar (every draft, no exceptions)
A draft that passes the lint but reads as a chain of flat statements is a failed draft. Before hand-back all of these are true:
1. **Sentences a practitioner would say aloud** (writing-rules §4b): concrete actor as subject, each sentence tied to the last,
   the term named once per paragraph then referred back to, varied openings and lengths, no "It depends" openers.
2. **Researched and data-rich:** the SERP and AI-answer review is in research.json, every figure is in the fact ledger with two
   sources, and each number is followed by what it means for the reader.
3. **Something the top results do not have** (≥2 `original_elements`, one in the first 150 words), named against the specific
   pages in `competitor_gaps`.
4. **Concrete examples where they help a decision:** use a named case with sourced results or introduce invented inputs in plain
   language. Give each section the inputs it needs even when it reuses a case from earlier.
5. **Tables with phrase cells** (2 to 8 words, no full stop, no repeated row label) including "where it wins" and "main risk".
6. **Diagrams and visuals:** cover, at least one diagram of the mechanism, at least one table or chart of sourced data; more
   when the structure's `visuals.min_in_content` asks. Diagram labels are phrases.
7. **Answer-first structure** and every `jtbd_questions` entry answered.
8. **No slop:** nothing from `tropes.md`, no sentence that describes the page itself, no neutral both-sides filler.
9. `prose_check.py` PASS and the rubric in `references/quality-rubric.md` at 80 or more with no line under 6.
10. **Consistency read** (writing-rules §4c): one framing
    and count held from short answer to CTA, every count adds up on the page (overlaps, remainders and bases named), no leftover
    bucket hiding a real case, no two statistics sharing a number unnamed, takeaways agreeing with the body, no point made twice,
    list items matching their lead-in, one voice. Original research carries a method line (source, capture date, device, country).
    The client's business model (who pays whom, the base of every share, compliance rules, partners) is taken from `facts.json` and
    `client-profile.md`, never paraphrased into shorthand. Read each question section and each excerptable block on its own.
    Resolve missing referents, definitions, example inputs and comparison groups in the section where the reader needs them.
    Run the [context review](references/context-review.md) before scoring the final draft. Record results in
    `editor_pass.context_review` and check the rendered page after assembly.

**Client review comments:** before revising a draft the client has reviewed, read their comments (a file they sent, saved in
`input/`, or comments the operator pastes in). Save the ones that change a fact or a rule to
`knowledge/client-feedback/<date>_review-comments.md`, update `facts.json` (with `stale` wordings) and run `facts.py <slug> impact`,
then add any lasting lesson for this client to its `rules.json` or `client-profile.md` so the next draft does not repeat it.

## Folder
`clients/<slug>/output/content/draft/<YYYY-MM-DD>_<topic-slug>/` (today's date). If the topic has a `plan/` folder, move it with `python infra/scripts/workflow.py <slug> <folder> --from plan --to draft` and
rename it to today's date. Inside: `content.md`, `research.json`, `sources/` (saved source pages, git-ignored), `images/`, `data/`
(reports only), `content.json` and `preview.html` (generated). **Write to disk as you go** (research.json first, then content.md section by section).

## Refresh mode (folder holds `refresh-brief.md` + `current.md`, made by /refreshes)
Edit the existing post; do not rewrite it. Start `content.md` as a copy of `current.md` and change only what the brief lists:
replace each outdated fact with its verified update (both sources go into `fact_ledger` and `sources/`), remove what the brief marks
for removal, add the gap sections where they fit the reader's order, fix links. Everything in the brief's **Locked** block stays
word for word: URL, slug, H1/title, every existing heading and its order, author/byline, `published` date, meta title, meta description
and company-context wording (see `/refreshes` §0). Only the "Needs approval" items the brief marks as approved may change. Keep structure,
images and voice; set `last_updated` to today only when a fact, section or removal changed. Re-check every other figure in the post
with `trace_figures.py`; a figure that no longer traces is updated or cut. Write `changes.md` listing each change as
Section · Before → After · Sources, which the hand-back summarises. All gates in §4 apply; the length band may be exceeded only by
the added gap sections. If the post has no `## Key takeaways` section, add one (style-of-record rules) and rewrite
any takeaway the refresh changed.

## 1. Research (writing-rules §1–2). Save into research.json as you go
- **Page angle (2026-11-16).** Copy `angle`, `product_job` and `entry` from the plan row / `brief.md` into research.json at the top level,
  word for word, and build the page on them: the angle is the argument every section makes, the product does `product_job` in a core
  section headed "How <product> does <job>" (reports: "What this means for <reader>"), entered where `entry` says, never only at the end.
  Name `structure_fields.client_section` (that H2) and the `cta`. A value still reading `FILL: ...` is a gap the planner left: fill it
  from `config.json` `product.lens` / `product.does_reader_job` and the client's own pages, or ask; it never reaches the page.
- Top-ranking pages for the primary keyword (WebSearch + WebFetch the top 5–8): structure, tone, example framing, formula and data
  presentation, what they all say (the consensus layer), gaps. Record which techniques to adapt in the client's style.
- What AI answers cite for the question (latest eval run if any; otherwise check Perplexity / Google AI Mode results while researching).
- `jtbd_questions`: every question the reader has before, during and after this decision (Semrush questions, PAA, Reddit/forums, the
  client's `input/` sales or support notes). Each maps to a section or FAQ entry.
- `competitor_gaps` and `original_elements` (≥2), one of which appears in the first 150 words.
- Primary sources only for facts. Save each page you quote or take a number from into `sources/` as text (curl or a verbatim WebFetch
  excerpt labelled with its URL and date).
- `fact_ledger`: one entry per fact in the shape of the "Executable evidence and approval contract" below (`claim`, `value`,
  `evidence: [{file, excerpt, origin, retrieved_at, url}]`, `review: {reviewer, decision}`). Two independent origins that each state
  it, read by you. Client's own data: `"own_data": true` with the file in `input/`. Our own analysis: `"own_data": true` with the script in `data/`.
  Anything else: cut it from the draft. Never "not sure", "N/A", "reportedly".
- `client_data_requests`: facts only the client can confirm (their results, customer names, quotes). These go to the client, not into the copy.
- **No placeholders, ever.** Fill a gap with the client's own published or confirmed data (`knowledge/site/pages/`, `input/`), or remove
  the point. The published page never shows a gap marker. (This is about the PAGE. A `FILL: ...` placeholder in a plan row, brief
  or config field is a visible "fill this" for the operator, and `content_lint` warns while one is still in research.json.)

## 2. Draft `content.md`
Front matter (all required unless empty is truthful): `title`, `meta_description`, `slug`, `url` (from `rules.url_pattern` or
`config.website.url_patterns`), `content_type`, `target_keyword`, `secondary_keywords`, `search_intent`, `jtbd`, `cluster`, `author`
(real person from the client; else the client's default author or brand name, never invented), `reviewer`, `published`,
`last_updated`, `cover_image`, `cover_alt`, plus every field in the type's structure that applies (e.g. `options`, `verdict` for comparisons;
`methodology`, `sample_size`, `period` for reports).

Certainty rules (the lint enforces the phrase lists in `rules.default.json` → `process_phrases` and `hedges`):
- **State the client's own facts in its voice.** "We work best with teams of at least 50 people", never "our homepage says",
  "as our docs state" or "our terms give". Name a source in the sentence only when it is a third party.
- **No research narration.** Never "we found", "the one rate we could find", "on <date> we checked", "no public data exists". Say what
  is true: "Pricing is quoted per project. As a benchmark, <named publication> reported in <year> ...".
- **No unprovable absolutes.** Avoid "the only", "the first", "best-documented", "no one publishes" unless a source states exactly that.
- **Client data is company data.** Facts from the client's answers or `input/` files are stated as the company ("We serve 200
  teams"), never attributed to a person who supplied them ("Sam says", "our Head of Product told us"). The author appears only in
  the byline.
- **No unsourced client lines.** A claim about the client with no public page or confirmed data in `input/` is cut.
- **Certain tone.** Every sentence reads as known fact. Precise source wording inside a quotation (e.g. "approximately") is fine.

FAQ recall rule: besides the general questions readers ask (PAA, forums), include 1–2 questions whose honest answer naturally
features the client's differentiation (`config.product.differentiators`, confirmed client data). Phrase them as a reader's real
question about the category ("How long does setup take?", "Who owns the data if we leave?"), never as "Why choose
<client>?". Answer the category question first in one sentence, then state the client's fact plainly in its voice ("Setup takes
one day"). One mention of the client per answer, no superlatives, no sales language, only verified data. Keep the FAQ inside the
client's `faq_questions` range.

**Key takeaways (every page, blocking in the lint):** after the short answer and byline, a `## Key takeaways` section of 5 to 7 bullets
that summarise the whole page, one per main section in page order. Each bullet is one stand-alone sentence of at most 35 words (no
This/It opener) stating a key pointer: the conclusion or the action, never the proof. No figures, no links, no source names or
attributions ("per X", "as X describes"); the evidence stays in the body. It is excluded from the length band. Write it last.

**No "Key numbers" list.** Figures appear inside the sections that use them, with their source; never as a separate list (blocking).

**Name the exact exchange.** Whenever money, credit or attention changes hands, say who pays whom and with what: real money,
store credit, loyalty points, a free trial, an ad view or a placement an advertiser pays for. Verbs such as "buy", "pay", "spend"
or "attention" on their own are vague when the page contrasts more than one currency or payer (paying with points is not paying
with money); qualify them every time the difference matters to the reader.

Body: follow writing-rules §3, the style of record and the type's `body_blocks` in order. Short answer and Key takeaways first, question-led H2s with ≤35-word
opening answers, the table for comparisons/guides, "when X is the wrong choice", FAQ, CTA, numbered Sources. Internal links: ≥3 to
real URLs from `site-inventory.json` (pillar + siblings) with descriptive anchors. Write as the client ("we" = the client).

**Competitor claims:** a price, plan or feature claim about another company is checked on the RENDERED page
(`node infra/scripts/fetch_rendered.mjs`), not raw HTML: a pricing page's raw HTML can hold old fallback prices that its script
overwrites, so a page built from the raw HTML states a wrong price as fact. Also never list a feature as missing from the client's
product without reading the client's own pricing/feature page for it.

**Reports:** data scripts identify themselves honestly (no browser User-Agent) and read each source once, paced; a site that
refuses (429/403) is left out and named in the Methodology, never retried under a disguise. Prefer openly licensed downloads
(government/open datasets, CC BY). Before quoting, scan the series for anomalies (repeated values, breaks, revisions) and state
them under limits; no finding may rest on an anomalous point. Chart `note` lines carry no source text unless the dataset licence
requires attribution on the chart (e.g. CC BY); the caption under the image credits the source.
Put the dataset(s) in `data/` (from `input/`, GSC/GA4 exports, or a public dataset you download and cite) and an analysis
script `data/analysis.py` that prints every number used. Run it; quote only its output. Methodology section = source, sample, period,
method, limits of the research.

## 2b. Two candidates, one blind judge (default; skip only with `--single` or when the operator asks to save usage)
Research is done once (§1). Then two writer subagents each write the full `content.md` from the same research.json, sources and
brief, into `candidates/a/` and `candidates/b/`. Writer A leads with the argument (claim, reason, consequence); writer B leads with
the worked case or data. Both follow writing-rules §4b and must pass `content_lint.py` and `prose_check.py` themselves. A third
subagent, given only the two files, the brief and `references/quality-rubric.md` (not which writer wrote which), scores both and
names the three best passages of the loser. The judge also reads `style-of-record.md` and its reference pieces and scores `client_fit` on how
closely tone, structure and takeaways match them. For pages carrying `angle` / `product_job` / `entry` (rubric v2, 2026-11-16) the judge
also reads those three fields and `config.json` `product.lens`, and scores `client_spine` (rubric line 11): is the angle the spine of the
page or a section at the end? It is judged on argument and placement, never on how often the product is named. Keep the winner as `content.md`, graft those passages where they fit, and record both
scores in research.json → `candidate_scores`. Below 80, or any line under 6: rewrite the weak sections and judge again (max 2 rounds).
The losing candidate stays in `candidates/`. With `--single`, write one draft and score it yourself against the rubric.

## 3. Visuals (code-rendered, on-brand; no image APIs)
- **Cover** (required): write `images/cover.json` and run `node infra/scripts/render_visual.mjs images/cover.json images/cover.png --client <slug>`
  (builder: `infra/scripts/cover.mjs`). Spec: `{"type":"cover","kicker":"<Type>","title":"<H1 or a shorter form>","highlight":"<2-3 word key
  phrase from the title, shown in the accent colour>","motif":{"kind":"...","items":[...]}}`. Make covers in a series look different:
  - **Pick the motif that draws this article's one idea**: `wallets` (revenue lines side by side, the last highlighted), `store` (a shelf of
    six reward tiles), `phone` (a game screen with a reward popping out), `coins` (a coin stack flowing into a reward), `orbit` (one hub,
    up to five options around it), `funnel` (narrowing stages), `flow` (a straight sequence), `compare` (columns), `bars`, `cards`.
  - **Layout, background and pattern** (`layout` split | split-flip | center | hero, `bg` gradient | deep | glow, `pattern` grid | dots |
    arcs | none) are picked from a hash of the title when left out. Before rendering, check the client's other covers in `output/content/`
    (`cover.json`) and set them explicitly if the auto pick repeats the previous cover's layout or motif. `variant: <n>` re-rolls the pick.
  - Title text on or off follows the client's `design-guideline.json` → `usage.covers` (`show_title:false` or `layout:"art"` for text-free).
  - The render prints the picked layout/bg/pattern; open the PNG and look at it (title fully visible, motif not cut off, one accent highlight).
- **In-content** (at least the structure's `visuals.min_in_content`): flowchart of the mechanism/process and a bar chart for sourced data.
  Tables go in the page as Markdown tables (the preview and most CMSs render them); never add an image of a table that is already in the text
  (blocking in the lint). Spec JSON per visual, or hand-write an
  SVG for anything bespoke, then render to PNG. The renderer exits 1 with a list of layout problems (clipped or overlapping text):
  fix and re-render until it prints OK. Open the PNG (Read) and look at it before using it.
- Embed as `![specific alt text, 5+ words](images/<file>.png)` followed by an italic caption line ending in its source:
  `*Diagram: <Client>*` or `*Chart: <Client>, data from <source>*`. Chart numbers also appear in the text or a table.

## 4. Gates (fix by rewriting, never by deleting what a check looks at, never by editing a check)
**A gate that fails a correctly sourced figure is a gate bug, not a content problem.** Do not round, reword,
drop sources or move source files to get past it (for example, rounding an exact listed figure or trimming the Sources list to
pass trace_figures). Leave the content right, raise an approval naming the false failure, and say so in the hand-back.
1. `python infra/scripts/content_lint.py <dir>/content.md --client <slug>`: PASS.
1b. `python infra/scripts/prose_check.py <dir>/content.md`: PASS. It lists each flagged sentence; rewrite those sentences
   (writing-rules §4b). Never pass it by padding, splitting sentences at random or moving text into lists.
2. `python infra/scripts/quote_check.py <dir>/content.md`: PASS (every 4+ word quote is verbatim in `sources/`).
3. `python infra/scripts/trace_figures.py <dir>/content.md -- <dir>/sources/*`: CLEAN (add `<dir>/data/*` outputs for reports).
4. Cannibalization re-check: `python infra/scripts/cannibalization.py <slug> <plan json>` (no new high risk).
5. Self-review against the top results: does the page shape match the intent? Is every JTBD question answered? Is the original
   element on the first screen? Any sentence that would make a sceptical reader doubt it?
5b. Editor pass (writing-rules §4a and §4b, mandatory): grammar, one term per concept (the `term_lock` in research.json, seeded
   from the client's glossary; it fixes which name is used, never how often), parallel phrase cells in tables / list items / diagram
   labels, a concrete subject in every sentence, the precise word, audience never shut out, every negative balanced in the same paragraph. Apply it to table images and diagram specs too, then re-render them.
   Write `editor_pass` into research.json. Rubric v2 pages (carrying `angle`) also answer `editor_pass.spine`: "Is the client's
   angle the spine of the page, or a section at the end?" in one or two sentences, naming the core section. The placement lines in
   `content_lint` (`client placement: ...`) are warnings to read here, not gates: fix the page, not the count.
5c. AEO structure (blocking in `content_lint.py`): at least 75% of content H2s are the reader's next question; the first sentence
   under every H2 answers it on its own (an AI engine lifts that sentence alone, so no "This/It" opener, at most 60 words); no
   section or H3 block over 450 words; `published` / `last_updated` are ISO dates. Every `jtbd_questions` item matches an H2, H3 or
   FAQ question (warning: fix it or say in the hand-back why a question is answered elsewhere).
5d. Structured data: `python infra/scripts/schema_build.py <dir> --client <slug>` shows the JSON-LD built from the page
   (Organization, Person author, Article/BlogPosting, BreadcrumbList, FAQPage, DefinedTerm for glossary). `assemble_content.py`
   builds it automatically; only put extra types in `research.schema_jsonld` (HowTo steps, Dataset for reports, VideoObject).
   The schema gate fails if a type the content type needs is missing.
6. Leak scan: no mention of AI, models, prompts, the harness, "draft", or our process anywhere a reader or crawler sees it
   (body, alt text, captions, JSON-LD, file names in images/).
7. `python infra/scripts/assemble_content.py <dir> --client <slug>` writes `content.json` and must exit 0.
8. `node infra/scripts/render_content.mjs <dir> --client <slug>` writes `preview.html` (PDF only if the user asked: add `--pdf`).
9. **Share for review:** `preview.html` is what the operator or client reviews (open it in a browser; it uses the client's
   colours and fonts from `design-guideline.json`). Add `--pdf` to the render only when someone asks for a PDF. Never upload or send
   the draft anywhere without the operator's yes.

## 5. Hand back (per topic, ≤8 lines)
Folder path, title, type, words, lint/quote/trace/assemble results, original elements, visuals made, `client_data_requests`.
Then suggest: review `preview.html`; when it is shared with the client, `python infra/scripts/workflow.py <slug> <folder> --from draft --to review`;
after client sign-off, `/publish <slug> <folder>`. Never move stage folders by hand. If a folder for the same slug already exists in
`draft/` or `review/`, update that folder (snapshot the old version inside it first) instead of creating a second dated copy.

## Executable evidence and approval contract (v2)

Before research, read `knowledge/README.md` and `knowledge/source-index.json` when present. Organized
`knowledge/*/source-material/` copies are private evidence, not verified facts or publishing artifacts.

`assemble_content.py` now enforces prose, evidence, editorial, structural JSON-LD, internal-link and contract checks.
Every fact-ledger entry needs `evidence` records containing `file`, an exact supporting `excerpt`, independent
`origin`, `retrieved_at`, and external `url` where applicable, plus `review: {reviewer, decision: "supported"}`.
Prefer folder-relative `sources/...` and `data/...` paths so stage moves preserve evidence links.
Two independent origins are required unless `own_data` is true. Syndicated copies of one study are one origin.
Derived claims also need `derivation: {inputs, formula, units, script, output}` with saved files and a reviewed calculation.
Do not fabricate evidence or a reviewer's sign-off to make a gate pass. Unreviewed material stays a draft.

Record `editor_pass: {reviewer, decision: "pass"}` and `quality_rubric: {score, dimensions}`. Dimensions are
`sentence_craft`, `expert_voice`, `research_evidence`, `information_gain`, `answer_structure`, `jtbd_coverage`,
`tables`, `visuals`, `client_fit`, `clean_gates`; weights are 2, 1.5, 1.5, 1.5, 1, .5, .5, .5, .5, .5.
Each dimension must be 6–10 and the matching weighted total must be 80–100. Rubric v2 (pages planned from 2026-11-16, i.e.
research.json carries `angle`/`product_job`/`entry`): add `client_spine` (weight 1.5, floor 6: below 6 is not shippable regardless
of the total), `editor_pass.spine`, and score = weighted sum / 11.5 x 10; `qa.editorial.rubric_version` records which rubric
applied. Do not compare v1 and v2 scores. These are editorial judgments,
not evidence of ranking, humanness, or future citations. Retain justified qualifications and uncertainty.

Use `workflow.py` for stage changes instead of moving files manually. Final approval requires a real reviewer
and the current artifact hash. Edits to content, evidence, rules, source inventory or checkers invalidate QA.
Existing legacy content needs reassembly and evidence review; never silently grandfather old passing flags.
CMS staging and publication are separate operations in `publication.py`, with exact-version human approval.
