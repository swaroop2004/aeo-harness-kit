#!/usr/bin/env python3
"""List clients with a one-line status. Usage: clients.py [--json]"""
import json, sys
from common import CLIENTS, list_clients, read_json


def status(slug):
    d = CLIENTS / slug
    cfg = read_json(d / "knowledge" / "config.json", {})
    stages = {}
    content = d / "output" / "content"
    for st in ("plan", "draft", "review", "final"):
        p = content / st
        stages[st] = len([x for x in p.iterdir() if x.is_dir()]) if p.is_dir() else 0
    inv = read_json(d / "knowledge" / "site-inventory.json", {})
    return {
        "slug": slug,
        "name": cfg.get("client", {}).get("name", slug),
        "website": cfg.get("client", {}).get("website", ""),
        "objective": cfg.get("objective", {}).get("primary", ""),
        "content_types": cfg.get("content_types", []),
        "cadence": cfg.get("cadence", {}),
        "last_synced": cfg.get("website", {}).get("last_synced", ""),
        "pages_known": len(inv.get("pages", [])),
        "audit_score": cfg.get("audit", {}).get("score", ""),
        "content": stages,
        "deliverables": len(list((d / "output" / "deliverables").glob("*"))) if (d / "output" / "deliverables").is_dir() else 0,
        "eval_runs": sorted(p.name for p in (d / "output" / "evals").iterdir() if p.is_dir()) if (d / "output" / "evals").is_dir() else [],
    }


rows = [status(s) for s in list_clients()]
if "--json" in sys.argv:
    print(json.dumps(rows, indent=1, ensure_ascii=False))
else:
    if not rows:
        print("No clients yet. Run /onboarding to add one.")
    for r in rows:
        c = r["content"]
        print(f"{r['slug']:<20} {r['website']:<35} pages {r['pages_known']:<5} plan {c['plan']} · draft {c['draft']} · "
              f"review {c['review']} · final {c['final']} · synced {r['last_synced'] or 'never'}")
