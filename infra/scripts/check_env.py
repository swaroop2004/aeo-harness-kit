#!/usr/bin/env python3
"""Health check for the whole harness. Used by /setup and /validate.
Usage: check_env.py [--json] [--mcp] [--quick]
  --mcp    also ask Claude Code for MCP server status (slower: it starts each server)
  --quick  skip client config validation and git network calls
Each check: status ok | warn (needs the user's input) | fail (broken), what it means, and a fix (auto = the harness can apply it)."""
import json, os, pathlib, re, shutil, subprocess, sys
from common import ROOT, STATE, CLIENTS, list_clients

HOME = pathlib.Path.home()
checks = []


def add(group, name, status, detail, fix="", auto=False):
    checks.append({"group": group, "name": name, "status": status, "detail": detail, "fix": fix, "auto_fix": auto})


def run(cmd, timeout=30, cwd=ROOT):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, shell=isinstance(cmd, str),
                           encoding="utf-8", errors="replace")
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except FileNotFoundError:
        return 127, "not found"
    except subprocess.TimeoutExpired:
        return 124, "timed out"


def version(cmd):
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    code, out = run([exe] + cmd[1:])
    return out.strip().splitlines()[0] if code == 0 and out.strip() else None


def load_env():
    env = {}
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
            if m:
                env[m.group(1)] = m.group(2).strip().strip('"')
    return {**env, **{k: v for k, v in os.environ.items() if k in env or k.startswith(("GOOGLE_", "SEMRUSH", "SANITY_"))}}


def tools():
    py = sys.version_info
    add("Runtime", "Python", "ok" if py >= (3, 10) else "fail", f"{py.major}.{py.minor}.{py.micro}",
        "" if py >= (3, 10) else "Install Python 3.10+ from python.org")
    for name, cmd, need, fix in [
        ("Node.js", ["node", "--version"], True, "Install Node 20+ from nodejs.org (winget install OpenJS.NodeJS.LTS)"),
        ("npm", ["npm", "--version"], True, "Comes with Node.js"),
        ("git", ["git", "--version"], True, "winget install Git.Git"),
        ("GitHub CLI", ["gh", "--version"], True, "winget install GitHub.cli, then: gh auth login"),
        ("uv / uvx", ["uv", "--version"], True, "powershell -c \"irm https://astral.sh/uv/install.ps1 | iex\" (needed by the GA4 MCP)"),
        ("Claude Code", ["claude", "--version"], True, "npm i -g @anthropic-ai/claude-code"),
    ]:
        v = version(cmd)
        add("Runtime", name, "ok" if v else ("fail" if need else "warn"), v or "not installed", "" if v else fix)
    if shutil.which("gh"):
        code, out = run(["gh", "auth", "status"])
        add("Runtime", "GitHub login", "ok" if code == 0 else "warn",
            "signed in" if code == 0 else "not signed in", "" if code == 0 else "Run: gh auth login")


def node_deps():
    nm = ROOT / "node_modules"
    for pkg in ("playwright", "marked"):
        ok = (nm / pkg / "package.json").exists()
        add("Packages", f"npm: {pkg}", "ok" if ok else "fail", "installed" if ok else "missing", "" if ok else "npm install", auto=not ok)
    import importlib.util
    for pkg in ('yaml', 'jsonschema', 'google.auth', 'requests', 'tzdata'):
        try:
            ok = importlib.util.find_spec(pkg) is not None
        except ModuleNotFoundError:
            ok = False
        add('Packages', f'Python: {pkg}', 'ok' if ok else 'fail', 'installed' if ok else 'missing',
            '' if ok else 'python -m pip install -r requirements.txt', auto=not ok)
    local = pathlib.Path(os.environ.get("LOCALAPPDATA", HOME / "AppData/Local")) / "ms-playwright"
    cache = [local, HOME / ".cache" / "ms-playwright", HOME / "Library/Caches/ms-playwright"]
    found = any(p.is_dir() and any(x.name.startswith(("chromium-", "chromium_headless_shell")) for x in p.iterdir()) for p in cache)
    add("Packages", "Playwright Chromium", "ok" if found else "fail", "installed" if found else "browser not downloaded",
        "" if found else "npx playwright install chromium", auto=not found)


