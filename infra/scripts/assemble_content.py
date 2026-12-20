#!/usr/bin/env python3
"""Assemble the final content.json for a content folder from content.md (the page) + research.json (the evidence),
running the gates and recording their results. This is the machine-readable output of /generate-content.
Usage: assemble_content.py <content dir> --client <slug>
content dir: clients/<slug>/output/content/<stage>/<YYYY-MM-DD>_<topic-slug>/
research.json (written by the writer): {"short_answer", "key_numbers": [{"value","label","source_url"}], "jtbd_questions": [...],
  "competitor_gaps": [...], "original_elements": [...], "fact_ledger": [{"claim","value","sources":[url,...],"status":"verified"}],
  "sources": [{"n","publisher","title","date","url"}], "internal_links": [...], "client_data_requests": [...],
  "structure_fields": {...}, "schema_jsonld": {...} (optional extras: schema_build.py builds the standard types from the page)}
Exit 0 = content.json written and every gate passed; 1 = written but a gate failed (see qa)."""
import argparse, json, re, subprocess, sys, pathlib
from common import ROOT, client_dir, client_path, read_json, write_json, front_matter, now, TEMPLATES
from content_lint import lint
from quality import artifact_hash, document_hash, evidence_check, editorial_check, link_check, schema_check, new_content_missing
from contracts import validate
from schema_build import merged as build_schema, expected_types, faq_pairs
from facts import check as facts_check

ap = argparse.ArgumentParser()
ap.add_argument("dir")
ap.add_argument("--client", required=True)
a = ap.parse_args()
d = client_path(a.client, pathlib.Path(a.dir), 'output/content')
client_dir(a.client)
md_path = d / "content.md"
if not md_path.exists():
    sys.exit(f"{md_path} missing")
raw = md_path.read_text(encoding="utf-8")
fm, body = front_matter(raw)
research = read_json(d / "research.json", {})
ctype = fm.get("content_type", "blog")
structure = read_json(client_dir(a.client) / "knowledge" / "config.json", {}).get("content_structures", {}).get(ctype) \
    or read_json(TEMPLATES / "content-structures" / f"{ctype}.json", {})

qa = {"lint": lint(str(md_path), a.client)}
p = subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / 'infra/scripts/prose_check.py'), str(md_path), '--json'],
                   capture_output=True, text=True, encoding='utf-8', timeout=120)
