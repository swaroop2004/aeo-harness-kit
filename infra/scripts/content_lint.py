#!/usr/bin/env python3
"""content_lint.py - the gate every draft passes before anyone reads it. Exit 0 = PASS, 1 = FAIL.
Usage: content_lint.py <content.md> [--client <slug>] [--json]
Rules = infra/templates/rules.default.json overlaid with clients/<slug>/knowledge/rules.json (client wins).
Builds on an earlier blog lint and the tropes list (tropes.fyi).
FAIL on: dashes (if banned); AI-writing tropes and banned phrases; hedges ("not sure", "N/A"...); process/self-citing phrases ("we found", "our homepage says"...); any mention of AI drafting;
blocked names; client forbidden patterns; a figure with no source link in its paragraph; bracketed citations; missing front matter;
title/meta/answer-box/FAQ/sources/internal-link/length rules; image alt/caption/file problems; dash or AI text inside SVG diagrams.
REPORT (not gates): sentence-length CV, Flesch-Kincaid grade, nominalizations, placeholders."""
import argparse, json, os, re, statistics, sys
from common import load_rules, front_matter, read_json, client_dir

DASHES = [("—", "em dash"), ("&mdash;", "em dash entity"), ("&#8212;", "em dash entity"), ("&#x2014;", "em dash entity"),
          ("–", "en dash"), ("&ndash;", "en dash entity"), ("―", "horizontal bar")]
# (regex, class) classes: A vocabulary, B inflated significance, C participle tails, D promo, E vague attribution, F summary closers,
# G negative parallelism, I copula avoidance, K chatbot artifacts, L filler, T tropes.fyi structures
BANNED = [
    (r"\bdelv(e|es|ing)\b", "A"), (r"\bcrucial\b", "A"), (r"\bpivotal\b", "A"), (r"\brobust\b", "A"), (r"\btapestry\b", "A"),
    (r"\btestament\b", "A"), (r"\bunderscor(e|es|ed|ing)\b", "A"), (r"\bshowcas(e|es|ed|ing)\b", "A"), (r"\bmeticulous(ly)?\b", "A"),
    (r"\bintricat(e|acies)\b", "A"), (r"\bvibrant\b", "A"), (r"\bfoster(s|ed|ing)?\b", "A"), (r"\bgarner(s|ed|ing)?\b", "A"),
    (r"\bbolster(s|ed|ing)?\b", "A"), (r"\bboasts?\b", "A"), (r"\bleverag(e|es|ed|ing)\b", "A"), (r"\bmultifaceted\b", "A"),
    (r"\binterplay\b", "A"), (r"\b\w+ landscape\b", "A"), (r"\bdeep dive\b", "A"), (r"\bpalpable\b", "A"), (r"\bamidst\b", "A"),
    (r"(^|[.!?]\s+)additionally,", "A"), (r"\bmoreover\b", "A"), (r"\bfurthermore\b", "A"), (r"\bquietly\b", "A"),
    (r"\bfundamentally\b", "A"), (r"\bremarkabl[ey]\b", "A"), (r"\bnuanced?\b", "A"), (r"\bsynerg(y|ies|istic)\b", "A"),
    (r"\bholistic\b", "A"), (r"\bparadigm\b", "A"), (r"\becosystem of\b", "A"), (r"\bempower(s|ed|ing)?\b", "A"),
    (r"\b(stands|serves) as\b", "B/I"), (r"\bplays? an? (crucial|pivotal|vital|key|important) role\b", "B"), (r"\bsetting the stage\b", "B"),
    (r"\bmarks? a (shift|turning point)\b", "B"), (r"\bindelible\b", "B"), (r"\bdeeply rooted\b", "B"), (r"\breflects broader\b", "B"),
    (r",\s+(highlighting|underscoring|emphasizing|showcasing|reflecting|ensuring|fostering|contributing to)\b", "C"),
    (r"\bvaluable insights?\b", "C"),
    (r"\bgroundbreaking\b", "D"), (r"\brenowned\b", "D"), (r"\bseamless(ly)?\b", "D"), (r"\bcutting[- ]edge\b", "D"),
    (r"\bgame[- ]changer\b", "D"), (r"\bunlock(s|ed|ing)?\b", "D"), (r"\brevolutionar(y|ize)\b", "D"), (r"\bdiverse array\b", "D"),
    (r"\bin the heart of\b", "D"), (r"\bcommitment to\b", "D"), (r"\bnext[- ]level\b", "D"), (r"\bsupercharge\b", "D"),
    (r"\bworld[- ]class\b", "D"), (r"\bbest[- ]in[- ]class\b", "D"),
    (r"\b(experts|analysts|observers) (say|argue|agree|note)\b", "E"), (r"\bstudies (show|suggest)\b", "E"), (r"\bindustry reports\b", "E"),
    (r"\bin conclusion\b", "F"), (r"\bin summary\b", "F"), (r"(^|\n)overall,", "F"), (r"\bdespite (these|its) challenges\b", "F"),
    (r"\bat the end of the day\b", "F"),
    (r"\bnot (just|only|merely) [^.?!\n]{1,60}\bbut\b", "G"), (r"\bit'?s not [^.?!\n]{1,40}[,;.] it'?s\b", "G"),
    (r"\bno [a-z]+\. no [a-z]+\. just\b", "G"), (r"\bno [a-z]+, no [a-z]+, just\b", "G"),
    (r"\bfunctions as\b", "I"),
    (r"\bi hope this helps\b", "K"), (r"\bcertainly!", "K"), (r"\bgreat question\b", "K"), (r"\bas an ai\b", "K"),
    (r"\blet'?s (dive|explore|take a look|break (this|it) down)\b", "K"), (r"\bdive into\b", "K"),
    (r"\bhere'?s (what|why|how) you need to know\b", "K"), (r"\bhere'?s the (kicker|thing|catch)\b", "T"),
    (r"\bit'?s (important|worth) (to note|noting)\b", "L"), (r"\bit is (important|worth) (to note|noting)\b", "L"),
    (r"\bbased on available information\b", "L"), (r"\bin today'?s (fast[- ]paced|digital|ever)\b", "L"),
    (r"\bever[- ](evolving|changing)\b", "L"), (r"\bfast[- ]paced\b", "L"), (r"\bnavigat(e|ing) the (world|complexities)\b", "L"),
    (r"\brealm\b", "L"), (r"\bimagine a world\b", "T"), (r"\bthe (answer|truth|reality)\? \b", "T"),
    (r"\bwhether you'?re an? [^.?!]{1,40} or an? \b", "T"), (r"\bthe best part\?", "T"),
]
QUESTION_START = re.compile(r"^(what|how|why|when|where|which|who|whom|whose|should|can|could|do|does|did|is|are|was|will|would|must)", re.I)
FIG = re.compile(r"(?<![\w/#.-])(?:\$\s?\d[\d,.]*\s?(?:[kmb]|bn|million|billion)?|\d[\d,.]*\s?(?:%|pp|x\b|million|billion|bn\b)|\d{1,3}(?:,\d{3})+|\d+\.\d+)", re.I)
AI_RX = (r"(drafted|written|generated|produced|created)\s+(with|by|using)\s+(the\s+help\s+of\s+)?(an?\s+)?"
         r"(AI|ChatGPT|Claude|GPT-?\d*|Gemini|LLM|language model|artificial intelligence)\b|\bAI[- ](assistance|assisted|generated|written|drafted)\b"
         r"|\bas an AI\b|\b(this|the) (article|guide|post|page) (was|is) (generated|drafted)\b")


