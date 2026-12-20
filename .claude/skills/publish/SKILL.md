---
name: publish
description: Take approved content live and start tracking it. Approves review → final with a named reviewer, builds a hand-off package (Markdown body, preview, JSON-LD, meta fields, images, posting steps) that anyone can paste into their CMS, and once the page is posted, checks the live URL, marks it posted, records the change for 28/56/90-day outcome reviews, submits the sitemap to Search Console and suggests internal links from existing pages. Use for "publish", "ready to post", "it's live", "mark as posted".
argument-hint: "<client> <folder> [--live <url>] [--date YYYY-MM-DD] [--change new|refresh] [--auto] [--approve <id>]"
---

# /publish

The harness never posts to a website or CMS by itself. It builds a **hand-off package** in the content folder, and a person posts it.
Every step that sends something out needs the operator's yes (CLAUDE.md rule 5); in `--auto` runs, create an approval with
`python infra/scripts/approval.py create ...` instead and stop.

## 1. Approve (review → final)
1. The folder must be in `output/content/review/`. If it is in `draft/`, show its gate results and ask whether to move it to review
   first: `python infra/scripts/workflow.py <slug> <folder> --from draft --to review`.
2. Run `python infra/scripts/assemble_content.py <dir> --client <slug>`. Every gate must pass (lint, prose, quotes, figures, evidence,
   schema, facts, links, contract). If one fails, stop and show what to fix; never edit a check.
3. Ask who approved it (a real person: the operator or the client's reviewer). Then:
   `python infra/scripts/workflow.py <slug> <folder> --from review --to final --reviewer "<name>" --hash <artifact_hash from content.json>`.

## 2. Build the hand-off package
- Show the operator: title, URL, target keyword, word count and schema types.
- Dry run first: `python infra/scripts/publish.py <slug> stage <folder> --dry-run`. On yes: `python infra/scripts/publish.py <slug> stage <folder>`.
  It writes `<folder>/handoff/` (page.md, preview.html, structured-data.html, meta.json, images/, HOW-TO-POST.md) and
  `publication.json` with stage `ready_to_post`.
- Tell the operator plainly: open `handoff/HOW-TO-POST.md`, post the page in the CMS, then run `/publish <slug> <folder> --live <url>`.
- Optional, for Sanity users only: `publication.py` can stage reviewed Sanity-native JSON (see `infra/docs/operations.md`). It needs a
  `SANITY_API_TOKEN` and the client's `integrations.sanity` settings, and every remote write needs `--apply` and a named approval.

## 3. It's live (`--live <url>`)
1. `python infra/scripts/publish.py <slug> live <folder> --url <url> [--date <published>] [--change refresh]`. It refuses unless the URL
   answers 200 with the page title, and records the change in `knowledge/outcomes/` so
   `python infra/scripts/outcomes.py <slug> --review-as-of <date>` lists the 28/56/90-day reviews.
2. Indexing: if the Search Console MCP is connected, submit the site's sitemap (`submit_sitemap`) and inspect the URL (`index_inspect`);
   report the result in one line. Never claim it is indexed until inspection says so.
3. Internal links: from `knowledge/site-inventory.json` and `knowledge/site/pages/`, find 3 to 5 existing pages in the same cluster or
   that mention the target keyword, and write `link-suggestions.md` in the folder (source page, the sentence, the anchor text, the new URL).
   These are suggestions for whoever edits the site; the harness never edits live pages.
4. Update `knowledge/content-plans/*.json` (status `published`, url) and run `python infra/scripts/facts.py <slug> index`.

## 4. Hand back (≤8 lines)
Stage, hand-off folder / live URL, outcome review dates, indexing result, link suggestions file, and the next step
(usually: nothing until the 28-day review; `/report` picks it up).
