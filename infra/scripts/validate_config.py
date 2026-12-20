#!/usr/bin/env python3
"""Check a client's config.json has everything the other skills rely on. Exit 0 = valid, 1 = problems (listed).
Usage: validate_config.py <slug> [--json]"""
import json, sys
from common import client_dir, read_json, TEMPLATES

REQUIRED = [  # (dotted path, type, why it matters)
    ("client.name", str, "used in every report and content byline"),
    ("client.website", str, "crawl, audit and sync start here"),
    ("brand.aliases", list, "evals look for these names in AI answers"),
    ("brand.domains", list, "evals check whether AI answers cite these domains"),
    ("product.summary", str, "content angle and evals depend on it"),
    ("audience.primary", list, "planning and tone depend on it"),
    ("competitors", list, "competitor research, plans and evals"),
    ("objective.primary", str, "every content plan is ranked against it"),
    ("timeline.horizon", str, "plan pacing"),
    ("cadence.new_per_month", int, "how many new pages /plan-content proposes"),
    ("cadence.refreshes_per_month", int, "how many refreshes /plan-content proposes"),
    ("content_types", list, "which structures /generate-content uses"),
    ("content_structures", dict, "field layout per content type"),
    ("website.sections", list, "where new pages go and internal links come from"),
]

# 2026-11-16 (brand perspective): the client's lens and product placement. Placeholders: an empty value WARNS ("fill this"),
# never fails, so no existing client breaks. content_lint reads name + category_terms for its placement warnings.
LENS_FIELDS = [
    ("product.name", str, "the product as pages name it (\"How <product> does <job>\"); placement lint looks for it"),
    ("product.category_terms", list, "the category words a page names early; placement lint looks for them"),
    ("product.lens", str, "what the company believes about its category: the 'why' every page argues from"),
    ("product.does_reader_job", str, "how the product does the reader's job, concretely; the core section is built on it"),
]


def get(d, path):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def check(slug):
    d = client_dir(slug)
    cfg = read_json(d / "knowledge" / "config.json")
    if cfg is None:
        return ["knowledge/config.json is missing"]
    problems = []
    for path, typ, why in REQUIRED:
        v = get(cfg, path)
        empty = v in (None, "", [], {}) or (isinstance(v, list) and all(x in ("", {}, None) or
                 (isinstance(x, dict) and not any(x.values())) for x in v))
        if empty:
            problems.append(f"{path} is empty ({why})")
        elif not isinstance(v, typ) or (typ is int and isinstance(v, bool)):
            problems.append(f"{path} should be {typ.__name__}, found {type(v).__name__}")
        elif typ is int and v < 0:
            problems.append(f"{path} must be nonnegative")
    for t in cfg.get("content_types", []):
        if t not in cfg.get("content_structures", {}):
            if not (TEMPLATES / "content-structures" / f"{t}.json").exists():
                problems.append(f"content type '{t}' has no structure in config and no template")
            else:
                problems.append(f"content_structures.{t} missing (copy from infra/templates/content-structures/{t}.json)")
    for f in ("design-guideline.json", "client-profile.md"):
        if not (d / "knowledge" / f).exists():
            problems.append(f"knowledge/{f} is missing")
    return problems


def warnings(slug):
    """Placeholders to fill (never a failure)."""
    cfg = read_json(client_dir(slug) / "knowledge" / "config.json") or {}
    out = []
    for path, typ, why in LENS_FIELDS:
        v = get(cfg, path)
        if v is None:
            out.append(f"{path} is missing: add it (copy the empty placeholder from infra/templates/config.template.json) and fill it ({why})")
        elif not isinstance(v, typ):
            out.append(f"{path} should be {typ.__name__}, found {type(v).__name__} ({why})")
        elif v in ("", []) or (isinstance(v, list) and not any(isinstance(x, str) and x.strip() for x in v)):
            out.append(f"{path} is an empty placeholder: fill this ({why})")
    return out


if __name__ == "__main__":
    slug = sys.argv[1]
    probs = check(slug)
    warns = warnings(slug)
    if "--json" in sys.argv:
        print(json.dumps({"client": slug, "valid": not probs, "problems": probs, "warnings": warns}, indent=1))
    else:
        print(("VALID " if not probs else "INVALID ") + slug)
        for p in probs:
            print("  -", p)
        for w in warns:
            print("  WARN", w)
    sys.exit(1 if probs else 0)
