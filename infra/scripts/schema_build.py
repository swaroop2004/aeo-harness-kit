#!/usr/bin/env python3
"""Build JSON-LD structured data for a content folder from content.md front matter, the FAQ and the client config.
Types follow the content type's `schema_org` list (infra/templates/content-structures/<type>.json or config.content_structures)
plus FAQPage (when the page has a FAQ), Person (author) and Organization (publisher).

Usage: schema_build.py <content dir> --client <slug> [--write]   (--write saves research.json.schema_jsonld)
Library: build(d, slug) -> {"@context": "https://schema.org", "@graph": [...]}; merged(d, slug, writer_schema) keeps writer-only types

Only facts already on the page or in config.json are used: nothing is invented. Missing optional facts are left out."""
import argparse, json, pathlib, re, sys
from urllib.parse import urljoin
from common import client_dir, client_path, read_json, write_json, front_matter, TEMPLATES

# Question stays on its own line ([^\n]); the answer runs to the next ### / ## heading.
FAQ_RE = re.compile(r"^### ([^\n]+\?)[ \t]*\r?\n+(.+?)(?=\r?\n### |\r?\n## |\Z)", re.S | re.M)


def _plain(md):
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)
    md = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", md)
    md = re.sub(r"[*_`>#]", "", md)
    return " ".join(md.split())


def faq_pairs(body, plain=True):
    """[(question, answer)] from the '## FAQ' section only (stops at the next ## heading)."""
    if "## FAQ" not in body:
        return []
    part = re.split(r"\r?\n## (?!FAQ)", body.split("\n## FAQ", 1)[-1], maxsplit=1)[0]
    return [(q.strip(), _plain(a) if plain else a.strip()) for q, a in FAQ_RE.findall(part)]


def split_person(value):
    """'Name, Job title' -> (name, job title)."""
    if not value:
        return None, None
    name, _, title = str(value).partition(",")
    return name.strip() or None, title.strip() or None


def required_types(ctype, slug):
    cfg = read_json(client_dir(slug) / "knowledge" / "config.json", {})
    structure = cfg.get("content_structures", {}).get(ctype) or read_json(TEMPLATES / "content-structures" / f"{ctype}.json", {})
    return list(structure.get("schema_org") or ["Article", "BreadcrumbList"])


