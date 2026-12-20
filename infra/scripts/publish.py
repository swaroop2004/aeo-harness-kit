#!/usr/bin/env python3
"""Hand approved content over for posting and start outcome tracking once it is live.

  python infra/scripts/publish.py <slug> stage <final folder> [--dry-run]
      Approved (final/) content only: review.json must match the current artifact hash. Builds <folder>/handoff/ with
      everything needed to post the page in any CMS (page.md, preview.html, structured-data.html, meta.json, images/,
      HOW-TO-POST.md) and writes <folder>/publication.json with stage `ready_to_post`.
  python infra/scripts/publish.py <slug> live <final folder> --url <live url> [--date YYYY-MM-DD] [--change new|refresh] [--dry-run]
      After the page is posted: checks the URL answers 200 and shows the page title, then records an outcome annotation
      (knowledge/outcomes/) so 28/56/90-day reviews are queued by outcomes.py.

Nothing here posts to a website. A person copies the hand-off into the CMS. Outward steps need approval (CLAUDE.md rule 5).
"""
import argparse, datetime as dt, html, json, re, shutil, subprocess, sys, urllib.request
from common import ROOT, client_dir, client_path, read_json, write_json, now, append_changelog, front_matter, load_config
from quality import readiness

META_KEYS = ("title", "meta_description", "slug", "url", "author", "reviewer", "published", "last_updated", "content_type",
             "target_keyword", "secondary_keywords", "cover_image", "cover_alt")


def folder_path(slug, folder):
    if "/" in folder or "\\" in folder or folder in (".", ".."):
        raise ValueError("Give the folder name inside output/content/final/")
    d = client_path(slug, client_dir(slug) / "output/content/final" / folder, "output/content")
    if not d.is_dir():
        raise ValueError(f"{folder} is not in final/: approve it first with workflow.py (review -> final, named reviewer)")
    return d


def approved(slug, d):
    ready = readiness(d, slug)
    review = read_json(d / "review.json", {})
    problems = list(ready["failures"])
    if review.get("decision") != "approved" or not review.get("reviewer"):
        problems.append("no review.json approval: move it with workflow.py --to final --reviewer <name> --hash <artifact hash>")
    elif review.get("artifact_hash") != ready["artifact_hash"]:
        problems.append("content changed after approval: re-review it (final -> review -> final)")
    return problems, ready["artifact_hash"]


