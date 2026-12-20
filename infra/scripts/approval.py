#!/usr/bin/env python3
"""Approval requests for actions that need a human yes (git, infra fixes, deletes) when a skill runs headless.
  approval.py create --skill sync --client acme --title "Pull 3 new commits" --explain "..." --action "git pull --ff-only" --resume "/sync acme --approve {id}"
  approval.py list [--json]            pending requests
  approval.py show <id>
  approval.py resolve <id> approved|skipped
Approving a request re-runs its 'resume' prompt with {id} filled in."""
import argparse, json, re, secrets, sys, hashlib
from common import STATE, read_json, write_json, now, client_dir, within

DIR = STATE / "approvals"


def create(a):
    if a.skill not in ('setup','validate','onboarding','sync','plan-content','generate-content','report','evals','audit','refreshes'):
        raise ValueError('Unknown approval skill')
    if a.client: client_dir(a.client)
    aid = f"{a.skill}-{secrets.token_hex(3)}"
    # Git Bash (MSYS) turns a leading "/sync ..." into "C:/Program Files/Git/sync ..."; undo that
    a.resume = re.sub(r"^[A-Za-z]:[/\\](?:[^/\\]+[/\\])*?Git[/\\](?:usr[/\\])?", "/", a.resume)
    if not a.resume.startswith("/"):
        a.resume = "/" + a.resume
    req = {"schema_version": 1, "id": aid, "skill": a.skill, "client": a.client, "title": a.title, "explain": a.explain,
           "action": a.action, "risk": a.risk, "resume": a.resume.replace("{id}", aid), "status": "pending", "created": now()}
    req['operation_hash'] = hashlib.sha256(json.dumps({k:req[k] for k in ('skill','client','action','resume')},sort_keys=True).encode()).hexdigest()
    write_json(DIR / f"{aid}.json", req)
    print(json.dumps(req, indent=1))


def pending():
    if not DIR.is_dir():
        return []
    return [r for r in (read_json(p) for p in sorted(DIR.glob("*.json"))) if r and r.get("status") == "pending"]


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
c = sub.add_parser("create")
for k in ("skill", "title", "explain", "resume"):
    c.add_argument(f"--{k}", required=True)
c.add_argument("--client", default="")
c.add_argument("--action", default="")
c.add_argument("--risk", default="low", choices=["low", "medium", "high"])
l = sub.add_parser("list"); l.add_argument("--json", action="store_true")
s = sub.add_parser("show"); s.add_argument("id")
r = sub.add_parser("resolve"); r.add_argument("id"); r.add_argument("status", choices=["approved", "skipped", "done", "failed"])
a = ap.parse_args()

if a.cmd == "create":
    create(a)
elif a.cmd == "list":
    rows = pending()
    print(json.dumps(rows, indent=1) if a.json else "\n".join(f"{x['id']}: {x['title']}" for x in rows) or "no pending approvals")
elif a.cmd == "show":
    req = read_json(within(DIR, DIR / f"{a.id}.json"))
    if not req:
        sys.exit(f"no approval {a.id}")
    print(json.dumps(req, indent=1))
elif a.cmd == "resolve":
    if not re.fullmatch(r'[a-z0-9-]+', a.id): sys.exit('Invalid approval id')
    p = within(DIR, DIR / f"{a.id}.json")
    req = read_json(p)
    if not req:
        sys.exit(f"no approval {a.id}")
    transitions = {'pending': ('approved','skipped'), 'approved': ('done','failed')}
    if a.status not in transitions.get(req.get('status'), ()):
        sys.exit('Approval already resolved or invalid transition')
    expected = hashlib.sha256(json.dumps({k:req[k] for k in ('skill','client','action','resume')},sort_keys=True).encode()).hexdigest()
    if req.get('operation_hash') != expected:
        sys.exit('Approval operation changed or uses legacy format; create a new request')
    req["status"], req["resolved"] = a.status, now()
    write_json(p, req)
    print(f"{a.id} -> {a.status}")
