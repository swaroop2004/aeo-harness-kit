#!/usr/bin/env python3
"""Watch competitors' content: read each competitor's sitemaps and list pages that are new or updated since the last run.

Usage: python infra/scripts/competitor_watch.py <slug> [--all] [--max-urls 5000] [--json]
  Default: competitors in config.json with type "direct" or "both". --all includes "content" competitors too.
Writes knowledge/competitors/<domain>.json (url -> lastmod snapshot) and knowledge/competitors/watch-<date>.md (what changed).
The first run for a domain records a baseline and reports nothing as new. Read-only: it only fetches public sitemaps.
"""
import argparse, gzip, json, re, sys, time, urllib.error, urllib.request
from urllib.parse import urlparse
from common import client_dir, read_json, write_json, today, now, load_config

CONTENT_HINT = re.compile(r"/(blog|blogs|resources|guides?|learn|articles?|insights|news|academy|docs|knowledge|case-stud|glossary|compare|vs|alternatives)", re.I)


def get(url, timeout=15):
    if not url.startswith(("http://", "https://")):
        url = "https://" + url.lstrip("/")
    req = urllib.request.Request(url, headers={"User-Agent": "aeo-harness-watch/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(20_000_000)
            if url.endswith(".gz") or data[:2] == b"\x1f\x8b":
                data = gzip.decompress(data)
            return r.status, data.decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return None, str(e)[:200]


def sitemaps_for(domain):
    status, robots = get(f"https://{domain}/robots.txt")
    found = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots) if status == 200 else []
    found = [u if u.startswith("http") else "https://" + u.lstrip("/") for u in found]
    return found or [f"https://{domain}/sitemap.xml"]


def read_sitemaps(domain, max_urls, max_children=10, budget_s=45):
    """Bounded per domain: at most max_children sitemap files and budget_s seconds, content sitemaps first."""
    urls, queue, seen, errors, start = {}, sitemaps_for(domain), set(), [], time.monotonic()
    while queue and len(urls) < max_urls and len(seen) < max_children and time.monotonic() - start < budget_s:
        sm = queue.pop(0)
        if sm in seen:
            continue
        seen.add(sm)
        status, xml = get(sm)
        if status != 200:
            errors.append({"sitemap": sm, "status": status})
            continue
        if "<sitemapindex" in xml:
            children = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)
            # content sitemaps first (post-sitemap.xml, blog sitemap...), then the rest
            queue.extend(sorted(children, key=lambda u: 0 if CONTENT_HINT.search(u) or "post" in u else 1))
            continue
        for block in re.findall(r"<url>(.*?)</url>", xml, re.S):
            loc = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", block)
            if not loc:
                continue
            mod = re.search(r"<lastmod>\s*([^<\s]+)\s*</lastmod>", block)
            urls[loc.group(1)] = mod.group(1)[:10] if mod else None
            if len(urls) >= max_urls:
                break
    return urls, {"sitemaps_read": len(seen), "errors": errors, "truncated": len(urls) >= max_urls or bool(queue)}


def diff(previous, current):
    new = sorted(u for u in current if u not in previous)
    updated = sorted(u for u in current if u in previous and current[u] and current[u] != previous[u])
    removed = sorted(u for u in previous if u not in current)
    return new, updated, removed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("client"); ap.add_argument("--all", action="store_true")
    ap.add_argument("--max-urls", type=int, default=5000); ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    root = client_dir(a.client) / "knowledge" / "competitors"
    comps = [c for c in load_config(a.client).get("competitors", []) if c.get("domain")
             and (a.all or c.get("type") in ("direct", "both"))]
    report, lines = [], [f"# Competitor content watch {today()}", "",
                         "New and updated pages from competitors' sitemaps. Content-like URLs first. First run per domain = baseline.", ""]
    for c in comps:
        domain = urlparse("https://" + c["domain"]).hostname
        snap_path = root / f"{domain}.json"
        prev = read_json(snap_path, {})
        urls, meta = read_sitemaps(domain, a.max_urls)
        if not urls:
            lines += [f"## {c['name']} ({domain})", f"No sitemap URLs read: {meta['errors'][:2]}", ""]
            report.append({"competitor": c["name"], "domain": domain, "error": meta["errors"][:3]})
            continue
        baseline = not prev.get("urls")
        new, updated, removed = ([], [], []) if baseline else diff(prev["urls"], urls)
        if meta["truncated"] or prev.get("meta", {}).get("truncated"):
            removed = []  # a partial read cannot prove a page is gone
            urls = {**prev.get("urls", {}), **urls}  # keep what earlier runs saw
        write_json(snap_path, {"domain": domain, "name": c["name"], "checked_at": now(), "meta": meta, "urls": urls})
        rank = lambda u: (0 if CONTENT_HINT.search(urlparse(u).path) else 1, u)
        report.append({"competitor": c["name"], "domain": domain, "baseline": baseline, "urls": len(urls),
                       "new": sorted(new, key=rank), "updated": sorted(updated, key=rank), "removed": removed})
        lines.append(f"## {c['name']} ({domain}): {len(urls)} URLs" + (" (baseline recorded)" if baseline else ""))
        if not baseline:
            lines.append(f"{len(new)} new, {len(updated)} updated, {len(removed)} removed.")
            for label, items in (("New", new), ("Updated", updated)):
                for u in sorted(items, key=rank)[:15]:
                    lines.append(f"- {label}: {u} ({urls.get(u) or 'no lastmod'})")
        if meta["truncated"]:
            lines.append("(partial read: sitemap file or time limit reached; removals not reported)")
        lines.append("")
    write_json(root / f"watch-{today()}.json", {"client": a.client, "at": now(), "competitors": report})
    (root / f"watch-{today()}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1)[:4000] if a.json else str(root / f"watch-{today()}.md"))


if __name__ == "__main__":
    main()