def blocks(body):
    out, cur = [], []
    for line in body.splitlines():
        if line.strip() == "":
            if cur:
                out.append("\n".join(cur)); cur = []
        else:
            cur.append(line)
    if cur:
        out.append("\n".join(cur))
    return out


def strip_md(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"`[^`]*`", "", s)
    return s.replace("**", "").replace("*", "").replace("> ", "")


def sentences(text):
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z\"(])", text) if len(x.split()) >= 3]


def syllables(w):
    w = re.sub(r"[^a-z]", "", w.lower())
    if not w:
        return 0
    s = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and s > 1:
        s -= 1
    return max(1, s)


PLACEHOLDER_RX = re.compile(r"^\s*(FILL\b|TODO\b|\[fill)", re.I)


def _term_index(text, term):
    """Word index of the first whole-term match of `term` in a lowercased space-joined text, or None."""
    t = term.strip().lower()
    if not t:
        return None
    m = re.search(r"(?<![\w-])" + re.escape(t) + r"(?![\w-])", text)
    return len(text[:m.start()].split()) if m else None


PLACEMENT_QWORD = re.compile(r"^(what|how|why|when|where|which|who|whom|whose|should|can|could|do|does|did|is|are|was|will|would|must)\b", re.I)
BYLINE_RX = re.compile(r"^[*_\s]*(by|written by|author:)\s", re.I)
CAPTION_RX = re.compile(r"^[*_\s]*(diagram|figure|fig\.|chart|image|photo|illustration|graphic|source|credit)s?\b[^:.]{0,12}:", re.I)


def prose_sections(lines):
    """2026-11-16 (R3b): BODY PROSE for client placement, as (section heading lowercased or "", text) pairs in page order.
    Excluded, because a brand name there is not the page arguing from the client: headings (H1-H6), the byline, image lines,
    captions (a wholly emphasised line right after an image, or a line opening "Diagram:/Figure 2:/Source:..."), table divider
    rows and HTML comments. Kept: the short answer, paragraphs, lists and TABLE CELLS (a comparison table is body content
    the reader reads as an argument). Frontmatter never reaches here; the caller drops Key takeaways and Sources."""
    out, cur, prev = [], "", ""
    for l in lines:
        t = l.strip()
        if not t:
            continue
        is_img = t.startswith("![") or t.lower().startswith(("<img", "<figure", "</figure"))
        emph = len(t) > 2 and t[0] in "*_" and t[-1] in "*_" and not t.startswith(("**", "__", "* ", "- "))
        if t.startswith("## "):
            cur = t[3:].strip().lower()
        elif t.startswith("#") or is_img or t.startswith("<!--") or re.match(r"^\|?\s*:?-{3,}", t):
            pass
        elif BYLINE_RX.match(t) or (emph and BYLINE_RX.match(t.strip("*_ "))):
            pass
        elif (emph and prev.startswith(("![", "<img", "<figure", "</figure"))) or CAPTION_RX.match(t) or t.lower().startswith("<figcaption"):
            pass
        else:
            out.append((cur, strip_md(t.replace("|", " ").lstrip("> "))))
        prev = t if not t.startswith("#") else ""
        if is_img:
            prev = t
    return out


