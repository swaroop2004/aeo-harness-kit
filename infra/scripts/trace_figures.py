#!/usr/bin/env python3
"""trace_figures.py - every figure in a synthesis file must appear in at least one source file.
Usage: trace_figures.py <synthesis.md> [--allow "38%|…"] -- <source files...>\nA figure is TRACED when it appears in a source with digit/unit boundaries AND within ~150 chars of at least one DISTINCTIVE content word (one seen <=150 times in the sources) that\nsurrounds it in the synthesis (attribution-lite: presence alone passed an unrelated "48%"). --allow = derived figures already reviewed.
Exit 0 = every figure traced (CLEAN) · 1 = untraced figures listed (FLAGGED).
A 'figure' = a number with 2+ digits, or any number carrying %, pp, x, $, k, M (e.g. 38%, 1-3%, 29,150, $500K, 3/8, +5.2%).
Bare years (2019-2029), dates, list numbers, section refs, and numbers inside URLs or backticked paths are ignored.
Why: "a DERIVED figure is a new claim"; a figure typed from memory is the most common way a wrong number reaches a page."""
import re, sys
sys.stdout.reconfigure(encoding='utf-8')

# Indian digit grouping (3,37,319) is one token; ₹ is a currency like $ (so exact rupee figures trace without rounding)
DIGITS = r"(?:\d{1,3}(?:,\d{2})+,\d{3}|\d+(?:,\d{3})*)"
NUM = re.compile(r"(?<![\w/.#-])[+−-]?[$₹]?" + DIGITS + r"(?:\.\d+)?(?:\s?(?:%|pp\b|x\b|k\b|K\b|M\b|B\b|bn\b|million\b))?(?:/\d+)?")

def strip_nonfigures(text):
    """Blank out what is never a figure. Used by figures() AND occurrence_contexts() (2026-10-30: only figures() stripped dates, so a
    front-matter `published: 2026-10-30` counted as an occurrence of a bare 10 and failed it). Length-preserving (each match becomes
    spaces), so positions still line up with the original text (upstream 75d7366 masks the same way)."""
    blank = lambda m: " " * len(m.group(0))
    text = re.sub(r"https?://\S+", blank, text)
    text = re.sub(r"`[^`]*`", blank, text)
    text = re.sub(r"\b(?:19|20)\d\d-\d\d(?:-\d\d)?(?:T[\d:.Z+-]+)?(?![\d])", blank, text)          # ISO dates (+ time)
    text = re.sub(r"\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\b", blank, text)  # 7 May
    text = re.sub(r"(?m)^(\s*)(\d{1,3}\.)(?=\s)", lambda m: m.group(1) + " " * len(m.group(2)), text)  # ordered-list markers (Sources "10.")
    return text

def figures(text):
    text = strip_nonfigures(text)
    out = set()
    for m in NUM.finditer(text):
        tok = m.group(0).strip()
        core = re.sub(r"[^\d.]", "", tok.split("/")[0])
        has_unit = bool(re.search(r"[%$xkKMB]|pp|bn|million|/", tok))
        if not core:
            continue
        if re.fullmatch(r"(19|20)\d\d", core) and not has_unit:
            continue                                   # bare year
        if len(core.replace(".", "")) < 2 and not has_unit:
            continue                                   # single digit list/step numbers
        out.add(tok)
    return out

STOP = set("this that with from have been were their there which about into than then they them these those what when where will would could should over under after before more most only also each other same some such very your ours ours. here like just does done make made many much".split())

def occurrence_contexts(text, tok, span=8):
    """One set of content-word stems (first 5 letters, 4+ letter words) per occurrence of tok - each occurrence must trace on
    its own, or a genuine figure vouches for a derived one with the same digits (found 2026-10-14: two different 38%s)."""
    out = []
    # Mask the same non-figures that figures() skips (URLs, code, dates, list markers) so a date such as "11 November" is not traced
    # as a figure (upstream 75d7366 + local 2026-10-30); context words are read from the unmasked text, as upstream does.
    masked = strip_nonfigures(text)
    for m in re.finditer(r"(?<![\d.,])" + re.escape(tok) + r"(?![\d])", masked):
        left = re.findall(r"[A-Za-z][A-Za-z-]{3,}", text[max(0, m.start() - 120): m.start()])[-span:]
        right = re.findall(r"[A-Za-z][A-Za-z-]{3,}", text[m.end(): m.end() + 120])[:span]
        out.append({w.lower()[:5] for w in left + right if w.lower() not in STOP})
    return out or [set()]

