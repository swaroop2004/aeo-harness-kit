# House writing method

Read by `/generate-content` before every draft. Client rules (`clients/<slug>/knowledge/rules.json`, `client-profile.md`) win over
this file. The method combines the strongest techniques from several open-source SEO/AEO writing skills with the evidence in
`writing-for-citation.md` and the patterns to avoid in `tropes.md`.

Examples in this file are made up to show the rule. They are not facts about any company; never copy them into a page.

## 0. The five non-negotiables
1. **Answer first, detail after (bottom-up).** The first screen holds the answer and the numbers that matter. Everything below explains,
   proves and qualifies it.
2. **Match the search intent exactly.** Look at what ranks for the target keyword. If the results are comparisons, write a comparison; if
   they are definitions, write a definition. One page, one primary keyword, one job.
3. **Answer every question the reader has (JTBD).** Before outlining, list the jobs-to-be-done questions a reader in this situation asks
   (before, during and after the decision). Each becomes an H2/H3 or an FAQ entry, or links to the page that answers it.
4. **Hold something the top results do not.** Name at least two "information gain" elements before drafting (section 2).
5. **Every fact is verified twice or left out.** No number, quote, name or claim without two independent credible sources that agree, or
   the client's own confirmed data, or our own analysis of data on disk. Unverifiable means omitted, never hedged.

## 1. Research before writing (in this order, saved as you go)
1. **SERP + AI-answer landscape.** WebSearch the exact keyword and 2 variants. WebFetch the top 5 to 8 results. Note per page: structure,
   word count, unique data, what is missing or outdated, date. Record how each result speaks to the reader, introduces examples,
   lays out formulas or comparisons, and connects numbers to decisions. Use the useful techniques in the client's voice. Note which sources AI answers cite for the query (eval data in
   `output/evals/` if available; otherwise Perplexity/Google AI Mode results seen during research).
2. **Consensus layer.** Write down the 5 to 10 points every top result repeats. Restating them is table stakes, not value.
3. **Questions.** Semrush questions + People Also Ask + Reddit/forum threads + the client's sales/support questions in `input/`.
   Group them by job stage; these drive the outline and the FAQ.
4. **Primary sources.** Prefer the platform's own docs and policies, official statistics, filings, peer-reviewed papers, the vendor's own
   pages. Never cite a content-marketing blog for a number. Save every page you quote or take a figure from into `sources/` as text.
5. **Fact ledger.** Every claim with a number goes in `research.json` → `fact_ledger` with ≥2 source URLs that each state it (or
   `own_data: true` with the file). Mark `status: verified` only after reading both. Claims that fail are cut from the draft.

## 2. Information gain (pick ≥2, put one in the first 150 words)
- **The missing option or row:** a choice, criterion or risk the ranking pages leave out (a "Main risk" row in a comparison table;
  the third option nobody compared).
- **Primary-source rule nobody quotes:** a policy or doc line that changes the decision (a platform policy that bans a common tactic).
- **Evidence-quality rating:** rate how strong each option's evidence is, stated as fact about the evidence, never as our search
  ("Open rate is the only standard measure; revenue impact needs a separate study"), not "the one study we could find".
- **Counter-narrative with evidence:** where the "best practice" fails, and when.
- **Proprietary data:** the client's own numbers (confirmed), or our analysis of a public dataset (keep the script with the draft).
- **A test or decision procedure** the reader can run ("ask these four questions when a vendor shows a lift").

## 3. Page skeleton (adapt to the content type's structure file)
1. **H1** in the reader's words (the query or the question).
2. **Short answer** blockquote directly under the H1, 40 to 70 words. Its first sentence answers the H1 completely. Glossary pages open
   "<Term> is ...". Comparisons state the verdict ("Choose X when ...; choose Y when ..."). Where the renderer supplies
   the label, write just the answer in the blockquote and confirm that the rendered page displays the label once.
3. **Key takeaways** (5 to 7 bullets, after the byline): the page's key pointers in plain words, one per main section. No figures,
   no sources, no links, no attributions; numbers and proof live in the body. No separate "Key numbers" list.