qa['prose'] = {'pass': p.returncode == 0, 'output': p.stdout[-3000:]}
qa['editorial'] = editorial_check(research, qa['lint'].get('client_placement'))  # v2 rubric only for pages carrying angle fields (2026-11-16)
schema = build_schema(d, a.client, research.get('schema_jsonld'))  # built from the page; writer-only types (HowTo, Dataset...) kept
qa['schema'] = schema_check(schema, expected_types(d, a.client))
qa['links'] = link_check(body, a.client)
qa['facts'] = facts_check(a.client, md_path)  # confirm/internal facts and stale wordings from knowledge/facts.json
srcdir = d / "sources"
if srcdir.is_dir() and any(srcdir.iterdir()):
    q = subprocess.run([sys.executable, str(ROOT / "infra/scripts/quote_check.py"), str(md_path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    qa["quote_check"] = {"pass": q.returncode == 0, "output": q.stdout.strip()[-1500:]}
    t = subprocess.run([sys.executable, str(ROOT / "infra/scripts/trace_figures.py"), str(md_path), "--"] +
                       [str(p) for base in (srcdir, d / 'data') for p in base.rglob("*") if p.is_file() and '__pycache__' not in p.parts], capture_output=True, text=True, encoding="utf-8", errors="replace")
    qa["trace_figures"] = {"pass": t.returncode == 0, "output": t.stdout.strip()[-1500:]}
else:
    qa["quote_check"] = {"pass": False, "output": "no sources/ folder: save every page you quote or take a figure from"}
ledger = research.get("fact_ledger", [])
qa['fact_ledger'] = evidence_check(research, d, a.client)
weak = qa['fact_ledger']['failures']
missing = [f for f in structure.get("fields", []) if f not in fm and f not in research.get("structure_fields", {})
           and f not in ("body", "faq", "sources", "cover_image", "cover_alt", "reviewer", "secondary_keywords", "related")]
# 2026-11-16 (R6): pages planned from this date also carry fields_for_new_content (client_section, cta); older pages unchanged.
missing += [f for f in new_content_missing(research, fm, structure, read_json(TEMPLATES / "content-structures" / f"{ctype}.json", {}))
            if f not in missing]
qa["structure"] = {"pass": not missing, "content_type": ctype, "missing_fields": missing}
imgs = sorted(str(p.relative_to(d)).replace("\\", "/") for p in (d / "images").glob("*.png")) if (d / "images").is_dir() else []
cover = next((i for i in imgs if "cover" in i), "")
qa["visuals"] = {"pass": bool(cover) and len(imgs) - 1 >= structure.get("visuals", {}).get("min_in_content", 1),
                 "cover": cover, "count": len(imgs)}

faq = faq_pairs(body, plain=False)
# Local gate (2026-10-30, qa r3): every "### " heading in the FAQ section must become a FAQ item, and the JSON-LD must carry
# FAQPage when there is one. Upstream's FAQ_RE/schema_build now do the one-line question + rebuild-from-page; this keeps the count check
# (a heading without "?" is silently dropped from the structured data otherwise).
_faq_md = re.split(r"\r?\n## (?!FAQ)", body.split("\n## FAQ", 1)[-1], maxsplit=1)[0] if "## FAQ" in body else ""
n_h3 = len(re.findall(r"^### ", _faq_md, re.M))
_types = set(qa['schema'].get('types', []))
qa["faq_schema"] = {"pass": len(faq) == n_h3 and (not n_h3 or "FAQPage" in _types),
                    "faq_items": len(faq), "faq_headings": n_h3}
doc = {
    "schema_version": 2, "client": a.client, "artifact_hash": artifact_hash(d, a.client),
    "meta": {k: fm.get(k) for k in fm},
    "stage": d.parent.name, "folder": str(d.relative_to(ROOT)).replace("\\", "/"), "assembled": now(),
    "short_answer": research.get("short_answer", ""), "key_numbers": research.get("key_numbers", []),
    "structure": {"content_type": ctype, "fields": research.get("structure_fields", {})},
    "body_markdown": body.strip(),
    "faq": [{"question": q.strip(), "answer": " ".join(a_.split())} for q, a_ in faq],
    "images": [{"file": i, "role": "cover" if "cover" in i else "in-content"} for i in imgs],
    "sources": research.get("sources", []), "fact_ledger": ledger, "internal_links": research.get("internal_links", []),
    "jtbd_questions": research.get("jtbd_questions", []), "competitor_gaps": research.get("competitor_gaps", []),
    "original_elements": research.get("original_elements", []), "client_data_requests": research.get("client_data_requests", []),
    "schema_jsonld": schema, "qa": qa,
}
doc['content_id'] = research.get('content_id') or read_json(d / 'content.json', {}).get('content_id') or __import__('hashlib').sha256(
    (a.client + ':' + str(fm.get('slug', d.name))).encode()).hexdigest()[:24]
contract_errors = validate('content', doc)
qa['contract'] = {'pass': not contract_errors, 'failures': contract_errors}
doc['document_hash'] = document_hash(doc)
write_json(d / "content.json", doc)
gates = {k: v.get("pass") for k, v in qa.items()}
print(f"content.json written: {d / 'content.json'}")
for k, v in gates.items():
    print(f"  {'PASS' if v else 'FAIL'} {k}")
for f in qa["lint"]["fails"][:20]:
    print("    lint:", f)
if weak:
    print("    weak claims:", weak[:5])
if missing:
    print("    missing fields:", missing)
sys.exit(0 if all(gates.values()) else 1)
