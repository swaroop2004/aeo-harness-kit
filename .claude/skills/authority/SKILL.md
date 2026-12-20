---
name: authority
description: Plan the off-site work that makes AI engines and Google trust and cite a client (GEO beyond the client's own pages). Finds the third-party pages AI answers already cite for the client's topics (Reddit and Quora threads, review sites, YouTube, industry lists, news, Wikipedia/Wikidata), checks where the client is missing or described with outdated facts, and writes a prioritized action plan with drafts for the client to post. Never posts anything itself. Use for "authority", "off-site", "brand mentions", "digital PR", "get cited by ChatGPT", "Reddit strategy", "review sites", "entity", "knowledge panel".
argument-hint: "<client> [--focus reddit|reviews|lists|wiki|video|pr] [--auto]"
---

# /authority

AI engines build answers from pages they trust, and many of those pages are not on the client's site. This skill finds those pages
and plans how the client earns a fair place on them. It reads data and writes plans and drafts; it never posts, comments, emails or
edits anything outside the harness (CLAUDE.md rule 5). Every claim in a draft comes from `knowledge/facts.json` (`public` facts only).

## 1. Read first
`knowledge/client-profile.md` (positioning, competitive set, term lock), `knowledge/facts.json`, `config.json` (`competitors`, `brand`),
the newest `output/evals/*/scorecard.json` and `answers.jsonl` if any (read-only: the `citation_domains` and cited URLs per prompt),
the newest `knowledge/audit/*-technical.json` (`stale_fact_on_site`, `org_schema_missing` findings), and
`knowledge/competitors/watch-*.md`.

## 2. Find the third-party pages that matter
1. **Cited sources.** From the eval answers, list every cited domain and URL that is not the client's, with how many prompts cite it.
   Group by source type: community (reddit.com, quora.com), review/directory (g2.com, capterra.com, clutch.co, product hunt), video
   (youtube.com), list/"best X" articles, news and trade press, reference (wikipedia.org, wikidata.org), competitor sites.
   If there is no eval run, search the client's top 10 category questions (from the plan's `jtbd` and Semrush questions) on the web and
   note which third-party pages rank or are cited; say that this is a sample.
2. **Presence check.** For each source: is the client mentioned? Is it described correctly (compare against `facts.json`; superseded
   numbers are a finding)? Are competitors mentioned where the client is not?
3. **Entity check.** Organization JSON-LD on the home page with `sameAs` profiles (LinkedIn, Crunchbase, GitHub, YouTube, X);
   consistent name, one-line description and category across those profiles; Wikidata item (eligibility only: notability rules apply,
   never suggest creating a Wikipedia article about the client); Google Knowledge Panel presence.
4. **Own surfaces AI reads.** llms.txt, the About page, the docs site and any stale facts the technical audit found: these are fixed first,
   because they are the client's own and cheapest.

## 3. Plan
Write `knowledge/authority/<YYYY-MM-DD>-plan.md` and import the items into the backlog with
`python infra/scripts/opportunities.py <slug> --import <file>` using `action: "authority"` (or `"technical"` for own-surface fixes).
Each item: the source page, why it matters (cited by N prompts / ranks for X), the gap, the exact action, who does it (client team,
founder, PR), effort, and the evidence. Order: own-surface fixes, then correct-the-record on pages that already mention the client
with wrong facts, then sources that cite competitors and not the client, then new placements.
Scores are judgments, not forecasts (CLAUDE.md); say so in the plan.

## 4. Drafts (for the client to post as themselves)
- **Community answers** (Reddit/Quora): a genuinely useful answer to the actual thread question, disclosed affiliation in the first line
  ("I work at <client>"), no link unless it is the best resource, follows the subreddit's rules. Never write fake reviews, sockpuppet
  posts, or posts that hide who is writing; refuse those requests.
- **Review-site profiles**: the profile text from `facts.json` and the term lock; a list of customers the client could ask for honest
  reviews (the client chooses; we never write reviews).
- **List/PR pitches**: a short email to the editor of a "best X" article: what the client is, the one fact that earns a place, the
  `public` proof. Drafts only; the operator sends them.
- **Profile consistency**: one approved name, one-liner, category and description to paste into every profile, plus the `sameAs` list
  to add to `config.json` → `brand.same_as` (the schema builder then puts it on every page).
Put drafts in `knowledge/authority/<date>-drafts/`. Run `python infra/scripts/content_lint.py` on long-form drafts.

## 5. Hand back
A table: action, source, why (evidence), owner, effort. Then the three to do this week, and the next step (usually: the operator
sends drafts to the client; re-check with `/evals` after the next run).
