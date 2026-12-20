---
name: validate
description: Health-check the whole AEO harness (dependencies, MCP servers, keys, folder structure, client configs, renderers, git, eval browser logins), explain every problem in plain words, and ask permission before fixing it automatically. Use when something misbehaves, before a big run, or when the user says "validate", "check", "is everything working", "fix the setup".
argument-hint: "[--auto] [--approve <id>]"
---

# /validate

## 1. Collect
- `python infra/scripts/check_env.py --json --mcp` (full check, includes MCP status).
- For every client: `python infra/scripts/validate_config.py <slug> --json`.
- Smoke-test the renderers (writes to `.harness/smoke/`, safe to repeat):
  - `node infra/scripts/render_visual.mjs infra/templates/smoke/stats.json .harness/smoke/stats.png`
  - `node infra/scripts/render_report.mjs infra/templates/smoke/report.json --client <first client> --out .harness/smoke/report.pdf`
    (skip if there are no clients).
- `python infra/scripts/content_lint.py infra/templates/smoke/good.md` must PASS and `.../bad.md` must FAIL (proves the gate works).
- `npm test` must pass (unit tests for gates, schema builder, facts, publishing, analytics; also runs in CI).
- For every client: `knowledge/README.md` and `knowledge/facts.json` exist (copy from `clients/_template/knowledge/` if missing)
  and `python infra/scripts/facts.py <slug> list` loads.
- MCP live probes (only for servers that report connected): one cheap call each.
  - semrush: a keyword overview for "seo".
  - gsc: list sites.
  - ga4: get account summaries.
  - clarity: `login-status` (it is fine for it to be signed out until the user needs Clarity data).
  A server that is "connected" but errors on the call counts as broken (usually credentials or missing property access).

## 2. Explain
Present a table: **Area · What's wrong · Why it matters · Fix · Can I fix it automatically?**. Plain language, no stack traces
(one-line error excerpt at most). Group passing checks into a single "All good" line.

## 3. Ask, then fix
- Interactive: one AskUserQuestion (multiSelect) listing the auto-fixable problems, recommended ones first:
  "Fix all (Recommended)", individual fixes, "Don't fix anything". Apply only what was chosen.
- `--auto`: create one approval per fix with
  `python infra/scripts/approval.py create --skill validate --title "<fix>" --explain "<what happened + why>" --action "<command>" --resume "/validate --approve {id}"`
  and stop.
- `--approve <id>`: read it with `approval.py show <id>`, apply exactly that fix, re-run the related check, then
  `approval.py resolve <id> done` (or `failed`).

Typical auto-fixes: `npm install`, `npx playwright install chromium`, reinstall claude-seo, re-download tropes.md, create `.env` from
`.env.example`, recreate missing client sub-folders, `setx` user env vars from `.env` (Google credentials;
never print a key), wrap `npx` MCP servers in `cmd /c` on Windows, restore a deleted harness file with
`git checkout -- <path>`, fill a missing `content_structures.<type>` from the template.
Never auto-fix: anything needing a sign-in, a key, a decision about client data, or a destructive git operation. Give exact instructions instead.

## 4. Re-check
After fixing, re-run `check_env.py` and show the before/after counts (ok / need input / failing).
