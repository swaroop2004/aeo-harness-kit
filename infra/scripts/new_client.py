#!/usr/bin/env python3
"""Create clients/<slug>/ from clients/_template/ with a blank config. Never overwrites an existing client.
Usage: new_client.py <slug> --website <url> [--name "Client Name"]"""
import argparse, shutil, sys
from common import CLIENTS, TEMPLATES, read_json, write_json, today, slugify, append_changelog

ap = argparse.ArgumentParser()
ap.add_argument("slug")
ap.add_argument("--website", required=True)
ap.add_argument("--name", default="")
a = ap.parse_args()

slug = slugify(a.slug)[:61].rstrip('-')
if not slug:
    sys.exit('Client slug must contain letters or digits')
dest = CLIENTS / slug
if dest.exists():
    sys.exit(f"clients/{slug} already exists; not touching it.")
shutil.copytree(CLIENTS / "_template", dest)
cfg = read_json(TEMPLATES / "config.template.json")
site = a.website if a.website.startswith("http") else "https://" + a.website
cfg["client"].update(name=a.name or slug, slug=slug, website=site.rstrip("/"), created=today(), updated=today())
write_json(dest / "knowledge" / "config.json", cfg)
append_changelog(slug, f"client folder created for {site}")
print(f"created clients/{slug}")
