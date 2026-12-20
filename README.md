# AEO Harness

**An AI content operations kit for SEO, AEO (answer engine optimization) and GEO (generative engine optimization), run from
[Claude Code](https://claude.com/claude-code).**

It helps you get your website found in Google **and** cited in AI answers (ChatGPT, Perplexity, Gemini, Google AI Mode, Claude,
Copilot). You talk to it in plain English with slash commands such as `/onboarding`, `/plan-content` and `/generate-content`.
Behind each command is a written playbook plus checking scripts, so every page comes out researched, fact-checked and in your
brand's voice.

It works for one website (your own company) or many (an agency with several clients). Each website gets its own private folder.

---

## What it does

| Step | Command | What you get |
|---|---|---|
| 1. Set up | `/setup` | Installs everything and gives you a checklist of what is ready and what still needs you |
| 2. Add a website | `/onboarding` | Asks you ~10 quick questions (with suggested answers) and builds a profile: product, audience, competitors, brand colours and voice |
| 3. Learn the site | `/scan` | Crawls the website, records every page, watches competitors, pulls Search Console data |
| 4. Find problems | `/audit` | Technical SEO and AI-access audit: robots.txt for AI crawlers, llms.txt, schema, titles, thin or duplicate pages, internal links, speed |
| 5. Plan | `/plan-content` | A ranked table of pages to write or refresh: keyword, volume, search intent, the reader's question, cannibalization check |
| 6. Write | `/generate-content` | Research-heavy drafts: answer-first, every figure verified by two sources, structured data (JSON-LD), an on-brand cover and diagrams, and a preview page |
| 7. Publish | `/publish` | Approval with a named reviewer, a ready-to-paste hand-off package for your CMS, then a live-URL check and 28/56/90-day result tracking |
| 8. Measure AI visibility | `/evals` | Asks the AI engines your customers' questions and scores how often you are mentioned and cited, compared with competitors |
| 9. Report | `/report` | A weekly or custom-period PDF report from Search Console, GA4, Clarity and AI visibility runs |
| Keep pages fresh | `/refreshes` | Finds outdated posts (old facts, prices, missing questions) and updates them without changing the URL |
| Off-site authority | `/authority` | Finds the Reddit threads, review sites, lists and articles AI engines cite, and plans how to get mentioned there |
| Health check | `/validate` | Checks the whole setup, explains problems in plain words and offers to fix them |
| Git | `/sync` | Pulls updates and commits your work (to your own **private** repo only) |

Every draft must pass automatic gates before anyone reads it: a lint for AI-sounding phrases and missing structure, a
sentence-craft check, a quote check (every quote must appear word for word in a saved source), a figure trace (every number must
appear in a saved source), a facts check against your confirmed company facts, and a structured-data check.

---

## Before you start: what you need

**Required (free):**

| Tool | Why | How to get it |
|---|---|---|
| **Claude Code** | Runs the commands | Install from https://claude.com/claude-code (needs a Claude Pro/Max plan or an Anthropic API key) |
| **Python 3.10 or newer** | Runs the checking scripts | https://www.python.org/downloads/ (Windows: tick "Add python.exe to PATH" during install) |
| **Node.js 20 or newer** | Renders previews, covers, PDFs; drives the browser for AI checks | https://nodejs.org (the LTS version) |
| **Git** | Downloads this kit and keeps your work safe | https://git-scm.com/downloads |

**Optional (each one adds more data; everything still works without them):**

| Tool | What it adds | Cost |
|---|---|---|
| **Semrush** | Keyword volumes, difficulty, competitors, questions people ask | Paid Semrush plan |
| **Google Search Console + GA4** | Your real clicks, impressions, rankings and traffic | Free (needs a Google Cloud service account, steps below) |
| **Microsoft Clarity** | Heatmaps and behaviour data in reports | Free |
| **GitHub CLI (`gh`)** | Lets `/setup` create a private backup repo for your work | Free |
| **uv** | Needed only for the GA4 connector | Free: `pip install uv` |

Not sure if you have them? Open a terminal and run `python --version`, `node --version`, `git --version` and `claude --version`.
Each should print a version number.

---

## Install (about 10 minutes)

### 1. Download the kit

Open a terminal (Windows: **PowerShell**; Mac: **Terminal**) in the folder where you keep projects, then:

```bash
git clone https://github.com/swaroop2004/aeo-harness-kit.git aeo-harness
cd aeo-harness
```

(Or click **Code → Download ZIP** on GitHub, unzip it and open a terminal inside the folder.)

### 2. Start Claude Code in the folder

```bash
claude
```

The first time, Claude Code asks whether you **trust this folder**: choose yes. It may also ask whether to enable the project's
MCP servers (Semrush, Search Console, GA4, Clarity). Enable the ones you plan to use; you can change this later with `/mcp`.

### 3. Run the setup

Inside Claude Code, type:

```
/setup
```

It installs the Python and Node packages and the browser used for previews and AI checks, creates your `.env` keys file, and
protects your work in git (see "Your data stays private" below). It asks before installing anything from a third party.
At the end you get a table like this:

| Area | Item | Status | What to do |
|---|---|---|---|
| Packages | Python, Node, Playwright | ✅ | |
| MCP | Semrush | ⚠️ needs sign-in | Type `/mcp`, choose semrush, Authenticate |
| Keys | Google credentials | ⚠️ not set | Optional: see "Connect Google" below |

<details>
<summary>Prefer to install by hand? (click to open)</summary>

```bash
python -m pip install -r requirements.txt
npm ci
npx playwright install chromium
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
npm test                      # should end with all tests passing
```

On **Windows**, MCP servers started with `npx` need a wrapper. In `.mcp.json`, change the `gsc` and `clarity` entries from
`"command": "npx", "args": ["-y", ...]` to `"command": "cmd", "args": ["/c", "npx", "-y", ...]`. (`/setup` does this for you.)
</details>

### 4. Add your first website

```
/onboarding https://www.example.com
```

Answer the questions (each comes with suggested answers you can just pick). When it finishes, the website has its own folder in
`clients/<name>/` and the harness runs `/scan` to learn the site.

### 5. Plan and write

```
/plan-content example
/generate-content example 1,2
```

(`example` is the short name `/onboarding` gave the website; `/plan-content` numbers its suggestions, and `1,2` picks the first two.)
Each draft lands in `clients/example/output/content/draft/<date>_<topic>/`. Open its `preview.html` in a browser to read it as it
will look on your site.

---

## Connect your data (optional)

### Semrush
In Claude Code type `/mcp`, choose **semrush**, then **Authenticate** and sign in. That is all. Without Semrush the harness
falls back to web search for keyword and competitor research.

### Google Search Console and GA4

1. Go to https://console.cloud.google.com and create a project (any name).
2. In **APIs & Services → Library**, enable **Google Search Console API**, **Google Analytics Data API** and **Google Analytics Admin API**.
3. In **IAM & Admin → Service Accounts**, create a service account, open it, go to **Keys → Add key → JSON**. A `.json` file downloads.
4. Move that file **outside** this folder (for example `C:\keys\aeo.json` or `~/keys/aeo.json`). Never put it inside the harness folder.
5. Copy the service account's email (it ends in `iam.gserviceaccount.com`) and add it:
   - in **Search Console** → your property → Settings → Users and permissions → Add user (Full);
   - in **GA4** → Admin → Property access management → Add (Viewer).
6. Tell your computer where the key is (MCP servers read your user environment, not the `.env` file):
   - **Windows (PowerShell):**
     ```powershell
     setx GOOGLE_APPLICATION_CREDENTIALS "C:\keys\aeo.json"
     setx GOOGLE_CLOUD_PROJECT "your-project-id"
     ```
   - **Mac / Linux:** add these lines to `~/.zshrc` (or `~/.bashrc`), then open a new terminal:
     ```bash
     export GOOGLE_APPLICATION_CREDENTIALS="$HOME/keys/aeo.json"
     export GOOGLE_CLOUD_PROJECT="your-project-id"
     ```
7. Close and reopen Claude Code, then run `/validate`.

### Microsoft Clarity
Enable the `clarity` MCP server. The first time a report needs Clarity data, it opens a sign-in page in your browser.

### AI engines for `/evals`
`/evals` opens a real browser and asks ChatGPT, Perplexity, Gemini, Google AI Mode, Claude and Copilot your prompts.
Some engines need you to be signed in. Run this once and sign in to the ones you use (or just close a window to skip it):

```bash
node infra/scripts/eval_browser.mjs --login
```

The sign-ins are stored only on your computer, in `.harness/` (git-ignored).

---

## Your data stays private

This kit was built so you can run it on confidential client work:

- **No keys in the code.** Keys go in `.env` (git-ignored) or your user environment. Google key files live outside the folder.
  Claude is blocked from reading `.env` (see `.claude/settings.json`) and the skills never print key values.
- **Client work only goes to a private repo.** You cloned this from a public repo. `/setup` renames that remote to `upstream`, so a
  push can never land in the public kit by mistake, and offers to create a **private** GitHub repo for your work. `/sync` refuses to
  push to a public repo.
- **Client files never leave your machine by default.** Anything a client sends you goes in `clients/<name>/input/`, which is
  git-ignored, as are saved source pages, analytics exports, AI-engine screenshots and browser sign-ins.
- **One client at a time.** Every command works inside one client's folder and never copies facts or drafts from one client to another.
- **Nothing outward-facing without your yes.** The harness never posts to your website, never uploads to a CMS, and never commits
  or pushes without asking. `/publish` builds a package; a person posts it.
- **Nothing invented.** A number goes on a page only when two independent sources agree (or it is your confirmed data). If it
  cannot be verified, it is left out.
- **Pinned connectors.** The local MCP servers in `.mcp.json` are pinned to exact versions (Semrush is Semrush's own hosted
  server), and Claude Code asks before enabling any of them.

---

## Everyday use

| You want to... | Type |
|---|---|
| Write this month's content | `/plan-content <name>` then `/generate-content <name> <ids>` |
| Write about one topic | `/generate-content <name> "how to choose a CRM"` |
| Approve and publish a draft | `/publish <name> <folder>` |
| Tell the harness a page is live | `/publish <name> <folder> --live https://www.example.com/blog/post` |
| See if AI engines mention you | `/evals <name>` |
| Get a weekly report | `/report <name>` |
| Update old posts | `/refreshes <name>` |
| Check everything works | `/validate` |
| Get the latest version of this kit | `/sync` (it pulls from `upstream` when you say yes) |

**Headless runs.** Any command accepts `--auto` (no questions). Anything that needs permission becomes an approval request
instead; review them with `python infra/scripts/approval.py list`.

### How a page moves

```text
plan/  →  draft/  →  review/  →  final/  →  handoff/ (paste into your CMS)  →  live (URL checked, results tracked)
```

Folders only move through `workflow.py` (the skills do this for you). `final/` means a named person approved it, never that it is
live. Changing a page after approval makes the approval stale, so nothing slips through unreviewed.

---

## Make it yours

| To change... | Edit |
|---|---|
| A client's tone, banned words, length rules | `clients/<name>/knowledge/rules.json` and `client-profile.md` (client rules always win) |
| A client's facts (prices, numbers, claims) | `clients/<name>/knowledge/facts.json`, then run `python infra/scripts/facts.py <name> impact <id>` to find drafts to fix |
| A client's look in previews and covers | `clients/<name>/knowledge/design-guideline.json` (filled automatically from the website) |
| House writing method for all clients | `infra/references/writing-rules.md` |
| House lint rules | `infra/templates/rules.default.json` |
| Page structures (blog, guide, comparison, how-to, glossary, case study, report, landing) | `infra/templates/content-structures/*.json` |
| What a skill does | `.claude/skills/<skill>/SKILL.md` (plain-English instructions) |

## Folder map

```text
.claude/skills/        the commands (/setup, /onboarding, /generate-content, ...) as plain-English playbooks
infra/scripts/         checking and rendering scripts the commands call (Python + Node)
infra/references/      writing method, what AI engines cite, AI-writing tropes to avoid
infra/templates/       config template, page structures, default rules
infra/docs/            operations guide for every helper command
clients/_template/     the empty folder copied for each new website
clients/<name>/        one per website: knowledge/ (profile, facts, site pages), input/ (private), output/ (drafts, reports)
.harness/              local state: approvals, browser sign-ins, run index (git-ignored)
tests/                 automated tests (run with `npm test`)
```

For every helper command and data format, see the [operations guide](infra/docs/operations.md). The rules Claude follows in every
session are in [CLAUDE.md](CLAUDE.md).

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `/setup` is not recognised | Start Claude Code from inside this folder (`cd aeo-harness`, then `claude`) and accept the folder trust prompt |
| `python` not found (Windows) | Reinstall Python with "Add python.exe to PATH" ticked, or use `py` instead of `python` |
| An MCP server shows "failed" | Run `/validate`. On Windows, make sure `npx` servers use the `cmd /c` wrapper (see Install) |
| Search Console / GA4 return nothing | Check the service account email was added to that property, then restart Claude Code |
| An AI engine is "blocked" in `/evals` | Run `node infra/scripts/eval_browser.mjs --login --engines <engine>` and sign in once |
| A draft fails a gate | Read the gate's message: it names the sentence or figure. Fix the content, never the check |
| Anything else | `/validate` checks the whole setup and explains each problem in plain words |

## Run the tests

```bash
npm test
```

The tests use made-up sample data. They check the gates, the structured-data builder, facts, publishing, analytics and reports.
They do not test live rankings, citations or your CMS.

## License

MIT. See [LICENSE](LICENSE).