3b. **Name the exact exchange.** Whenever money, credit or attention changes hands, say who pays whom and with what: real money,
store credit, loyalty points, a free trial, an ad view or a placement an advertiser pays for. Verbs such as "buy", "pay", "spend" or
"attention" on their own are vague when the page contrasts more than one currency or payer (paying with points is not paying with
money); qualify them every time the difference matters to the reader.
4. **Sections as questions.** Each H2 is the next question the reader asks. Its first sentence (≤35 words) answers it on its own,
   quotable without context. Then evidence, examples, the trade-off. 100 to 250 words per section.
   **Read each section on its own.** Open each H2 in isolation and read each takeaway, FAQ answer, caption and table as a separate
   excerpt. Name the metric, actor, comparison or customer group before interpreting it. Reintroduce a reused example by giving its
   name and the inputs needed for the local point. Use "For example, suppose…" for invented numbers and name the company and source
   for observed results. For a lift, name what changed, which group was measured and what it was compared with. Define gross and
   net revenue by stating which deductions the figure includes. For benchmarks, specify the revenue stream, population, time period
   and units, plus the platform or market when relevant. Explain what the reader can decide from the comparison.
5. **Comparison table** for any page that weighs options: options as columns; rows include cost/effort, who pays/what you get,
   **where each option wins**, **main risk**, evidence quality. Short row labels. Never write "the table above/below".
6. **"When X is the wrong choice"** section on any page that recommends the client's product. Honest limits build trust and get cited.
   Frame it by the reader's goal ("If your only goal is the widest reach this week, paid ads come first"), never as a flat verdict, and
   balance every limit in the same paragraph with what the reader gains or misses, plus the way round it when one exists (§4a.6, §4a.7).
7. **"X wins when ..."** closing line per option section: a self-contained conditional answer.
8. **Visuals:** cover + the structure's minimum in-content visuals (flowchart of the mechanism, bar chart of sourced data).
   Tables are embedded as Markdown tables, never repeated as an image of the same table. Chart data is also stated in text.
   For a metric formula, show both named inputs, the operator, the result and its unit. Place the diagram beside the formula and
   use the same values as the adjacent example. Keep the formula in text and give the diagram alt text with the calculation.
9. **FAQ** of real questions not already answered above (4 to 8). Each answer stands alone in 2 to 4 sentences.
10. **CTA** in the client's voice, tied to the job the reader came with. One primary CTA; optional one mid-page after the first proof.
11. **Sources** numbered list: publisher, title, date, URL.

## 4. Voice
- Written as the client, on the client's site: "we" is the client, "you" is the reader. Never refer to the agency, a writer, a draft,
  research methods we used, tools, AI or models.
- Plain and specific: name the platform, the format, the number, the source. Say what a thing is with "is".
- Cite third parties inside the sentence by naming the source: "Google's Search Central documentation says ...". No bracketed link after a claim.
  The client's own facts are stated in its voice ("We work best with ...") without naming its homepage, docs, terms or deck; the
  client's pages still go in the Sources list. No research narration ("we found", "we could not find") and no unprovable absolutes.
  No placeholders: fill from the client's own data or cut the point.
- Vary sentence length (lint checks rhythm). Prefer verbs to -tion nouns. Grade 8 to 10 readability for general audiences;
  practitioners can take more density, not more jargon.
- **Bold sparingly**: no bold-first bullets, no bold lead-in on every paragraph (the most common failure in AI-assisted drafts).
- No invented hypotheticals dressed as stories ("Picture a marketing manager ..."). Use a real, sourced example or a clearly labelled
  worked example with sourced inputs.
- At most one "X, not Y" correction per page. No reflexive lists of three. No closing paragraph that repeats the page.
- Avoid everything in `tropes.md` and the banned list in `content_lint.py`. Do not swap a banned word for a synonym: rewrite the sentence.
- Never "not sure", "N/A", "unknown", "reportedly", "it is believed". If we do not know, the sentence does not exist.
- Confident claims about the client's product need the client's own public statement or confirmed data. Do not promise outcomes
  ("will not cannibalise your existing sales") without evidence.

## 4a. Sentence craft, consistency and positioning
These are the reasons a draft gets sent back. Check every paragraph against them before the gates.

1. **Grammatical, natural English.** Every sentence has a clear subject and verb and reads aloud as a native editor would write it.
   No telegraphic fragments in body text ("A dashboard the team opens.", "Picks the plan."), no stacked noun phrases, no sentence
   that needs re-reading. This applies to prose only. Table cells and diagram labels are short parallel phrases, never full
   sentences (§4b.5).