def skills_and_refs():
    seo = HOME / ".claude" / "skills" / "seo" / "SKILL.md"
    plugin = any((HOME / ".claude" / "plugins").rglob("claude-seo*")) if (HOME / ".claude" / "plugins").is_dir() else False
    ok = seo.exists() or plugin
    add("Skills", "claude-seo (site audits)", "ok" if ok else "fail", "installed" if ok else "not installed",
        "" if ok else "git clone --depth 1 https://github.com/AgriciDaniel/claude-seo.git infra/vendor/claude-seo && "
        "powershell -ExecutionPolicy Bypass -File infra/vendor/claude-seo/install.ps1", auto=not ok)
    for rel, fix in [("infra/references/tropes.md", "curl -sL https://gist.githubusercontent.com/ossa-ma/f3baa9d25154c33095e22272c631f5a1/raw -o infra/references/tropes.md"),
                     ("infra/references/writing-rules.md", "restore from git: git checkout -- infra/references/writing-rules.md"),
                     ("infra/references/writing-for-citation.md", "restore from git: git checkout -- infra/references/writing-for-citation.md")]:
        p = ROOT / rel
        ok = p.exists() and p.stat().st_size > 500
        add("Skills", rel.split("/")[-1], "ok" if ok else "fail", "present" if ok else "missing or empty", "" if ok else fix, auto=not ok)
    core = ("setup", "validate", "onboarding", "sync", "audit", "plan-content", "refreshes", "generate-content", "report", "evals",
            "publish", "authority")
    found = sorted(p.name for p in (ROOT / ".claude" / "skills").iterdir() if p.is_dir()) if (ROOT / ".claude" / "skills").is_dir() else []
    for s in core + tuple(n for n in found if n not in core):
        ok = (ROOT / ".claude" / "skills" / s / "SKILL.md").exists()
        add("Skills", f"/{s}", "ok" if ok else "fail", "present" if ok else "SKILL.md missing",
            "" if ok else f"restore from git: git checkout -- .claude/skills/{s}", auto=not ok)


def structure():
    for rel in ("clients/_template/knowledge", "clients/_template/input", "clients/_template/output/content",
                "clients/_template/output/deliverables", "infra/templates/content-structures", "infra/templates/config.template.json",
                "infra/templates/rules.default.json"):
        ok = (ROOT / rel).exists()
        add("Structure", rel, "ok" if ok else "fail", "present" if ok else "missing",
            "" if ok else f"git checkout -- {rel}", auto=not ok)
    for slug in list_clients():
        for sub in ("knowledge", "input", "output/content", "output/deliverables"):
            if not (CLIENTS / slug / sub).is_dir():
                add("Structure", f"clients/{slug}/{sub}", "fail", "folder missing", f"mkdir clients/{slug}/{sub}", auto=True)


def keys():
    env = load_env()
    if not (ROOT / ".env").exists():
        add("Keys", ".env file", "warn", "not created yet", "Copy .env.example to .env (the harness can do this)", auto=True)
    cred = env.get("GOOGLE_APPLICATION_CREDENTIALS", "")
    if not cred:
        add("Keys", "Google credentials (GSC + GA4)", "warn", "GOOGLE_APPLICATION_CREDENTIALS not set",
            "Create a Google Cloud service account with Search Console API + Analytics Data/Admin APIs, save its JSON outside this "
            "folder, set GOOGLE_APPLICATION_CREDENTIALS and GOOGLE_CLOUD_PROJECT in .env (and as user environment variables).")
    elif not pathlib.Path(cred).exists():
        add("Keys", "Google credentials (GSC + GA4)", "fail", f"file not found: {cred}", "Fix the path in .env")
    else:
        add("Keys", "Google credentials (GSC + GA4)", "ok", "credential file found")
        if not env.get("GOOGLE_CLOUD_PROJECT"):
            add("Keys", "GOOGLE_CLOUD_PROJECT", "warn", "not set (GA4 MCP needs it)", "Set GOOGLE_CLOUD_PROJECT in .env")
    # MCP processes read the user's environment, not .env
    if cred and os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") != cred:
        user_val = ""
        if sys.platform == "win32":
            code, out = run(["reg", "query", r"HKCU\Environment", "/v", "GOOGLE_APPLICATION_CREDENTIALS"])
            m = re.search(r"REG_\w+\s+(.+)", out) if code == 0 else None
            user_val = m.group(1).strip() if m else ""
        if user_val == cred:
            add("Keys", "Google credentials visible to MCP", "warn", "user environment variable is set; this session started before it",
                "Restart Claude Code so the Search Console and GA4 servers can see it")
        else:
            add("Keys", "Google credentials visible to MCP", "warn", "set in .env but not as a user environment variable",
                f'setx GOOGLE_APPLICATION_CREDENTIALS "{cred}" (then restart Claude Code)', auto=True)