def build(d, slug):
    d = pathlib.Path(d)
    cfg = read_json(client_dir(slug) / "knowledge" / "config.json", {})
    fm, body = front_matter((d / "content.md").read_text(encoding="utf-8"))
    site = (cfg.get("client", {}).get("website") or "").rstrip("/") + "/"
    org_name = cfg.get("client", {}).get("name") or (cfg.get("brand", {}).get("aliases") or [slug])[0]
    ctype = fm.get("content_type", "blog")
    page_url = urljoin(site, str(fm.get("url") or fm.get("slug") or ""))
    types = required_types(ctype, slug)
    graph = []

    org = {"@type": "Organization", "@id": site + "#organization", "name": org_name, "url": site}
    same_as = cfg.get("brand", {}).get("same_as") or []
    if same_as:
        org["sameAs"] = same_as
    logo = (read_json(client_dir(slug) / "knowledge" / "design-guideline.json", {}).get("logo") or {}).get("src")
    if logo:
        org["logo"] = urljoin(site, logo)
    graph.append(org)

    author_name, author_title = split_person(fm.get("author"))
    author_ref = None
    if author_name and author_name != org_name:
        person = {"@type": "Person", "@id": page_url + "#author", "name": author_name, "worksFor": {"@id": org["@id"]}}
        if author_title:
            person["jobTitle"] = author_title
        authors = cfg.get("brand", {}).get("authors") or {}
        extra = authors.get(author_name) if isinstance(authors, dict) else None
        if isinstance(extra, dict):
            for k in ("url", "sameAs", "description"):
                if extra.get(k):
                    person[k] = extra[k]
        graph.append(person)
        author_ref = {"@id": person["@id"]}

    # Only a hosted (absolute) image URL is a fact; a local images/ path is not where the CMS will serve it.
    images = [u for u in (fm.get("cover_image_url"), fm.get("cover_image")) if isinstance(u, str) and u.startswith("http")][:1]

    main_type = next((t for t in types if t in ("BlogPosting", "Article", "WebPage", "TechArticle", "NewsArticle")), "Article")
    main = {"@type": main_type, "@id": page_url + "#main", "headline": fm.get("title"), "url": page_url,
            "mainEntityOfPage": page_url, "publisher": {"@id": org["@id"]}, "inLanguage": cfg.get("seo", {}).get("language", "en-US")}
    if fm.get("meta_description"):
        main["description"] = fm["meta_description"]
    if fm.get("published"):
        main["datePublished"] = str(fm["published"])
    if fm.get("last_updated") or fm.get("published"):
        main["dateModified"] = str(fm.get("last_updated") or fm["published"])
    main["author"] = author_ref or {"@id": org["@id"]}
    if images:
        main["image"] = images
    kw = [fm.get("target_keyword")] + (fm.get("secondary_keywords") if isinstance(fm.get("secondary_keywords"), list) else [])
    kw = [k for k in kw if k]
    if kw and main_type != "WebPage":
        main["keywords"] = ", ".join(kw)
    if fm.get("cluster") and main_type != "WebPage":
        main["articleSection"] = fm["cluster"]
    graph.append(main)

    # Breadcrumb from the URL path: Home > section > page
    path = [p for p in str(fm.get("url") or "").strip("/").split("/") if p]
    if "BreadcrumbList" in types and path:
        items, acc = [{"@type": "ListItem", "position": 1, "name": "Home", "item": site}], ""
        for i, part in enumerate(path, start=2):
            acc += "/" + part
            last = i == len(path) + 1
            items.append({"@type": "ListItem", "position": i, "name": fm.get("title") if last else part.replace("-", " ").title(),
                          "item": urljoin(site, acc.lstrip("/"))})
        graph.append({"@type": "BreadcrumbList", "@id": page_url + "#breadcrumb", "itemListElement": items})
        main["breadcrumb"] = {"@id": page_url + "#breadcrumb"}

    if "DefinedTerm" in types:
        term = fm.get("term") or fm.get("target_keyword")
        short = read_json(d / "research.json", {}).get("short_answer") or fm.get("meta_description")
        if term:
            dt = {"@type": "DefinedTerm", "@id": page_url + "#term", "name": term, "url": page_url}
            if short:
                dt["description"] = _plain(short)
            graph.append(dt)
            main["about"] = {"@id": dt["@id"]}

    if "Dataset" in types:
        ds = read_json(d / "research.json", {}).get("structure_fields", {}).get("dataset")
        if isinstance(ds, dict) and ds.get("name") and ds.get("description"):
            graph.append({"@type": "Dataset", "@id": page_url + "#dataset", "creator": {"@id": org["@id"]}, **ds})

    faq = faq_pairs(body)
    if faq:
        graph.append({"@type": "FAQPage", "@id": page_url + "#faq", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]})
    return {"@context": "https://schema.org", "@graph": graph}


def merged(d, slug, writer=None):
    """Built graph plus any writer-supplied nodes whose @type the builder does not produce (e.g. HowTo, Dataset, VideoObject)."""
    schema = build(d, slug)
    built = {n.get("@type") for n in schema["@graph"]}
    extra = writer.get("@graph", [writer]) if isinstance(writer, dict) and writer else (writer or [])
    for node in extra if isinstance(extra, list) else []:
        if isinstance(node, dict) and node.get("@type") and node.get("@type") not in built:
            schema["@graph"].append({k: v for k, v in node.items() if k != "@context"})
    return schema


def expected_types(d, slug):
    fm, body = front_matter((pathlib.Path(d) / "content.md").read_text(encoding="utf-8"))
    types = [t for t in required_types(fm.get("content_type", "blog"), slug) if t != "Dataset"]
    if faq_pairs(body):
        types.append("FAQPage")
    return types


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--client", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    d = client_path(a.client, pathlib.Path(a.dir), "output/content")
    schema = merged(d, a.client, read_json(d / "research.json", {}).get("schema_jsonld"))
    if a.write:
        r = read_json(d / "research.json", {})
        r["schema_jsonld"] = schema
        write_json(d / "research.json", r)
        print(f"schema_jsonld written to {d / 'research.json'}")
    else:
        print(json.dumps(schema, indent=1, ensure_ascii=False))
