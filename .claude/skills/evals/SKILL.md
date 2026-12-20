---
name: evals
description: Measure a client's visibility in AI answers. Builds a prompt set across search intents (informational, commercial, comparison, transactional, brand) from Semrush keywords and the content plan, runs it on ChatGPT, Perplexity, Gemini, Google AI Mode, Claude and Copilot in a real browser (plus Semrush AI visibility data when the MCP offers it), and scores brand mentions, citations of the client's domain, rank among brands and competitor share of voice per engine and intent. Use for "evals", "AI visibility", "are we cited", "share of voice in ChatGPT".
argument-hint: "<client> [--engines chatgpt,perplexity,...] [--prompts N] [--attempts 3] [--reuse] [--auto]"
---

# /evals

Read first: `clients/<slug>/knowledge/client-profile.md` (positioning, competitive set of record, term lock) and `config.json` →
`competitors` (all sets: direct and content). Comparison prompts and share of voice use the competitive set of record; if the profile
names competitors that `config.json` lacks, add them to `config.json` before building prompts. Changing the competitor list on a
frozen benchmark means a new prompt-set version, not an edit in place.

## 1. Prompt set (`output/evals/prompts.json`, reused across runs so results compare over time)
If it exists and `--reuse` (or the user agrees), keep it unchanged. Add exploratory prompts to a separately versioned set; do not edit a frozen benchmark in place. Otherwise build
15 to 30 prompts (`--prompts N`) as real people ask AI assistants, in full sentences, without the client's name unless the intent is brand:
- **informational** ("how does X work", "what is X") from Semrush questions and cluster topics;
- **commercial** ("best X for Y", "top tools for ...") from high-value keywords;
- **comparison** ("X vs Y", "alternatives to <competitor>");
- **transactional** ("which X should I buy for ...", "X pricing for ...");
- **brand** (2 to 3: "what is <client>", "is <client> good for ...").
Weight toward the objective's intents. Shape: `[{"id":"p01","prompt":"...","cohort":"category","intent":"commercial","keyword":"...","volume":1300}]`.
Set `cohort` explicitly to `brand` or `category`; IDs have no grouping meaning. Preserve intent, locale, persona and business importance in the prompt record where known.
Show the list and let the user remove or add prompts (skip in `--auto`).

## 2. Semrush
If the Semrush MCP exposes AI visibility / AI SEO / LLM tracking tools, pull the client's and competitors' AI visibility, cited pages and
prompts for the same topics and save to `output/evals/<date>/semrush.json`. If it does not, say so in one line and continue.

## 3. Browser runs
`node infra/scripts/eval_browser.mjs --client <slug> --prompts clients/<slug>/output/evals/prompts.json --engines <list or all> --attempts 3 --account-state <logged-in|logged-out|unknown> --region <region> --locale <locale>`
- Runs use a dated directory with prompt/configuration hashes and a frozen `manifest.json`. Re-running identical inputs resumes captured observations. A custom `--run` must belong to this client's `output/evals/`; changed inputs require a new run.
- Preserve every independent attempt. Retries reuse the same engine/prompt/attempt identity; failed retries do not overwrite valid answers. Report sample counts and extraction failures separately.
- If an engine shows "blocked" (captcha or login wall), tell the user to run `node infra/scripts/eval_browser.mjs --login --engines <engine>`
  once, then re-run. If an engine returns "no answer found" for every prompt, its page changed: either fix its selectors in
  `eval_browser.mjs` (inspect the page with Playwright) or use a browser automation MCP (e.g. Skyvern) for that engine (navigate, type the prompt, extract
  the answer and links, append rows to `answers.jsonl` in the same format).
- Answers vary run to run; 3 independent attempts per prompt are the default. One-attempt exploratory runs must be labelled as such.
- Run one collector process per run directory to avoid browser profile and manifest write conflicts. Stream progress to the
  user (every few answers plus every failure). Use a visible browser, not `--headless`: headless runs hit ChatGPT's Cloudflare check
  and Google's "AI Mode is not available" page. Never try to get past captchas or bot checks.
- Without a login (checked 2026-11-10): ChatGPT, Gemini and Google AI Mode answer. Claude, Perplexity and Copilot need a one-time
  `--login`. Report which engines ran; never present engines that did not run as zero.
- Perplexity (checked 2026-12-15): logged out it answers about 3 questions, then shows "Sign in to continue"; clearing cookies or a
  fresh browser context does not reset it (the limit follows the network). Run it signed in (`eval_browser.mjs --login --engines
  perplexity` once, or any browser automation you use): fresh `/search?q=` load per question, wait for "Finished", read `.prose`, then click the **Links** tab and collect the external
  links (that list matches the page's "Sources N" count; the inline chips show only a few).

## 4. Score
Use the exact run directory printed by the collector. `python infra/scripts/eval_score.py <slug> <run-dir>` writes `scorecard.json`, then
`python infra/scripts/eval_kpis.py <run-dir> --client <slug>` writes `kpis.json` (per engine × explicit cohort: answers naming
the client, answers citing its sites, and own share of captured citation URLs). Unlinked chips are not citations or proof of quotation. Legacy cohorts inferred from intent or IDs are explicitly flagged as migrations. Then read the answers where
the client is mentioned and add `sentiment` (positive / neutral / negative + one-line reason) and the claim made about the client to
each per_answer row; note any **wrong** statement about the client (a fix for the content plan).

## 5. Report in chat
- Totals: mention rate, citation rate, average first textual mention order (not recommendation rank), valid samples and failures. Compare only matched prompt text/engine/attempt/surface configurations; disclose matched sample counts. Legacy runs without verified configuration have no comparative delta.
- Table per engine × intent (mention % / cited %).
- Share of voice: client vs each competitor.
- Top 5 prompts where competitors are cited and the client is not, with the domains AI cites: these feed `/plan-content`.
- Wrong or outdated claims AI makes about the client.
Save that summary as `output/evals/<date>/summary.md`. PDF only if the user asks.

First-party Google generative AI performance exports and Bing AI Performance exports are separate observations, with their source coverage and dates preserved. Consumer browser runs and API experiments must never be blended into one visibility score.
