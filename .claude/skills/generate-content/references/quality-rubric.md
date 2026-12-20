# Draft quality rubric (2026-11-10)

Used by the blind judge in `/generate-content` step 2b and for self-review. Score each line 0 to 10, multiply by the weight,
total out of 100. A draft is kept only at **80 or more with no line under 6**. The judge quotes one sentence as evidence per line.

| # | Dimension | Weight | 10 looks like | 4 looks like |
|---|---|---|---|---|
| 1 | Sentence craft | 2.0 | Every sentence is clear on first read, has a concrete actor as subject, and connects to the one before it | Flat statement after flat statement; vague subjects ("That difference shapes ..."); the same phrase in every sentence |
| 2 | Human, expert voice | 1.5 | Reads like a practitioner advising a peer: takes positions, gives the condition, no filler, nothing from `tropes.md` | Neutral survey; announces its own structure; could be about any product |
| 3 | Research and evidence | 1.5 | Every figure has two sources or is own data; each number is followed by what it means | Figures stacked three to a sentence; sources name-dropped without a point |
| 4 | Information gain | 1.5 | At least two things the top-ranking pages do not have (worked example, primary-source rule, decision test, own data), one in the first 150 words | Restates the consensus |
| 5 | Answer-first structure | 1.0 | Short answer under the H1; each H2 is the reader's next question and its first sentence answers it alone | Answers buried; headings are labels |
| 6 | Reader's job covered | 0.5 | Every `jtbd_questions` entry is answered or linked | Obvious next question left open |
| 7 | Tables | 0.5 | Cells are short parallel phrases; rows include where each option wins and its main risk | Cells are sentences that repeat the row label |
| 8 | Diagrams and visuals | 0.5 | Cover plus at least the structure's minimum; each visual shows a mechanism or data the text cannot; labels are phrases | Decorative or duplicates the table |
| 9 | Client fit and honesty | 0.5 | Positioning of record followed; limits stated with the way round them; no hype | Sales language or a claim the client would not recognise |
| 10 | Clean gates | 0.5 | `content_lint`, `prose_check`, `quote_check`, `trace_figures` all pass without workarounds | Any gate failing |
| 11 | Client spine *(rubric v2, from 2026-11-16)* | 1.5 | The page argues from the client's angle (`research.json` `angle`): a category term in the short answer, the product named in a core section that shows it doing the reader's job (`product_job`, entered where `entry` says); competitors judged against that angle with one honest "when X is the better choice" section | The client is a section at the end; the page is a neutral survey that could sit on any site; or the product name is repeated without doing the job |

Tie-break: the higher line 1 score wins, then line 4.

Apply the [context review](context-review.md) to the final draft before awarding a pass. A takeaway, answer or caption with an
unexplained referent or a section that relies on unstated example inputs needs revision even when the weighted total passes.

## Rubric v2 (2026-11-16): line 11 Client spine
- Applies to pages planned from **2026-11-16**, i.e. whose `research.json` carries `angle`, `product_job` and `entry` (copied from the
  plan row / brief). Older pages keep the 10-line rubric above, unchanged, until they are refreshed.
- v2 score = (sum of score x weight over all 11 lines) / 11.5 x 10, so the 60-100 scale and the old lines' relative weights are unchanged.
  Kept at **80 or more, no line under 6**. **Client spine below 6 is not shippable regardless of the total.**
- The editor answers in `editor_pass.spine`: "Is the client's angle the spine of the page, or a section at the end?"
- **Do not compare scores across 2026-11-16**: a v1 85 and a v2 85 are different measures. `qa.editorial.rubric_version` says which.
- Client spine is about argument and placement, never mention count: repeating the product name does not raise it.