def mcp():
    if not shutil.which("claude"):
        return
    code, out = run(["claude", "mcp", "list"], timeout=90)
    for name, label in (("semrush", "Semrush (keywords, competitors)"), ("gsc", "Search Console"), ("ga4", "Google Analytics 4"),
                        ("clarity", "Microsoft Clarity (heatmaps, optional)")):
        line = next((l for l in out.splitlines() if l.lower().startswith(name)), "")
        if not line:
            add("MCP", label, "warn", "not configured or not approved",
                "Optional. Check .mcp.json, then approve the project's MCP servers in Claude Code (/mcp)")
        elif "✓" in line or "connected" in line.lower():
            add("MCP", label, "ok", "connected")
        elif "auth" in line.lower():
            add("MCP", label, "warn", "needs sign-in", "In Claude Code run /mcp, pick it, choose Authenticate")
        else:
            add("MCP", label, "warn", line.split(":", 1)[-1].strip()[:120],
                "Usually the Google credential env vars; run /validate for details")


def git(quick):
    if not (ROOT / ".git").is_dir():
        add("Git", "repository", "fail", "not a git repo yet", "git init && gh repo create --private --source . --push", auto=True)
        return
    code, out = run(["git", "remote", "get-url", "origin"])
    add("Git", "GitHub remote", "ok" if code == 0 else "warn", out.strip() if code == 0 else "no remote",
        "" if code == 0 else "gh repo create <name> --private --source . --push", auto=code != 0)
    code, out = run(["git", "status", "--porcelain"])
    n = len([l for l in out.splitlines() if l.strip()])
    add("Git", "uncommitted changes", "ok" if n == 0 else "warn", f"{n} changed files", "" if n == 0 else "/sync asks before committing")
    if not quick and code == 0:
        run(["git", "fetch", "--quiet"], timeout=30)
        c2, o2 = run(["git", "rev-list", "--left-right", "--count", "HEAD...@{u}"])
        if c2 == 0:
            ahead, behind = (int(x) for x in o2.split())
            add("Git", "in sync with GitHub", "ok" if not (ahead or behind) else "warn", f"ahead {ahead}, behind {behind}",
                "" if not (ahead or behind) else "/sync will ask to pull/push")


def clients():
    from validate_config import check
    for slug in list_clients():
        probs = check(slug)
        add("Clients", slug, "ok" if not probs else "warn", "config valid" if not probs else "; ".join(probs[:3]),
            "" if not probs else f"Re-run /onboarding {slug} --update or edit clients/{slug}/knowledge/config.json")


def browser_profiles():
    base = STATE / "browser-profiles"
    engines = ["chatgpt", "perplexity", "gemini", "google-ai-mode", "claude", "copilot"]
    have = [e for e in engines if (base / e).is_dir()]
    add("Evals", "AI engine browser logins", "ok" if len(have) == len(engines) else "warn",
        f"{len(have)}/{len(engines)} engines have a saved browser profile" + (f" ({', '.join(have)})" if have else ""),
        "" if len(have) == len(engines) else "node infra/scripts/eval_browser.mjs --login  (opens each engine once so you can sign in)")


if __name__ == "__main__":
    quick = "--quick" in sys.argv
    tools(); node_deps(); skills_and_refs(); structure(); keys(); git(quick); browser_profiles()
    if not quick:
        clients()
    if "--mcp" in sys.argv:
        mcp()
    summary = {s: sum(1 for c in checks if c["status"] == s) for s in ("ok", "warn", "fail")}
    if "--json" in sys.argv:
        print(json.dumps({"summary": summary, "checks": checks}, indent=1, ensure_ascii=False))
    else:
        icon = {"ok": "OK  ", "warn": "WARN", "fail": "FAIL"}
        group = None
        for c in checks:
            if c["group"] != group:
                group = c["group"]; print(f"\n{group}")
            print(f"  {icon[c['status']]} {c['name']}: {c['detail']}" + (f"\n         fix: {c['fix']}" if c["fix"] and c["status"] != "ok" else ""))
        print(f"\n{summary['ok']} ok · {summary['warn']} need input · {summary['fail']} failing")
    sys.exit(1 if summary["fail"] else 0)