def client_placement(slug, R, ctype, short_answer, visible, content_h2, sec, research_path, prose=None):
    """2026-11-16 (brand perspective, R3): WHERE the client sits in the page. Warnings only, never a failure.
    Reads config brand.aliases + product.name + product.category_terms; thresholds from rules.client_placement (per content
    type via by_type). Both are required: a category term early AND the brand/product named in the core.
    R3b (2026-11-16, after qa found the check blind): the brand position and the job section's body are measured on BODY
    PROSE (prose_sections), so a byline, caption or heading cannot stand in for the argument; the job section must also sit
    early (rules: job_section_within_question_h2, or job_section_within_h2_pct for reports) and show the product in its lead
    (job_section_lead_words). The client's own voice counts as the client (rules: self_reference_terms). No mention count."""
    cfg = read_json(client_dir(slug) / "knowledge/config.json", {}) if slug else {}
    P = dict(R.get("client_placement") or {})
    P.update((P.pop("by_type", None) or {}).get(ctype, {}))
    warns, info = [], {"content_type": ctype}
    if not P.get("enabled", True) or not slug:
        return warns, info
    name = (cfg.get("product") or {}).get("name") or ""
    brand = [a for a in (cfg.get("brand") or {}).get("aliases", []) if isinstance(a, str) and a.strip()]
    if isinstance(name, str) and name.strip():
        brand.append(re.sub(r"^the\s+", "", name.strip(), flags=re.I))
    cats = [c for c in (cfg.get("product") or {}).get("category_terms", []) if isinstance(c, str) and c.strip()]
    # The client's own voice ("we", "our store") is the client in prose on its own site; rules list the exact terms per client.
    voice = brand + [t for t in (P.get("self_reference_terms") or []) if isinstance(t, str) and t.strip()] if brand else []
    text = " ".join(visible).lower()
    n = len(visible)
    if prose is None:  # callers that do not pass prose keep the pre-R3b measure
        prose = [(h, "") for h in content_h2]
        ptext, pn = text, n
    else:
        ptext = " ".join(" ".join(t for _, t in prose).split()).lower()
        pn = len(ptext.split())
    first = lambda terms, tx=None: min((i for i in (_term_index(tx or text, t) for t in terms) if i is not None), default=None)
    has = lambda s, terms: any(_term_index(" ".join(s.split()).lower(), t) is not None for t in terms)
    if not cats:
        warns.append("client placement: product.category_terms is empty in config.json (fill this); category check skipped")
    else:
        ci = first(cats)
        info["category_first_word"] = ci
        lim = P.get("category_within_words")
        if lim is not None and not ((short_answer and has(strip_md(short_answer), cats)) or (ci is not None and ci < lim)):
            where = f"first named at word {ci} of {n}" if ci is not None else "never named"
            warns.append(f"client placement: no category term ({', '.join(cats)}) in the short answer or first {lim} words ({where})")
    if not brand:
        warns.append("client placement: brand.aliases and product.name are empty in config.json (fill this); brand checks skipped")
    else:
        bi = first(voice, ptext)
        pct = round(100 * bi / max(1, pn), 1) if bi is not None else None
        info.update(brand_first_word=bi, brand_first_pct=pct, body_words=pn, measured_on="body prose")
        lim = P.get("brand_first_within_pct")
        if bi is None:
            warns.append("client placement: the brand/product is never named in the body prose (bylines, captions and headings do not count)")
        elif lim is not None and pct > lim:
            warns.append(f"client placement: brand/product first named at word {bi} of {pn} of body prose ({pct}%; aim within the first {lim}%; bylines, captions and headings do not count)")
    if P.get("require_core_h2", True) and (brand or cats):
        core = [h for h in content_h2 if has(h, brand + cats)]
        info["core_h2_naming_client"] = core[:3]
        if not core:
            warns.append("client placement: no core-section H2 names the product or its category")
    rx = P.get("job_section_heading")
    if P.get("require_job_section", True) and rx and brand:
        label = name.strip() or brand[0]
        body = {}
        for h, t in prose:
            body[h] = body.get(h, "") + " " + t
        named = (brand + cats) if P.get("job_section_accepts_named_h2", True) else brand
        # The job section: an H2 matching job_section_heading, or (unless the type turns it off) an H2 naming the product or
        # its category; its BODY PROSE must name the product. A heading alone, or a caption under it, does not count.
        # The product must show up in the section's LEAD (job_section_lead_words, the house section-lead length): a section
        # that names it only in its last table row or closing line is about something else.
        cands = [h for h in content_h2 if re.search(rx, h, re.I) or has(h, named)]
        lead = P.get("job_section_lead_words")
        at = {h: first(voice, " ".join(body.get(h.lower(), "").split()).lower() or " ") for h in cands}
        jobs = [h for h in cands if at[h] is not None and (lead is None or at[h] < lead)]
        info["job_section"] = jobs[:1]
        if not jobs:
            bare = [h for h in cands if has(h, brand)]
            late = [h for h in cands if at[h] is not None]
            if late:
                warns.append(f"client placement: '## {late[0]}' shows {label} only at word {at[late[0]]} of its section; "
                             f"the first {lead} words should show {label} doing the reader's job")
            elif bare:
                warns.append(f"client placement: '## {bare[0]}' names {label} in the heading but its body prose never shows {label} doing the reader's job")
            else:
                eg = f" (e.g. '## How {label} ...')" if rx == r"^how\b" else ""
                warns.append(f"client placement: no core section whose H2 matches '{rx}' and shows {label} doing the reader's job{eg}")
        else:
            j = jobs[0]
            # Own question-word test: the module's QUESTION_START (upstream, line 49) ends in a literal backspace character
            # instead of \b, so it never matches; left as is (collaborator's code, it gates question_h2_share).
            qh = [h for h in content_h2 if h.rstrip().endswith("?") or PLACEMENT_QWORD.match(h)]
            qrank = 1 + sum(1 for h in content_h2[:content_h2.index(j)] if h in qh)
            rank = content_h2.index(j) + 1
            info.update(job_section_question_rank=qrank, job_section_h2_rank=rank, content_h2=len(content_h2))
            nq_lim, pct_lim = P.get("job_section_within_question_h2"), P.get("job_section_within_h2_pct")
            if nq_lim is not None and qrank > nq_lim:
                warns.append(f"client placement: the first section showing {label} doing the reader's job ('## {j}') is question H2 "
                             f"{qrank} of {len(qh)}; aim within the first {nq_lim} (move the section up; renaming a late H2 does not fix it)")
            # Report: findings come first, so the section only has to START within the first pct_lim% of content H2s and
            # may never be the closing one (with 4+ H2s the last always fails; with 3 the guard catches it).
            elif pct_lim is not None and (100 * (rank - 1) / max(1, len(content_h2)) >= pct_lim or rank == len(content_h2)):
                warns.append(f"client placement: the first section showing {label} doing the reader's job ('## {j}') is H2 {rank} of "
                             f"{len(content_h2)}; aim to start within the first {pct_lim}% of H2s and never as the closing section")
    if research_path and os.path.exists(research_path):
        try:
            rj = read_json(research_path, {})
        except ValueError:
            rj = {}
        keys = ("angle", "product_job", "entry")
        present = [k for k in keys if k in rj]
        if present:  # pages planned after 2026-11-16 carry the page angle; older pages are not asked for it
            for k in keys:
                v = rj.get(k)
                if not isinstance(v, str) or not v.strip():
                    warns.append(f"page angle: research.json {k} is missing or empty (copy it from the brief)")
                elif PLACEHOLDER_RX.match(v):
                    warns.append(f"page angle: research.json {k} is still a placeholder: fill this before review")
    return warns, info