def pattern(tok):
    """Regex that finds the same figure in a source: same digits (with or without thousands commas, CSV '.0'),
    same unit, and digit boundaries on both sides - '73%' must not match inside '1,273' or '73 keywords'."""
    t = tok.replace("−", "-").strip().lstrip("+-")
    m = re.match(r"([$₹]?)(" + DIGITS + r"(?:\.\d+)?)(.*)", t)
    dollar, num, unit = m.group(1), m.group(2), m.group(3).strip()
    nums = {num, num.replace(",", "")}
    whole, _, frac = num.replace(",", "").partition(".")
    if len(whole) > 3:                                   # the same value in the other grouping style
        west = f"{int(whole):,}"
        ind = whole[-3:]; rest = whole[:-3]
        while rest:
            ind = rest[-2:] + "," + ind; rest = rest[:-2]
        nums |= {g + ("." + frac if frac else "") for g in (west, ind)}
    alt = "|".join(re.escape(n) + (r"(?:\.0)?" if "." not in n else "") for n in sorted(nums))
    u = ""
    if unit.startswith("/"):
        u = r"\s?/\s?" + re.escape(unit[1:].strip())
    elif unit:
        u = r"\s?" + re.escape(unit)
    cur = r"(?:₹\s?|Rs\.?\s?|INR\s?)?" if dollar == "₹" else re.escape(dollar)   # sources write rupees as ₹, Rs or INR
    return re.compile(r"(?<![\d.])(?<!\d,)" + cur + "(?:" + alt + ")" + u + r"(?![\d,]\d)(?![\d])", re.I)

if __name__ == "__main__":
    if "--" not in sys.argv:
        sys.exit("usage: trace_figures.py <synthesis.md> -- <sources...>")
    i = sys.argv.index("--")
    target, sources = sys.argv[1], sys.argv[i + 1:]
    # 2026-10-30: each source is judged ON ITS OWN and a figure traces if ANY one source supports it. With one pooled corpus,
    # word "distinctiveness" (RARE_MAX) shrank as sources were added, so MORE evidence made correct figures FAIL (SolarSquare:
    # CLEAN against its analysis output alone, 49 untraced once 12 more sources were added); writers hid sources to pass.
    corpora = []
    for s in sources:
        try:
            c = open(s, encoding="utf-8", errors="ignore").read().replace("−", "-") + "\n"
        except OSError as e:
            sys.exit(f"ERROR: cannot read source {s!r}: {e}  (a missing source must never pass silently)")
        corpora.append((c, c.lower()))
    RARE_MAX = 150          # a context word seen more often than this in the sources says nothing about attribution
    allow = set()
    if "--allow" in sys.argv[:i]:
        allow = set(sys.argv[sys.argv.index("--allow") + 1].split("|"))
    text = open(target, encoding="utf-8").read()
    untraced = []
    for tok in sorted(figures(text)):
        if tok in allow:
            continue
        pat = pattern(tok)
        for ctx in occurrence_contexts(text, tok):
            ok = False
            for corpus, low in corpora:
                windows = [low[max(0, m.start() - 150): m.end() + 150] for m in pat.finditer(corpus)]
                if not windows:
                    continue
                rare = {c for c in ctx if len(c) >= 4 and low.count(c) <= RARE_MAX}   # distinctive words only, per source
                if any((not ctx) or (any(c in w for c in rare) if rare else sum(1 for c in ctx if c in w) >= min(2, len(ctx)))
                       for w in windows):
                    ok = True
                    break
            if not ok:
                untraced.append(tok)
                break
    if untraced:
        print(f"FLAG {target}: {len(untraced)} untraced figure(s): " + " | ".join(untraced))
        sys.exit(1)
    print(f"CLEAN {target}: every figure traced to a source")