2. **One term per concept, all the way through.** Before drafting, write a `term_lock` in research.json: the one name for each
   concept the page uses (from the client's glossary in `client-profile.md` if it has one). Once the page says "usage-based pricing",
   it keeps saying "usage-based pricing", not "metered billing" or "pay-as-you-go" two paragraphs later. A second term is
   allowed only when the page defines how the two relate ("Metered billing is how usage-based pricing is charged"). Define each key
   term on first use. Use full entity names ("the Acme scheduler", "Google Analytics 4"), never "a company" or a bare "it" across paragraphs.
3. **Parallel structure in tables, lists and diagrams.** Every cell in a column answers the same kind of question in the same form.
   If one column header is a question, all are questions; if not, none are. If a column is "Where it sits in the buyer journey",
   every value is a journey stage, never an action; if a column holds actions, every value starts with a verb.
   Row labels share one grammatical form. Same for list items and flowchart steps.
4. **Context-rich, specific sentences.** Every sentence carries a concrete entity, place, actor or number. Replace vague fragments
   with the full idea: "A dashboard the team opens" becomes "A dashboard the support team opens at the start of each shift"; "Picks
   the plan" becomes "Chooses a plan from the pricing page and starts the trial". Ask of each sentence: who does what, where, and why
   does it matter? If it cannot answer, rewrite or cut it.
5. **The precise word for the context.** Choose the word a practitioner in this field would use: "proof" over "evidence of results",
   "KPIs" over "what it is judged on", "churn" over "people leaving". Diagram titles and table headers name the thing exactly; a reader
   should understand them without the body text.
6. **Never shut out part of the audience.** When stating the client's best fit (a team size, an industry, a market), state it as
   where results are strongest, then say plainly who else can use it. Example: "It works best for teams of 50 or more, but smaller
   teams can start on the free plan." Only state a hard limit when it truly blocks use, and then say what would remove it.
7. **Balance every negative with the outcome the reader would miss.** Any sentence that argues against adopting the client's product
   gets, in the same paragraph, the benefit the reader gives up and any workaround. Example: "A spreadsheet is the better first choice
   if you only track a handful of projects. You give up automatic reminders, which most teams add once deadlines start slipping."
   Stay truthful: the balance must be a verified fact about the product, never a promise.
8. **Know the client's model before writing about it.** Read the client's glossary, how-it-works and positioning notes in
   `client-profile.md` and the confirmed answers in `input/`. Describe the product the way the client does (their mechanism, their
   payer, their terms). Do not place the client inside a category or next to an example the client would not recognise; if a
   comparison example needs explaining to be understood, explain it in a full sentence or drop it.
9. **Paragraph and section hygiene:** one topic per section, paragraphs of 3 to 5 sentences, a logical connector between paragraphs
   (no semantic jumps), every core claim followed straight away by its proof, at least two named edge cases or "when this does not
   apply", and a closing line that answers the opening question.
10. **Compare like with like.** When a sentence, list or table gives what each option delivers, every option gets the same kind of
    value: if the others are outcomes (reach, sign-ups, revenue), the client's option gets an outcome too (e.g. retention), never a
    mechanism ("real-time sync"). A "campaign goal" row holds real goals, never a means. A column labelled as a location holds only
    locations, including for the client's option.
11. **Proof must fit the claim.** Cite only evidence that supports the point being made. Do not pad a row or a claim with a
    tangential source (a third party's annual filing as "evidence of results"). Label proof columns plainly: "KPIs" or "Proof".
12. **Say who pays whom, exactly.** On any page about the client's business model, state which side pays the client and which side
    the client pays. Never imply a side pays when it does not (e.g. "you pay us" addressed to a reader who receives a revenue share).
13. **Define the offer by who it serves, not who it excludes.** A definition such as "revenue from customers who never upgrade" shrinks
    the audience; say what it unlocks for everyone, then name the segment it adds.
14. **Editor pass.** After the gates pass, read the whole page once as a sceptical native-English editor: mark each sentence that is
    vague, ungrammatical, uses a second term for a locked concept, or breaks parallel structure, and rewrite it. Record the pass in
    research.json → `editor_pass` (count of sentences changed and the term_lock used).

## 4b. Write like a practitioner, not like a list of facts (overrides §4a where they conflict)
Drafts that pass every gate can still read as stiff: every sentence a flat subject-verb statement, the locked term repeated in
sentence after sentence, paragraphs opening on vague subjects, and table cells that are full sentences restating their row label.
`prose_check.py` gates these; the rules below are how to pass it by writing well.

1. **A paragraph is an argument, not a pile of facts.** Claim, then the reason or proof, then what it means for the reader's
   decision. Each sentence leans on the one before it (because, so, which means, but, for example). If the sentences of a paragraph
   can be shuffled without loss, rewrite it.
2. **The subject of a sentence is someone or something that acts**: the team, customers, Google, the billing system, the ad network.
   Never an abstraction pointing backwards: "That one difference shapes everything else", "The data differs more than the work",
   "The timing differs as well", "The reason is the buyer". Say the thing: "Paid ads pay back faster than SEO: ...".
3. **Name the term once per paragraph, then refer back to it** ("it", "they", "the format", "these plans"). The term lock decides
   *which* name is used, never how often. The same phrase in three sentences running is a fail. So is a paragraph in which
   every sentence starts with the product or category name.
4. **Vary how sentences start and how long they run.** Most sit between 12 and 22 words; roughly one in ten is short (8 words or
   fewer) and lands a point; some run past 25 words because they carry a claim together with its reason. Never open two
   consecutive sentences with the same words. Join two short related statements with the word that relates them.
5. **Tables and diagrams hold phrases, not sentences.** A cell is 2 to 8 words, has no full stop, and never repeats its row
   label or column header. "Who pays | Advertiser, per click", never "The advertiser pays for each click."
   Cells in a row share one form (§4a.3 still applies). If a cell needs a sentence, the point belongs in the body text.
6. **Answer with the answer.** Never open with "It depends", "It can" or "Yes and no". Put the condition inside the answer:
   "On mobile, yes: ...; on desktop, the older layout converted better."
7. **One figure, one meaning.** Follow each number with what it changes for the reader. Do not chain more than two figures in
   a sentence or cite the same report three times in a paragraph; a series of figures goes in a table or chart, and the
   prose states the one conclusion to draw from it.
8. **Show it with a case.** Each main section carries a named company, a named company's own words, or a worked example with
   sourced inputs (labelled as a worked example). Arithmetic the reader can check counts as original material.
9. **Take a position a practitioner would take.** "Start with the free plan." "Do not read results before day 30." State the
   recommendation, then the condition under which it flips. Neutral surveys of both sides read as filler.
10. **Read it aloud.** A sentence you would not say to a colleague across a desk gets rewritten. So does any sentence that
    explains the page itself ("The rest of this guide answers ...", "Four numbers frame the decision").

Before and after (made-up examples):
| Stiff | Rewritten |
|---|---|
| "The data differs more than the work." | "Setup takes a day for all three. What you learn afterwards is where they part ways." |
| "It depends on the platform." | "On mobile, yes. On desktop, the older checkout still converted better." |
| "The timing differs as well. Paid search returns most of its value in the first week, while SEO keeps earning for months, so paid search pays back faster and SEO keeps earning for longer." | "Paid search also pays sooner. Most of its value arrives in the first week, while an SEO page keeps earning for months. If you need leads this month, paid search is what pays the bill." |
| Table cell: "The customer fills in a short form on the website." | "Fills in one short form" (phrase, no row label, no full stop) |

## 4c. Internal consistency and numbers that add up
Most client review comments are not about style but about a page disagreeing with itself or with the client's business. Before
hand-back, read the page once only for these, top to bottom, and fix every hit:
1. **One framing, held to the end.** If the page counts things (revenue lines, steps, options), the count and the names are the
   same in the short answer, the body, the table, the takeaways and the CTA. Sub-types sit under their parent, never as peers
   (annual and monthly billing are kinds of subscription, not separate revenue lines). Failure: intro says two options, a later
   section says "a third", the table lists five.
2. **Every count adds up on the page.** When parts overlap, say so ("21 offer a free trial and 20 a free plan (6 offer both)"). When a
   list names only some members, name the rest or say how many are left. When the base shrinks, say why once ("63 of the 85 tools
   with a public pricing page; the other 22 quote on request").
3. **A leftover bucket never hides a real case.** Before writing "other", "neither" or "none", check what is in the bucket; if it
   shares a cause, name it.
4. **Two statistics never share a number unnamed.** If two different counts are both 34, name each one fully every time it appears.
5. **Body and takeaways agree.** Re-read each takeaway against the section it summarises; a takeaway that says "adds new buyers"
   next to a section that says "adds no new buyers" is a contradiction a client will catch.
6. **Say a point once.** No near-duplicate sentence in two sections. Keep it where the reader needs it.
7. **Lists match their lead-in.** If the sentence says "three things: a login, an integration and a price", the items are
   labelled exactly that, in one style ("Label: description").
8. **One voice per page.** Guides for a buyer say "the team"; pages addressed to the reader use "you". Never switch mid-page.
9. **Mixed claims get split.** "Works best for teams of 50+, and any team can use it" reads as a contradiction; split it into
   "who can" and "who gains most".
10. **Visuals follow every text fix.** The facts gate reads only the page text, never the labels inside charts and diagrams. After a
   fact or framing change, open every image spec (`images/*.json`, `*.svg`) and grep it for the old wording, then re-render.

### Original research
- Put a one-line method note under the byline: data source, capture date, device/platform and country, and that the chart or data
  changes over time. A count without a date is not reproducible.
- Four or more statistics never share one sentence; split it or let the chart carry them.

### The client's business model is a fact, never a paraphrase
- **Who pays whom** for the client's product comes from `facts.json` word for word in meaning (see "Name the exact exchange" in the
  skill). Shorthand such as "customers pay" is wrong when the cost is actually shared between two parties; record wrong shorthand as a
  `stale` wording in `facts.json` so the facts gate blocks it.
- **Name the base of every share or rate.** "A 20% revenue share" vs "20% of the profit" are different claims; if the
  client has not named the base, use the neutral term and add a `client_data_requests` item.
- **Compliance lines are stated, not implied.** Where platform or legal rules matter, state the client's rule plainly. An FAQ that asks
  a yes/no question answers "Yes." or "No." first.
- **Retention or revenue lifts name the comparison** (control group, matched pairs) so a reader cannot read them as self-selection.
- **Partners are not competitors.** Before describing a vendor as a rival offering, check `client-profile.md` for partners (suppliers,
  prospects). Describe a partner only by the product the page compares and flag the framing for client review.
- **Timelines say what they cover.** "Live in one day" must say which step (account setup, not data migration and training).
- **Tables of fees or rules name their scope** (platform, country, date) when another platform or market differs.

### Word choice corrections clients often make
| Wrote | Use |
|---|---|
| "solve that gap" | "close that gap" |
| "pays only at the vendor's rate" | "pays off only when the vendor's rate is below ..." |
| "US companies can now reach customers" (based in the US?) | "companies can now reach US customers" |
| "Few tools stand alone. Across the list, 66 of the 73 tools that offer X also offer Y, which is 90%." (slogan opener, then the percentage tacked on at the end) | "Across the list, 90% of the tools that offer X (66 of 73) also offer Y." Lead with the headline figure, put the count in brackets, no ", which is X%" tail and no slogan sentence in front |
| "power users, the loyal core, a small group" (three groups?) | one term used everywhere: "paying customers" |

Add the client's own corrections to its `rules.json` or `client-profile.md`, not here.

## 5. Topical authority and cannibalization
- Every page belongs to a cluster in `config.seo.clusters`; it links up to its pillar and across to 2+ siblings, and the pillar links down.
- Before writing, run `cannibalization.py` for the primary keyword. If a live page or another draft already targets it: refresh that page,
  merge, or choose a distinct intent; never publish a second page for the same query.
- Use the primary keyword in the H1, the first 100 words, one H2 and the meta description; secondary keywords where they read naturally.
  Do not chase fan-out variants as separate pages.

## 6. Content-type notes
- **Comparison:** verdict first; table high on the page; say where each alternative (including competitors) wins; no competitor claims
  without a source on the competitor's own site or a neutral primary source.
- **Report (original research):** findings come from a script over data in the draft's `data/` folder or `input/`. State source,
  sample, period and limits in a Methodology section (about the research, never about how the page was written). Charts for each key
  finding. Never present third-party numbers as our research.
- **Glossary:** "X is" definition first; one worked example; links to the related terms and to the pillar.
- **How-to:** prerequisites, numbered steps with the expected result after each, troubleshooting.
- **Case study:** only confirmed numbers and verbatim quotes from the client with permission on file.
- **Refresh:** keep the URL; update facts, dates and sources; add the missing questions and the information-gain element;
  change `last_updated` only when the content changes.

## 7. Before hand-back (all must pass)
`content_lint.py` · `prose_check.py` (sentence craft, §4b) · `quote_check.py` · `trace_figures.py` · `assemble_content.py` gates (fact ledger, structure fields, visuals) ·
leak scan (no AI/process mention anywhere, including alt text, captions, file names visible to readers and the JSON-LD) ·
cannibalization re-check · intent check (does the page shape match what ranks?).