def lint(path, slug):
    R = load_rules(slug)
    raw = open(path, encoding="utf-8").read()
    fm, body = front_matter(raw)
    # legacy front-matter names a client imported from another pipeline: rules.frontmatter_aliases {"old": "new"},
    # rules.content_type_aliases {"definition": "glossary"}
    for old, new in (R.get("frontmatter_aliases") or {}).items():
        if fm.get(old) not in (None, "") and fm.get(new) in (None, ""):
            fm[new] = fm[old]
    if isinstance(fm.get("content_type"), str):
        fm["content_type"] = (R.get("content_type_aliases") or {}).get(fm["content_type"], fm["content_type"])
    fails = []
    ph_rx = R.get("client_placeholder_regex") or r"(?!x)x"
    if R.get("ban_dashes", True):
        for ch, name in DASHES:
            if raw.count(ch):
                fails.append(f"dash: {name} x{raw.count(ch)}")
        odd = re.findall(r"&#(?:0*821[123]|[xX]0*201[345]);", raw)
        if odd:
            fails.append(f"dash: numeric entity x{len(odd)}")
        noncode = re.sub(r"`[^`]*`|https?://\S+", "", raw)
        if re.search(r"(?<![-!<|])--(?![->|])", re.sub(r"^---$", "", noncode, flags=re.M)):
            fails.append("dash: double hyphen used as a dash")
    for k in R.get("required_frontmatter", []):
        if k not in fm or fm[k] in ("", []):
            fails.append(f"front matter: missing {k}")
    ctype = fm.get("content_type", "") if isinstance(fm.get("content_type"), str) else ""
    t = fm.get("title", "") if isinstance(fm.get("title"), str) else ""
    md = fm.get("meta_description", "") if isinstance(fm.get("meta_description"), str) else ""
    lo, hi = R["title_chars"]
    if t and not lo <= len(t) <= hi:
        fails.append(f"title {len(t)} chars ({lo}-{hi})")
    lo, hi = R["meta_chars"]
    if md and not lo <= len(md) <= hi:
        fails.append(f"meta description {len(md)} chars ({lo}-{hi})")
    if R.get("url_pattern") and fm.get("url"):
        want = R["url_pattern"].format(**{k: v for k, v in fm.items() if isinstance(v, str)})
        if fm["url"] != want:
            fails.append(f"url '{fm['url']}' should be '{want}' (rules.url_pattern)")

    prose = re.sub(ph_rx, "", body)
    # 2026-10-30: keep a link's words (Our [warranty terms](url) give -> "Our warranty terms give") so phrase rules match across links
    prose_nc = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", prose)          # images out first (else "![alt]" -> "!alt")
    prose_nc = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", prose_nc)
    prose_nc = re.sub(r"`[^`]*`|https?://\S+", " ", prose_nc)
    prose_nc = re.sub(r"[ \t]{2,}", " ", prose_nc)
    hits = [f"{cls}:{m.group(0).strip()}" for rx, cls in BANNED for m in re.finditer(rx, prose_nc, re.I)]
    if R.get("ban_exclamation", True) and prose_nc.count("!") - prose_nc.count("![") > 0:
        hits.append("K:exclamation mark")
    if hits:
        fails.append(f"tropes/banned x{len(hits)}: " + ", ".join(hits[:15]))
    if R.get("ban_hedges", True):
        hh = [h for h in R.get("hedges", []) if re.search(rf"(?<![\w/]){re.escape(h)}(?![\w/])", prose_nc, re.I)]
        if hh:
            fails.append(f"hedge wording (drop the claim or verify it): {hh}")
    if R.get("ban_process_phrases", True):
        pp = [h for h in R.get("process_phrases", []) if re.search(rf"(?<![\w/]){re.escape(h)}(?![\w/])", prose_nc, re.I)]
        if pp:
            fails.append(f"process or self-citing wording (state the fact plainly in the client's voice, or cut it): {pp}")
    for name in R.get("blocked_names", []):
        if re.search(rf"\b{re.escape(name)}\b", raw, re.I):
            fails.append(f"blocked name: {name}")
    for fp in R.get("forbidden_patterns", []):
        for m in re.finditer(fp["regex"], prose_nc if fp.get("scope", "prose") == "prose" else raw, re.I | re.M):
            fails.append(f"client rule: {fp.get('message', fp['regex'])}: '{m.group(0)[:60]}'")
    if R.get("ban_ai_mentions", True):
        ai = re.search(AI_RX, raw, re.I)
        if ai:
            fails.append(f"process leak: mentions AI drafting: '{ai.group(0)}'")

    lines = body.splitlines()
    h1 = [l for l in lines if re.match(r"^# ", l)]
    if len(h1) != 1:
        fails.append(f"H1 count {len(h1)} (needs 1)")
    bl = blocks(body)
    i1 = next((i for i, b in enumerate(bl) if b.startswith("# ")), None)
    ab = next((b for b in bl[i1 + 1:i1 + 4] if b.startswith(">")), "") if i1 is not None else ""
    if not ab:
        fails.append("answer-first: no short-answer blockquote within the first blocks under the H1")
    else:
        abw = len(strip_md(ab).split())
        lo, hi = R["answer_box_words"]
        if not lo <= abw <= hi:
            fails.append(f"answer box {abw} words ({lo}-{hi})")
        if ctype == "glossary" and not re.search(r"\bis\b", " ".join(strip_md(ab).split()[:30])):
            fails.append("glossary: answer box has no 'X is' definition in its first 30 words")
    h2 = [l[3:].strip() for l in lines if l.startswith("## ")]
    SUMMARY_H2 = ("key takeaways",)
    content_h2 = [h for h in h2 if h.lower() not in ("faq", "sources", "frequently asked questions", "references") + SUMMARY_H2]
    need = 3 if ctype == "glossary" else R.get("min_content_h2", 4)
    if len(content_h2) < need:
        fails.append(f"only {len(content_h2)} content H2s (>= {need})")
    # --- AEO: question-led H2s, answer-first sections, citable section length, valid dates, JTBD coverage ---
    if ctype not in ("landing",):
        qh = [h for h in content_h2 if h.rstrip().endswith("?") or QUESTION_START.match(h)]
        share = R.get("question_h2_share", 0.75)
        if content_h2 and len(qh) / len(content_h2) < share:
            nonq = [h for h in content_h2 if h not in qh]
            fails.append(f"question H2s {len(qh)}/{len(content_h2)} (>= {int(share * 100)}% should be the reader's next question): {nonq[:3]}")
    kt_range = R.get("key_takeaways")
    if kt_range and ctype not in ("landing",):
        kt_idx = next((i for i, l in enumerate(lines) if l.strip().lower() == "## key takeaways"), None)
        first_content = next((i for i, l in enumerate(lines) if l.startswith("## ") and l[3:].strip().lower() not in SUMMARY_H2), len(lines))
        if kt_idx is None:
            fails.append(f"key takeaways: add a '## Key takeaways' section of {kt_range[0]}-{kt_range[1]} bullets before the first question H2")
        else:
            block = []
            for l in lines[kt_idx + 1:]:
                if l.startswith("#"):
                    break
                block.append(l)
            bullets = [l for l in block if re.match(r"^\s*[-*] ", l)]
            if kt_idx > first_content:
                fails.append("key takeaways: place the section before the first question H2 (after the short answer and byline)")
            if not kt_range[0] <= len(bullets) <= kt_range[1]:
                fails.append(f"key takeaways: {len(bullets)} bullets ({kt_range[0]}-{kt_range[1]}, one per main section)")
            long_b = [strip_md(b)[:50] for b in bullets if len(strip_md(b).split()) > R.get("key_takeaway_max_words", 35)]
            if long_b:
                fails.append(f"key takeaways: bullets over {R.get('key_takeaway_max_words', 35)} words: {long_b[:2]}")
            weak_b = [strip_md(b)[:50] for b in bullets if re.match(r"^\s*[-*]\s+(this|it|these|that|they)\b", strip_md(b).lstrip("-* "), re.I)
                      or re.match(r"^\s*[-*]\s+(this|it|these|that|they)\b", b, re.I)]
            if weak_b:
                fails.append(f"key takeaways: each bullet must stand alone (no This/It opener): {weak_b[:2]}")
            proof_b = [strip_md(b)[:50] for b in bullets if re.search(r"\]\(|https?://|\d", b)
                       or re.search(r"\b(according to|per (?:the )?[A-Z][\w'&.-]*|as [A-Z][^,]{0,40} (?:describes|reports|says|puts it|found))", strip_md(b))]
            if proof_b and R.get("key_takeaways_pointers_only", True):
                fails.append(f"key takeaways: key pointers only, no figures, links or source attributions (the proof stays in the body): {proof_b[:2]}")
    if re.search(r"(?mi)^\**key numbers:?\**\s*$|^## key numbers", body) and R.get("ban_key_numbers_list", True):
        fails.append("key numbers: remove the Key numbers list; put each figure in the section that uses it")
    md_table = re.search(r"^\|.*\|.*\|\s*$\n^\|[\s:|-]+\|", body, re.M)
    table_imgs = [a for a, src in re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", body) if re.search(r"\btable\b", a + " " + src, re.I)]
    if md_table and table_imgs and R.get("ban_table_images_with_text_table", True):
        fails.append(f"duplicate table: the page has a Markdown table and an image of a table; keep the embedded table only: {table_imgs[0][:60]}")
    sections, cur_h, buf = [], None, []
    for l in lines:
        if l.startswith("## ") or l.startswith("# "):
            if cur_h is not None:
                sections.append((cur_h, buf))
            cur_h, buf = (l[3:].strip() if l.startswith("## ") else None), []
        elif cur_h is not None:
            buf.append(l)
    if cur_h is not None:
        sections.append((cur_h, buf))
    lead_max, sec_max = R.get("section_lead_words", 60), R.get("section_max_words", 450)
    weak_leads, long_secs = [], []
    for h, ls in sections:
        if h.lower() in ("faq", "sources", "frequently asked questions", "references", "related") + SUMMARY_H2:
            continue
        paras = [b for b in blocks("\n".join(ls)) if not b.startswith(("![", "|", "#", "<", "*Diagram", "*Table", "*Chart", "*Source"))]
        if paras:
            first = strip_md(paras[0])
            first_sent = (sentences(first) or [first])[0]
            if re.match(r"^(this|it|these|that|they|those|here)\b", first_sent, re.I) or len(first_sent.split()) > lead_max:
                weak_leads.append(h)
        sub = re.split(r"(?m)^### ", "\n".join(ls))
        if max((len(strip_md(s).split()) for s in sub), default=0) > sec_max:
            long_secs.append(h)
    if weak_leads:
        fails.append(f"section leads: first sentence must answer the heading on its own (no 'This/It' opener, <= {lead_max} words): {weak_leads[:3]}")
    if long_secs:
        fails.append(f"citable passages: section or subsection over {sec_max} words without an H3: {long_secs[:3]}")
    import datetime as _dt
    dates = {}
    for k in ("published", "last_updated"):
        v = fm.get(k)
        if v not in (None, ""):
            try:
                dates[k] = _dt.date.fromisoformat(str(v)[:10])
            except ValueError:
                fails.append(f"dates: {k} '{v}' is not an ISO date (YYYY-MM-DD)")
    if "published" in dates and "last_updated" in dates and dates["last_updated"] < dates["published"]:
        fails.append("dates: last_updated is before published")
    if any(v > _dt.date.today() + _dt.timedelta(days=1) for v in dates.values()):
        fails.append("dates: a date is in the future")
    rj = os.path.join(os.path.dirname(path), "research.json")
    if os.path.exists(rj):
        try:
            jtbd = read_json(rj, {}).get("jtbd_questions") or []
        except ValueError:
            jtbd = []
        heads = [h.lower() for h in h2 + [l[4:].strip() for l in lines if l.startswith("### ")]]
        stop = {"a", "an", "the", "to", "of", "in", "for", "and", "or", "is", "are", "do", "does", "how", "what", "why", "when",
                "which", "who", "can", "should", "i", "we", "my", "our", "it", "with", "on", "vs", "be", "than", "much", "many"}
        uncovered = []
        for q in jtbd:
            q = q.get("question", "") if isinstance(q, dict) else str(q)
            terms = {w for w in re.findall(r"[a-z0-9]+", q.lower()) if w not in stop}
            if terms and not any(len(terms & set(re.findall(r"[a-z0-9]+", h))) >= max(1, round(len(terms) * 0.5)) for h in heads):
                uncovered.append(q)
        if uncovered:
            fails.append(f"jtbd coverage: {len(uncovered)} reader question(s) have no matching H2/H3/FAQ: {uncovered[:3]}")
    tc = [h for h in content_h2 + [l[4:].strip() for l in lines if l.startswith("### ")]
          if len(h.split()) >= 4 and sum(1 for w in h.split() if w[:1].isupper()) >= 0.75 * len(h.split())]
    if len(tc) >= 2:
        fails.append(f"Title Case headings x{len(tc)} (use sentence case): {tc[:2]}")
    sec, cur = {}, None
    for l in lines:
        if l.startswith("## "):
            cur = l[3:].strip().lower(); sec[cur] = []
        elif cur:
            sec[cur].append(l)
    faq = sec.get("faq") or sec.get("frequently asked questions") or []
    nq = sum(1 for l in faq if l.startswith("### ") and l.rstrip().endswith("?"))
    lo, hi = R["faq_questions"]
    if ctype not in ("landing", "case-study") and not lo <= nq <= hi:
        fails.append(f"FAQ has {nq} questions ({lo}-{hi}, as '### ...?')")
    src = sec.get("sources", []) or sec.get("references", [])
    nsrc = sum(1 for l in src if re.match(r"^\d+\.\s", l) and "http" in l)
    if nsrc < R.get("min_sources", 3) and ctype != "landing":
        fails.append(f"Sources list has {nsrc} numbered entries with URLs (>= {R.get('min_sources', 3)})")
    cut = next((i for i, l in enumerate(lines) if l.strip().lower() in ("## sources", "## references")), len(lines))
    body_main = "\n".join(lines[:cut])
    doms = "|".join(re.escape(d) for d in R.get("internal_domains", [])) or r"(?!x)x"
    internal = re.findall(rf"\]\((/[^)\s]*|https?://(?:www\.)?(?:{doms})[^)\s]*)\)", body_main)
    if len(internal) < R.get("min_internal_links", 3):
        fails.append(f"{len(internal)} internal links (>= {R.get('min_internal_links', 3)})")
    if ctype in ("comparison", "guide") and not re.search(r"^\|.*\|.*\|.*\|\s*$\n^\|[\s:|-]+\|", body, re.M):
        fails.append(f"{ctype}: no comparison table (>= 3 columns)")

    imgs = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", body)
    base = os.path.dirname(path)
    for alt, src_ in imgs:
        if len(alt.split()) < 5:
            fails.append(f"image alt too short: '{alt}'")
        fp_ = os.path.join(base, src_)
        if not src_.startswith("http") and not os.path.exists(fp_):
            fails.append(f"image file missing: {src_}")
        svg = fp_[:-4] + ".svg" if fp_.endswith(".png") and os.path.exists(fp_[:-4] + ".svg") else fp_
        if svg.endswith(".svg") and os.path.exists(svg):
            vis = " ".join(re.findall(r"<(?:text|tspan|title|desc)[^>]*>([^<]*)<", open(svg, encoding="utf-8").read()))
            if R.get("ban_dashes", True) and re.search("[—–―]", vis):
                fails.append(f"diagram {src_}: dash in visible text")
            if re.search(AI_RX, vis, re.I):
                fails.append(f"diagram {src_}: mentions AI drafting")
            for fp in R.get("forbidden_patterns", []):
                if fp.get("diagrams", True) and re.search(fp["regex"], vis, re.I | re.M):
                    fails.append(f"diagram {src_}: {fp.get('message', fp['regex'])}")
    for i, l in enumerate(lines):
        if l.startswith("!["):
            nxt = next((x for x in lines[i + 1:] if x.strip()), "")
            if not re.search(r"(Diagram|Photo|Chart|Source|Image|Table|Illustration)\s*:", nxt):
                fails.append(f"image without a caption naming its source: {l[:50]}")

    if R.get("require_source_for_figures", True):
        unsourced = []
        for b in blocks(body_main):
            if b.startswith(("#", "![")) or re.match(r"^\s*[-*]?\s*\*?(Diagram|Photo|Chart|Source|Image|Table)\s*:", b.lstrip("*_ ")):
                continue
            rows = b.splitlines() if b.startswith("|") else [b]
            for row in rows:
                rr = re.sub(r"https?://\S+|\]\([^)]*\)", " ", re.sub(ph_rx, "", row))
                figs = [f for f in FIG.findall(rr) if not re.fullmatch(r"(19|20)\d\d", f.strip())]
                if figs and not re.search(r"\]\(https?://|\[\^?\d+\]|\]\(/", row) and not re.match(r"^\|[\s:|-]+\|?$", row):
                    unsourced.append(strip_md(row)[:70]); break
        if unsourced:
            fails.append(f"figures with no source link in their paragraph/row x{len(unsourced)}: {unsourced[:3]}")
    if not R.get("bracket_citations_allowed", False):
        brackets, depth, start, inside = [], 0, None, False
        s2 = re.sub(r"\]\([^)\s]*\)", "]<LINK>", body_main)
        for i, ch in enumerate(s2):
            if ch == "(":
                if depth == 0:
                    start, inside = i, False
                depth += 1
            elif ch == ")" and depth:
                depth -= 1
                if depth == 0 and inside:
                    brackets.append(s2[start:i + 1].replace("<LINK>", "(...)"))
            elif ch == "\n" and s2.startswith("\n\n", i):
                depth = 0
            if depth and s2.startswith("]<LINK>", i):
                inside = True
        if brackets:
            fails.append(f"bracketed citation x{len(brackets)} (link the source's name inside the sentence): {brackets[0][:70]}")

    kt_lines, in_kt = set(), False
    for i, l in enumerate(body_main.splitlines()):
        if l.startswith("## "):
            in_kt = l[3:].strip().lower() == "key takeaways"
        if in_kt:
            kt_lines.add(i)
    vis_lines = [l for i, l in enumerate(body_main.splitlines()) if i not in kt_lines and not l.startswith("![") and not re.match(r"^\|?\s*:?-{3,}", l)]
    visible = strip_md("\n".join(l.replace("|", " ").lstrip("#> ") for l in vis_lines)).split()
    band = R.get("length_bands", {}).get(ctype)
    if band and not band[0] <= len(visible) <= band[1]:
        fails.append(f"length {len(visible)} reader-visible words outside the {ctype} band {band[0]}-{band[1]}")
    text = strip_md("\n".join(l for l in body_main.splitlines() if not l.startswith(("#", "|", "!["))))
    sents = sentences(text)
    lens = [len(s.split()) for s in sents]
    words = text.split()
    cv = round(statistics.pstdev(lens) / statistics.mean(lens), 2) if len(lens) > 2 else 0
    syl = sum(syllables(w) for w in words)
    fk = round(0.39 * (len(words) / max(1, len(sents))) + 11.8 * (syl / max(1, len(words))) - 15.59, 1) if words else 0
    nom = round(100 * len(re.findall(r"\b\w+(tion|tions|ment|ments|ity|ities)\b", text, re.I)) / max(1, len(words)), 1)
    if lens and cv < 0.35:
        fails.append(f"sentence rhythm too even (CV {cv} < 0.35): vary sentence length")
    # House style is guidance; an explicit client constraint remains blocking.
    client_rules = read_json(client_dir(slug) / 'knowledge/rules.json', {}) if slug else {}
    advisory = {'title ': 'title_chars', 'meta description ': 'meta_chars', 'answer box ': 'answer_box_words',
                'FAQ has ': 'faq_questions', 'length ': 'length_bands', 'dash:': 'ban_dashes',
                'hedge wording': 'ban_hedges', 'tropes/banned': 'strict_banned_words',
                'sentence rhythm': 'strict_sentence_rhythm', 'Title Case headings': 'strict_heading_case',
                'question H2s': 'question_h2_share', 'section leads': 'section_lead_words',
                'citable passages': 'section_max_words', 'jtbd coverage': 'jtbd_coverage', 'key takeaways': 'key_takeaways', 'key numbers': 'ban_key_numbers_list',
                'duplicate table': 'ban_table_images_with_text_table'}
    # AEO structure checks listed in rules.blocking_checks fail the page even under the advisory style policy.
    blocking = set(R.get('blocking_checks', []))
    warnings = []
    if R.get('style_policy', 'advisory') != 'strict':
        retained = []
        for message in fails:
            key = next((key for prefix, key in advisory.items() if message.startswith(prefix)), None)
            if key and key not in client_rules and key not in blocking: warnings.append(message)
            else: retained.append(message)
        fails = retained
    prose = prose_sections(l for i, l in enumerate(body_main.splitlines()) if i not in kt_lines)
    placement_warnings, placement = client_placement(slug, R, ctype, ab, visible, content_h2, sec, rj, prose=prose)
    warnings.extend(placement_warnings)  # warnings only (2026-11-16): never moves `pass`
    return {"file": path, "client": slug, "pass": not fails, "warnings": warnings, "client_placement": placement, "reader_visible_words": len(visible), "sentences": len(sents),
            "sentence_len_cv": cv, "fk_grade": fk, "nominalizations_per_100w": nom, "images": len(imgs),
            "internal_links": len(internal), "faq_questions": nq, "sources": nsrc,
            "placeholders": len(re.findall(ph_rx, body)), "banned_hits": len(hits), "fails": fails}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--client", default="")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = lint(a.path, a.client)
    if a.json:
        print(json.dumps(r, indent=1, ensure_ascii=False))
    else:
        print(f"{'PASS' if r['pass'] else 'FAIL'} {a.path}")
        print(f"  reader-visible words {r['reader_visible_words']} · sentence CV {r['sentence_len_cv']} · FK {r['fk_grade']} · "
              f"nominalizations {r['nominalizations_per_100w']}/100w")
        print(f"  images {r['images']} · internal links {r['internal_links']} · FAQ {r['faq_questions']} · sources {r['sources']} · "
              f"placeholders {r['placeholders']}")
        for f in r["fails"]:
            print("  FAIL", f)
        for w in r['warnings']:
            print('  STYLE', w)
    sys.exit(0 if r["pass"] else 1)
