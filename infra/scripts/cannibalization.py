#!/usr/bin/env python3
"""Keyword cannibalization check for planned topics against the live site, existing drafts, other planned items and
(optionally) Search Console query->page data.
Usage: cannibalization.py <slug> <plan.json> [--gsc gsc_query_page.json] [--json]
plan.json: [{"id": 1, "title": "...", "primary_keyword": "...", "secondary_keywords": [...], "slug": "...", "action": "new|refresh"}]
  (or {"items": [...]})
gsc file (optional, from the gsc MCP): [{"query": "...", "page": "https://...", "clicks": 3, "impressions": 120}]
Per item: risk high | medium | low, the conflicting URLs/drafts, and a recommendation (new / refresh existing / merge / differentiate)."""
import argparse, json, re, sys
from common import client_dir, read_json

STOP = set("a an the and or of for to in on with by is are be how what why when which who vs versus your you our best top guide "
           "complete ultimate 2024 2025 2026 2027 vs. does do can should".split())


def stem(w):
    for suf in ("ing", "ies", "es", "s", "ed"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def toks(s):
    return {stem(w) for w in re.findall(r"[a-z0-9]+", (s or "").lower().replace("-", " ")) if w not in STOP and len(w) > 1}


def sim(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))   # containment: a short keyword fully inside a title counts as overlap


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("plan")
    ap.add_argument("--gsc", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    d = client_dir(a.slug)
    plan = read_json(a.plan)
    items = plan.get("items", plan) if isinstance(plan, dict) else plan
    inv = read_json(d / "knowledge" / "site-inventory.json", {}).get("pages", [])
    pages = [{"ref": p["url"], "kind": "live page", "t": toks(" ".join([p.get("title", ""), p.get("h1", ""), p.get("path", "")]))}
             for p in inv if p.get("content_type") not in ("company", "home")]
    for st in ("plan", "draft", "review", "final"):
        for f in (d / "output" / "content" / st).glob("*/content.md"):
            head = f.read_text(encoding="utf-8")[:1500]
            kw = re.search(r"^target_keyword:\s*(.+)$", head, re.M)
            ti = re.search(r"^title:\s*(.+)$", head, re.M)
            pages.append({"ref": str(f.parent.relative_to(d)), "kind": f"{st} content",
                          "t": toks((kw.group(1) if kw else "") + " " + (ti.group(1) if ti else "") + " " + f.parent.name[11:])})
    gsc = read_json(a.gsc, []) if a.gsc else []
    out = []
    for i, it in enumerate(items):
        kt = toks(it.get("primary_keyword", ""))
        full = kt | toks(it.get("title", ""))
        conflicts = []
        for p in pages:
            s = max(sim(kt, p["t"]), 0.8 * sim(full, p["t"]))
            if s >= 0.6 and it.get("refresh_url") != p["ref"]:
                conflicts.append({"ref": p["ref"], "kind": p["kind"], "overlap": round(s, 2)})
        for j, other in enumerate(items):
            if j != i:
                s = sim(kt, toks(other.get("primary_keyword", "")))
                if s >= 0.75:
                    conflicts.append({"ref": f"plan item {other.get('id', j + 1)}: {other.get('title', '')}", "kind": "same plan",
                                      "overlap": round(s, 2)})
        ranking = [g for g in gsc if sim(kt, toks(g.get("query", ""))) >= 0.8 and g.get("impressions", 0) > 0]
        ranking_pages = sorted({g["page"] for g in ranking})
        conflicts.sort(key=lambda c: -c["overlap"])
        top = conflicts[0]["overlap"] if conflicts else 0
        if len(ranking_pages) >= 2:
            risk, rec = "high", f"already split across {len(ranking_pages)} ranking pages in Search Console: consolidate into the strongest one"
        elif ranking_pages and it.get("action") != "refresh":
            risk, rec = "high", f"{ranking_pages[0]} already gets impressions for this query: refresh it instead of a new page"
        elif top >= 0.9:
            risk, rec = "high", f"near-duplicate of {conflicts[0]['ref']}: refresh/merge, or pick a different primary keyword"
        elif top >= 0.6:
            risk, rec = "medium", f"overlaps {conflicts[0]['ref']}: differentiate intent/angle and interlink both pages"
        else:
            risk, rec = "low", "no overlap found"
        out.append({"id": it.get("id", i + 1), "title": it.get("title", ""), "primary_keyword": it.get("primary_keyword", ""),
                    "risk": risk, "recommendation": rec, "conflicts": conflicts[:5], "gsc_pages": ranking_pages[:5]})
    if a.json:
        print(json.dumps(out, indent=1, ensure_ascii=False))
    else:
        for r in out:
            print(f"[{r['risk'].upper():<6}] #{r['id']} {r['primary_keyword']}: {r['recommendation']}")
    sys.exit(1 if any(r["risk"] == "high" for r in out) else 0)


if __name__ == "__main__":
    main()