def build_handoff(d, slug, dry):
    """Write handoff/ next to the content. Returns the list of files it holds (or would hold)."""
    doc = read_json(d / "content.json", {})
    meta = {k: doc.get("meta", {}).get(k) for k in META_KEYS if doc.get("meta", {}).get(k) not in (None, "")}
    images = sorted(p for p in (d / "images").glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"))
    files = ["page.md", "preview.html", "structured-data.html", "meta.json", "HOW-TO-POST.md"] + [f"images/{p.name}" for p in images]
    if dry:
        return files
    p = subprocess.run(["node", str(ROOT / "infra/scripts/render_content.mjs"), str(d), "--client", slug],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise ValueError(f"preview render failed: {(p.stderr or p.stdout).strip()[-400:]}")
    out = d / "handoff"
    (out / "images").mkdir(parents=True, exist_ok=True)
    (out / "page.md").write_text(doc.get("body_markdown", "") + "\n", encoding="utf-8")
    shutil.copy2(d / "preview.html", out / "preview.html")
    blocks = doc.get("schema_jsonld") or {}
    graph = blocks if isinstance(blocks, list) else [blocks]
    (out / "structured-data.html").write_text(
        "\n".join(f'<script type="application/ld+json">\n{json.dumps(g, indent=2, ensure_ascii=False)}\n</script>' for g in graph if g) + "\n",
        encoding="utf-8")
    write_json(out / "meta.json", meta)
    for img in images:
        shutil.copy2(img, out / "images" / img.name)
    (out / "HOW-TO-POST.md").write_text(f"""# How to post this page

1. Create a new post or page in your CMS at this URL: {meta.get('url', '(see meta.json)')}
2. Title: {meta.get('title', '')}
   Meta description: {meta.get('meta_description', '')}
3. Body: paste `page.md` (Markdown) or copy the article from `preview.html` opened in a browser.
4. Upload everything in `images/` and point each image in the body at its uploaded URL. Keep the alt text.
   Cover image: {meta.get('cover_image', 'images/cover.png')} (alt: {meta.get('cover_alt', '')})
5. Paste `structured-data.html` into the page head (or your CMS's custom code / schema field).
6. Set the author and dates from `meta.json`, publish, then tell the harness:
   /publish {slug} {d.name} --live <the live URL>
""", encoding="utf-8")
    return files


def check_live(url, title):
    req = urllib.request.Request(url, headers={"User-Agent": "aeo-harness-verify/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        status, body = r.status, r.read(2_000_000).decode("utf-8", "replace")
    page = html.unescape(re.sub(r"\s+", " ", body))
    words = [w for w in re.findall(r"[a-z0-9]+", (title or "").lower()) if len(w) > 3]
    seen = sum(1 for w in words if w in page.lower())
    return {"status": status, "title_words_found": f"{seen}/{len(words)}", "ok": status == 200 and (not words or seen >= 0.6 * len(words))}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("client"); ap.add_argument("cmd", choices=["stage", "live"]); ap.add_argument("folder")
    ap.add_argument("--url"); ap.add_argument("--date"); ap.add_argument("--change", default="new", choices=["new", "refresh"])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    try:
        d = folder_path(a.client, a.folder)
        problems, artifact = approved(a.client, d)
        if problems:
            raise ValueError("not ready to publish:\n  " + "\n  ".join(problems))
        fm, _ = front_matter((d / "content.md").read_text(encoding="utf-8"))
        record = read_json(d / "publication.json", {}) or {"schema_version": 1, "client": a.client, "folder": a.folder}
        if a.cmd == "stage":
            pending = read_json(d / "content.json", {}).get("qa", {}).get("links", {}).get("pending_internal_links", [])
            if pending:
                print("WARNING: links to pages that are not live yet (post those first or the links break): " + ", ".join(pending))
            files = build_handoff(d, a.client, a.dry_run)
            print(json.dumps({"handoff": str((d / "handoff").relative_to(ROOT)).replace("\\", "/"), "files": files,
                              "dry_run": a.dry_run}, indent=1))
            if a.dry_run:
                return
            record.update(stage="ready_to_post", staged_at=now(), artifact_hash=artifact, handoff="handoff/")
            write_json(d / "publication.json", record)
            append_changelog(a.client, f"publish: {a.folder} hand-off package built (ready_to_post)")
            return
        # live
        if not a.url:
            raise ValueError("--url <live url> is required")
        site = load_config(a.client).get("client", {}).get("website", "")
        if not site or not a.url.startswith(site.rstrip("/")):
            raise ValueError(f"URL must be on the client's website ({site})")
        if record.get("artifact_hash") and record["artifact_hash"] != artifact:
            raise ValueError("content changed since it was staged: stage it again first")
        live = check_live(a.url, fm.get("title"))
        print(json.dumps({"live_check": live}))
        if not live["ok"]:
            raise ValueError("the live page did not answer 200 with this title; check the URL or wait until it is posted")
        published = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
        tz = load_config(a.client).get("client", {}).get("timezone") or "UTC"
        change = {"client": a.client, "content_id": read_json(d / "content.json", {}).get("content_id"), "url": a.url,
                  "published_at": published.isoformat(), "change_type": a.change,
                  "hypothesis": f"'{fm.get('title')}' earns search and AI-answer visibility for '{fm.get('target_keyword')}'",
                  "success_metric": {"metric": "clicks", "source": "gsc", "timezone": tz},
                  "baseline_period": {"from": (published - dt.timedelta(days=28)).isoformat(),
                                      "to": (published - dt.timedelta(days=1)).isoformat(), "timezone": tz},
                  "target_keyword": fm.get("target_keyword"), "artifact_hash": artifact}
        if a.dry_run:
            print(json.dumps({"would_record": change}, indent=1))
            return
        import outcomes
        changes_file = client_dir(a.client) / "knowledge/outcomes/changes" / f"{published.isoformat()}_{a.folder}.json"
        write_json(changes_file, {"client": a.client, "changes": [change]})
        outcomes.annotate(a.client, changes_file)
        record.update(stage="posted", url=a.url, published_at=published.isoformat(), live_check=live, verified_at=now(),
                      reviews_due=[(published + dt.timedelta(days=n)).isoformat() for n in (28, 56, 90)])
        write_json(d / "publication.json", record)
        append_changelog(a.client, f"publish: {a.folder} live at {a.url}; outcome reviews due {', '.join(record['reviews_due'])}")
    except (ValueError, OSError) as e:
        ap.exit(1, str(e) + "\n")


if __name__ == "__main__":
    main()
