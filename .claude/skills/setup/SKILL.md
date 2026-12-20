---
name: setup
description: Install everything the AEO harness needs (Node/Python packages, Playwright Chromium, claude-seo, tropes.md, MCP servers for Semrush / Search Console / GA4 / Clarity, a private GitHub repo for your own work) and finish with a checklist of what is installed and what the user still has to provide. Use on first run, on a new machine, or when the user says "setup", "install", "get started".
argument-hint: "[--auto]"
---

# /setup

Goal: one command that leaves the harness ready, then a clear table: what is installed ✅, what needs the user ⚠️, what failed ❌.
Work from the repo root. Be idempotent: skip anything already in place. Explain each step in one plain sentence as you go.

`--auto` (headless run): no questions; anything that needs a decision becomes an approval request (`infra/scripts/approval.py`).

## Steps
1. **Baseline.** Run `python infra/scripts/check_env.py --json --quick` and read it. Missing system tools (Node, Python, git, gh, uv,
   Claude Code) cannot be installed silently: list them with their `fix` command and continue with the rest.
2. **Packages.**
   - `npm install` (playwright, marked), then `npx playwright install chromium`.
   - `python -m pip install -r requirements.txt` (safe YAML, JSON Schema validation, Google auth, requests, and Windows timezone data).
3. **claude-seo** (optional, third-party site-audit skills used by /onboarding and /audit; the harness works without them):
   - It is someone else's code, so ask first (in `--auto`, create an approval): show the repo URL
     https://github.com/AgriciDaniel/claude-seo and say it installs skills into `~/.claude/`. Only on a yes:
   - If `~/.claude/skills/seo/SKILL.md` is missing: `git clone --depth 1 https://github.com/AgriciDaniel/claude-seo.git infra/vendor/claude-seo`
     (or `git -C infra/vendor/claude-seo pull` if present), then
     `powershell -ExecutionPolicy Bypass -File infra/vendor/claude-seo/install.ps1` (Windows) or `bash infra/vendor/claude-seo/install.sh`.
   - Exit code 10 means the core installed but its Chromium step did not: note it as ⚠️ with the fix `/seo setup`.
   - Tell the user claude-seo's own `/seo setup` and `/seo google setup` are optional extras.
4. **tropes.md** (AI-writing patterns to avoid): if `infra/references/tropes.md` is missing or tiny, download
   `https://gist.githubusercontent.com/ossa-ma/f3baa9d25154c33095e22272c631f5a1/raw` to it. If that fails, WebFetch
   https://tropes.fyi/tropes-md and save the list.
5. **Keys file.** If `.env` is missing, copy `.env.example` to `.env`. Never print secret values back.
6. **MCP servers** are declared in `.mcp.json` (semrush, gsc, ga4, clarity). All are optional; the harness works without them, with
   less data. Claude Code asks once whether to enable the project's servers: tell the user to approve the ones they want.
   - **Windows only:** `npx` servers need a `cmd /c` wrapper. If `process.platform` is win32 and the `gsc` / `clarity` entries use
     `"command": "npx"`, change them to `"command": "cmd"` with `"args": ["/c", "npx", "-y", ...]` (same package and version).
   - `ga4` runs through `uvx`: if `uv` is missing, give the install command (`pip install uv` or https://docs.astral.sh/uv/).
   Run `claude mcp list` (it can take a minute) and report each:
   - semrush: needs OAuth once. Tell the user: in Claude Code type `/mcp`, choose **semrush**, choose **Authenticate**, sign in.
   - gsc / ga4: need `GOOGLE_APPLICATION_CREDENTIALS` (path to a service-account or OAuth `authorized_user` JSON kept outside this
     folder) and `GOOGLE_CLOUD_PROJECT`, set as **user environment variables** (MCP servers do not read `.env`). Give the exact steps:
     create a Google Cloud project, enable Search Console API + Analytics Data API + Analytics Admin API, create a service account and
     JSON key, add the service-account email to each client's Search Console property (Full user) and GA4 property (Viewer), then
     `setx GOOGLE_APPLICATION_CREDENTIALS "C:\path\key.json"` and `setx GOOGLE_CLOUD_PROJECT "<project-id>"`, then restart Claude Code.
     On Mac/Linux, add `export GOOGLE_APPLICATION_CREDENTIALS=...` and `export GOOGLE_CLOUD_PROJECT=...` to `~/.zshrc` or `~/.bashrc`.
   - clarity (optional): Microsoft Clarity heatmaps and behaviour data for /report; signs in through its own `login` tool.
7. **Trust the folder once.** Claude Code ignores `.claude/settings.json` permissions until the folder is trusted. If the user is
   running setup headless, tell them to open a terminal in this folder, run `claude` once and accept the trust prompt.
8. **AI engine logins for /evals** (optional but recommended): tell the user to run
   `node infra/scripts/eval_browser.mjs --login` once; it opens ChatGPT, Perplexity, Gemini, Google, Claude and Copilot one after
   another so they can sign in (or just close the window to use them logged out).
9. **Git + GitHub (protect client work).** Client folders hold confidential material, so they must only ever go to a PRIVATE repo.
   - If `origin` points at the public repo this harness was cloned from (any `origin` the user does not own), rename it so nothing
     can be pushed there by mistake: `git remote rename origin upstream` (updates can still be pulled with `git pull upstream main`).
   - If not a repo: `git init -b main`, then make the first commit of the harness files (never `.env`, `.harness/`, client `input/`).
   - If there is no `origin`: ask (or create an approval in `--auto`) whether they want a private backup on GitHub and for a name
     (suggest `aeo-harness-private`), then `gh repo create <name> --private --source . --push`. Requires `gh auth status` to pass;
     if not, tell the user to run `! gh auth login`. Never create a public repo for client work.
10. **Final report.** Run `python infra/scripts/check_env.py --mcp` and present one table grouped by area:

   | Area | Item | Status | What to do |
   |---|---|---|---|

   Then a short "You still need to give me" list (keys, sign-ins, decisions) in priority order, and the next step:
   "Run `/onboarding` to add your first client".

## Rules
- Never commit secrets. Never print key values.
- Do not modify anything under `clients/` during setup.
- If a step fails, show the error in one line, the likely cause, and the fix; keep going with independent steps.
