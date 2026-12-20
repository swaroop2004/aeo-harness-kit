#!/usr/bin/env python3
"""Client facts of record: one machine-readable list per client at clients/<slug>/knowledge/facts.json.

Each fact: {"id", "claim", "value", "status": "public|confirm|internal", "source": {"file", "excerpt"}, "received",
            "patterns": [regex...]   text that states this fact in a page (used to find usage and to block non-public facts),
            "stale": [regex...]      superseded wordings that must never appear (old numbers, old names),
            "supersedes": [ids], "note"}
public   = may be published (client's confirmed data or their public page).
confirm  = said by the client but on the follow-up list: never published as fact until confirmed.
internal = client said it privately (e.g. an unnamed customer): never published.

Usage (repo root):
  python infra/scripts/facts.py <slug> list
  python infra/scripts/facts.py <slug> check <content dir|content.md>   exit 1 when a page states a confirm/internal fact or a stale wording
  python infra/scripts/facts.py <slug> impact <fact id>                  every content folder that states the fact (to propagate a change)
  python infra/scripts/facts.py <slug> index                             refresh used_in for every fact
Library: check(slug, content_md_path) -> {"pass", "failures", "uses"}"""
import argparse, json, pathlib, re, sys
from common import client_dir, client_path, read_json, write_json, front_matter

STATUSES = ("public", "confirm", "internal")


def load(slug):
    data = read_json(client_dir(slug) / "knowledge" / "facts.json", None)
    if data is None:
        return None
    for f in data.get("facts", []):
        if f.get("status") not in STATUSES:
            raise ValueError(f"fact {f.get('id')}: status must be one of {STATUSES}")
    return data


def _text(md_path):
    raw = pathlib.Path(md_path).read_text(encoding="utf-8")
    fm, body = front_matter(raw)
    # what a reader or crawler sees: title, description and body (not author/reviewer bylines)
    return "\n".join(str(fm.get(k, "")) for k in ("title", "meta_description", "cover_alt")) + "\n" + body


def _hits(patterns, text):
    out = []
    for rx in patterns or []:
        m = re.search(rx, text, re.I | re.M)
        if m:
            out.append(m.group(0)[:80])
    return out


def check(slug, md_path):
    data = load(slug)
    if data is None:
        return {"pass": True, "failures": [], "uses": [], "method": "no facts.json for this client"}
    text = _text(md_path)
    failures, uses = [], []
    for f in data.get("facts", []):
        stated = _hits(f.get("patterns"), text)
        if stated:
            uses.append(f["id"])
            if f["status"] != "public":
                failures.append(f"{f['status']} fact '{f['id']}' stated in the page ('{stated[0]}'): {f.get('note') or f.get('claim')}")
        stale = _hits(f.get("stale"), text)
        if stale:
            failures.append(f"stale wording for '{f['id']}' ('{stale[0]}'): use {f.get('value')}")
    return {"pass": not failures, "failures": failures, "uses": sorted(set(uses)),
            "method": "Page text against knowledge/facts.json patterns (public / confirm / internal / stale)"}


def content_files(slug):
    base = client_dir(slug) / "output" / "content"
    # live copies only: snapshots inside a folder are history, not pages
    return sorted(p for p in base.glob("*/*/content.md"))


def impact(slug, fact_id):
    data = load(slug) or sys.exit(f"no facts.json for {slug}")
    fact = next((f for f in data["facts"] if f["id"] == fact_id), None) or sys.exit(f"unknown fact id: {fact_id}")
    rows = []
    for md in content_files(slug):
        text = _text(md)
        hits = _hits(fact.get("patterns"), text) + _hits(fact.get("stale"), text)
        ledger = read_json(md.parent / "research.json", {}).get("fact_ledger", [])
        if hits or any(isinstance(e, dict) and e.get("fact_id") == fact_id for e in ledger):
            rows.append({"folder": str(md.parent.relative_to(client_dir(slug))).replace("\\", "/"), "stage": md.parent.parent.name,
                         "matches": hits})
    return fact, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("cmd", choices=["list", "check", "impact", "index"])
    ap.add_argument("arg", nargs="?")
    a = ap.parse_args()
    if a.cmd == "list":
        data = load(a.slug) or sys.exit(f"no facts.json for {a.slug}")
        print(f"{'id':32} {'status':9} value")
        for f in data["facts"]:
            print(f"{f['id']:32} {f['status']:9} {str(f.get('value'))[:70]}")
    elif a.cmd == "check":
        p = pathlib.Path(a.arg or sys.exit("check needs a content dir or content.md"))
        p = p / "content.md" if p.is_dir() else p
        p = client_path(a.slug, p, "output/content")
        r = check(a.slug, p)
        print("PASS" if r["pass"] else "FAIL", "facts:", ", ".join(r["uses"]) or "none stated")
        for f in r["failures"]:
            print("  ", f)
        sys.exit(0 if r["pass"] else 1)
    elif a.cmd == "impact":
        fact, rows = impact(a.slug, a.arg or sys.exit("impact needs a fact id"))
        print(f"{fact['id']} ({fact['status']}): {fact.get('value')}")
        for r in rows:
            print(f"  {r['stage']:6} {r['folder']}  {r['matches'][:2]}")
        print(f"{len(rows)} content folder(s) state this fact")
    else:
        data = load(a.slug) or sys.exit(f"no facts.json for {a.slug}")
        for f in data["facts"]:
            f["used_in"] = [r["folder"] for r in impact(a.slug, f["id"])[1]]
        write_json(client_dir(a.slug) / "knowledge" / "facts.json", data)
        print(f"used_in refreshed for {len(data['facts'])} facts")


if __name__ == "__main__":
    main()
