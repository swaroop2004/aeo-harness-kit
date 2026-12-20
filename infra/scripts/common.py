"""Shared paths and helpers for the harness scripts. Standard library only."""
import json, os, pathlib, re, sys, datetime, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
CLIENTS = ROOT / "clients"
TEMPLATES = ROOT / "infra" / "templates"
STATE = ROOT / ".harness"

# Windows consoles default to cp1252; every script prints UTF-8 (tables, arrows, non-Latin page titles)
for s in (sys.stdout, sys.stderr):
    try:
        s.reconfigure(encoding="utf-8")
    except Exception:
        pass


def today():
    return datetime.date.today().isoformat()


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:80]


def client_dir(slug):
    if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", slug):
        raise ValueError("Invalid client slug")
    lexical = CLIENTS / slug
    if lexical.is_symlink() or getattr(lexical, 'is_junction', lambda: False)():
        raise ValueError('Linked client roots are not allowed')
    d = within(CLIENTS, lexical)
    if not d.is_dir():
        known = ", ".join(list_clients()) or "none yet"
        sys.exit(f"Unknown client '{slug}'. Known clients: {known}. Create one with /onboarding.")
    return d


def within(base, candidate):
    """Resolve symlinks and require a strict descendant of the intended root."""
    base, candidate = pathlib.Path(base).resolve(), pathlib.Path(candidate).resolve()
    if candidate == base or not candidate.is_relative_to(base):
        raise ValueError(f"Path is outside the allowed directory: {candidate}")
    return candidate


def client_path(slug, candidate, area=None):
    base = client_dir(slug)
    if area:
        base = within(base, base / area)
    return within(base, candidate)


def list_clients():
    if not CLIENTS.is_dir():
        return []
    return sorted(p.name for p in CLIENTS.iterdir() if p.is_dir() and not p.name.startswith(("_", ".")))


def read_json(path, default=None):
    p = pathlib.Path(path)
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(path, data):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp", dir=p.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def load_config(slug):
    return read_json(client_dir(slug) / "knowledge" / "config.json", {})


def load_rules(slug):
    """House defaults from the template, overlaid with the client's rules.json."""
    rules = read_json(TEMPLATES / "rules.default.json", {})
    if slug:
        client = read_json(client_dir(slug) / "knowledge" / "rules.json", {})
        for k, v in client.items():
            if isinstance(v, dict) and isinstance(rules.get(k), dict):
                rules[k] = {**rules[k], **v}
            else:
                rules[k] = v
    return rules


def append_changelog(slug, line):
    p = client_dir(slug) / "knowledge" / "changelog.md"
    if not p.exists():
        p.write_text("# Changelog\n\n", encoding="utf-8")
    with p.open("a", encoding="utf-8") as f:
        f.write(f"- {now()} {line}\n")


def front_matter(raw):
    """Parse YAML safely, preserving dates as strings for JSON consumers."""
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", raw, re.S)
    if not m:
        return {}, raw
    import yaml
    fm = yaml.safe_load(m.group(1)) or {}
    if not isinstance(fm, dict):
        raise ValueError("Front matter must be a YAML mapping")
    fm = json.loads(json.dumps(fm, default=str))
    return fm, raw[m.end():]


def load_env(path=None):
    """Load KEY=value lines from the repo .env into os.environ (existing environment variables win). Returns the keys loaded."""
    p = pathlib.Path(path) if path else ROOT / ".env"
    loaded = []
    if not p.exists():
        return loaded
    for line in p.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$", line)
        if not m or line.lstrip().startswith("#"):
            continue
        key, value = m.group(1), m.group(2).strip().strip('"').strip("'")
        if value and not os.environ.get(key):
            os.environ[key] = value
            loaded.append(key)
    return loaded

