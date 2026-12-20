#!/usr/bin/env python3
"""prose_check.py - sentence-craft gate: catches flat, repetitive, vague ("written by a child") prose. Exit 0 = PASS, 1 = FAIL.
Usage: prose_check.py <content.md | any text file> [--json] [--report-only]
Added 2026-11-10 after the operator rejected three drafts that passed content_lint.py but read as a chain of flat
subject-verb statements. Thresholds were set against those rejected drafts (all three fail) and their accepted rewrites;
the rules behind each check are in infra/references/writing-rules.md section 4b.
What it measures (prose paragraphs only; headings, tables, lists, captions and the Sources list are handled separately):
  opener repeats     adjacent sentences in one paragraph that start with the same two words (or the same long first word)
  phrase echo        one 2-3 word phrase carried through 3+ consecutive sentences, and its density per 100 words
  vague subjects     sentences opening on a demonstrative or abstract noun with no concrete actor ("That difference shapes ...")
  flat runs          3+ consecutive sentences that are all short, plain statements with no clause that explains or connects
  length mix         share of short (<=8 words), medium and long (>=25 words) sentences
  table cells        cells written as full sentences, cells that repeat their row label or column header, long cells
  bare answers       "It depends." / "It can." style openers with no answer in them
"""
import argparse, json, re, sys
from collections import Counter

STOP = set("""a an the and or but so of to in on at by for with from as is are was were be been being it its this that these those
their there then than when while which who whom whose what where why how if not no nor do does did has have had can could will
would should may might must each every any all both either neither one two three more most less least also only just very into
over under out up down off about after before between through during per they them we us our you your he she his her i my me
such other another same own few many much some""".split())
CONNECT = re.compile(r"\b(because|so|since|which|while|whereas|although|though|unless|until|if|when|once|but|yet|instead|"
                     r"rather|that is|for example|for instance|in practice|as a result|therefore|otherwise|even|still|whether)\b", re.I)
VAGUE_OPEN = re.compile(
    r"^(?:(?:that|this|these|those)\s+(?:one\s+|same\s+|single\s+)?(?:difference|direction|distinction|shift|change|point|fact|"
    r"gap|order|approach|part|split|risk|reason|result|effect|pattern|detail|step|choice|question|problem|thing|matters?)\b"
    r"|the\s+(?:data|difference|timing|same|reason|result|work|task|rest|point|catch|answer|trade-?off|upside|downside|problem|"
    r"hard part|risk)\s+(?:also\s+|itself\s+)?(?:is|are|differs?|matters?|decides?|shapes?|changes?|turns?|comes?|runs?|goes)\b"
    r"|it\s+(?:depends|can|does|varies|matters)\s*[.,]"
    r"|(?:that|this)\s+(?:is|decides|shapes|changes|turns|matters|means|makes)\b)", re.I)
BARE = re.compile(r"^(it depends(?: on [^.]{0,40})?|it can|it does|yes and no|that depends)[.,]", re.I)


def front_strip(raw):
    m = re.match(r"^---\n.*?\n---\n", raw, re.S)
    return raw[m.end():] if m else raw


def strip_md(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"`[^`]*`", "", s)
    return s.replace("**", "").replace("*", "").replace("_", " ")


def split_sentences(text):
    text = re.sub(r"\b(e\.g|i\.e|vs|etc|approx|Inc|Ltd|Co|No|Fig|St|Mr|Ms|Dr|U\.S)\.", lambda m: m.group(0).replace(".", "<DOT>"), text)
    parts = re.split(r"(?<=[.!?])[\"')\]]?\s+(?=[A-Z0-9\"(\[])", text)
    return [p.replace("<DOT>", ".").strip() for p in parts if len(p.split()) >= 2]


def words(s):
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'%$.+-]*", s)


def opener(s):
    w = [x.lower().strip(".,;:") for x in words(s)[:3]]
    if not w:
        return ""
    if w[0] in ("a", "an", "the") and len(w) > 1:
        return " ".join(w[:3]) if len(w) > 2 else " ".join(w[:2])
    return " ".join(w[:2])


def content_ngrams(s, n):
    w = [x.lower().strip(".,;:()\"'") for x in words(s)]
    out = set()
    for i in range(len(w) - n + 1):
        g = w[i:i + n]
        if g[0] in STOP or g[-1] in STOP or any(len(x) < 3 for x in (g[0], g[-1])):
            continue
        out.add(" ".join(g))
    return out


def parse(raw):
    body = front_strip(raw).replace("\r\n", "\n")
    cut = re.search(r"^## (sources|references)\s*$", body, re.M | re.I)
    if cut:
        body = body[:cut.start()]
    paras, tables, cur_table = [], [], []
    for block in re.split(r"\n\s*\n", body):
        b = block.strip()
        if not b:
            continue
        if b.startswith("|"):
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in b.splitlines()
                    if not re.match(r"^\|?[\s:|-]+\|?$", r)]
            if rows:
                tables.append(rows)
            continue
        if b.startswith(("#", "![", "```")) or re.match(r"^\*?(Diagram|Chart|Table|Photo|Image|Source|Illustration)\s*:", b.lstrip("*_ ")):
            continue
        if re.match(r"^(\s*[-*]\s|\s*\d+\.\s)", b):
            for li in re.split(r"\n(?=\s*(?:[-*]|\d+\.)\s)", b):
                paras.append(("list", strip_md(re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", li)).replace("\n", " ")))
            continue
        kind = "answer" if b.startswith(">") else "para"
        paras.append((kind, strip_md(re.sub(r"^>\s?", "", b, flags=re.M)).replace("\n", " ")))
    return paras, tables


def check(raw, T=None):
    T = {**DEFAULTS, **(T or {})}
    paras, tables = parse(raw)
    sents_all, findings = [], {k: [] for k in ("opener_repeats", "phrase_echo", "vague_subjects", "flat_runs", "bare_answers", "table_cells")}
    echo_runs = 0
    for kind, text in paras:
        ss = split_sentences(text)
        sents_all += ss
        if kind == "list":
            continue
        for a, b in zip(ss, ss[1:]):
            oa, ob = opener(a), opener(b)
            if oa and oa == ob and oa.split()[0] not in ("in", "on", "at", "for", "with"):
                findings["opener_repeats"].append(f"'{oa} ...' twice in a row: {b[:70]}")
        for s in ss:
            if VAGUE_OPEN.match(s):
                findings["vague_subjects"].append(s[:90])
            if BARE.match(s):
                findings["bare_answers"].append(s[:90])
        # phrase echo: a content bigram/trigram present in 3+ consecutive sentences
        grams = [content_ngrams(s, 2) | content_ngrams(s, 3) for s in ss]
        seen = set()
        for i in range(len(ss) - 2):
            common = grams[i] & grams[i + 1] & grams[i + 2]
            common = {g for g in common if not any(g in h and g != h for h in common)}
            for g in common - seen:
                seen.add(g); echo_runs += 1
                findings["phrase_echo"].append(f"'{g}' in 3+ sentences running: {ss[i][:60]}")
        # flat runs: 3+ consecutive short plain statements
        run = []
        for s in ss + [""]:
            n = len(words(s))
            flat = bool(s) and n <= T["flat_max_words"] and not CONNECT.search(s) and "," not in s and ":" not in s and "?" not in s
            if flat:
                run.append(s)
            else:
                if len(run) >= 3:
                    findings["flat_runs"].append(" / ".join(x[:45] for x in run[:3]))
                run = []
    lens = [len(words(s)) for s in sents_all]
    n = max(1, len(lens))
    total_words = sum(lens)
    short = sum(1 for x in lens if x <= 8) / n
    long_ = sum(1 for x in lens if x >= 25) / n
    mid = sum(1 for x in lens if 12 <= x <= 22) / n
    ops = Counter(opener(s) for s in sents_all)
    top_op, top_n = ops.most_common(1)[0] if ops else ("", 0)
    # densest repeated phrase
    grams = Counter()
    for s in sents_all:
        for g in content_ngrams(s, 2) | content_ngrams(s, 3):
            grams[g] += 1
    top_gram, top_gram_n = ("", 0)
    for g, c in grams.most_common(40):
        if len(g.split()) >= 2:
            top_gram, top_gram_n = g, c
            break
    gram_sent_share = top_gram_n / n
    # tables
    cells = sent_cells = 0
    for rows in tables:
        head = rows[0]
        for r in rows[1:]:
            label = set(w.lower() for w in words(r[0]) if w.lower() not in STOP and len(w) > 3)
            for ci, c in enumerate(r[1:], 1):
                cw = words(strip_md(c))
                if not cw:
                    continue
                cells += 1
                colw = set(w.lower() for w in words(head[ci] if ci < len(head) else "") if w.lower() not in STOP and len(w) > 3)
                starts = set(w.lower() for w in cw[:4])
                is_sentence = c.rstrip().endswith(".") and len(cw) >= 6
                sent_cells += is_sentence
                if len(cw) > T["cell_max_words"]:
                    findings["table_cells"].append(f"long cell ({len(cw)} words): {c[:60]}")
                elif is_sentence and (starts & colw or starts & label):
                    findings["table_cells"].append(f"cell restates its header/label: {c[:60]}")
    cell_sentence_share = sent_cells / cells if cells else 0
    metrics = {
        "sentences": len(lens), "words": total_words,
        "mean_len": round(total_words / n, 1), "short_share": round(short, 2), "mid_band_share": round(mid, 2), "long_share": round(long_, 2),
        "opener_repeats_per_100_sent": round(100 * len(findings["opener_repeats"]) / n, 1),
        "top_opener": f"{top_op} ({top_n})", "top_opener_share": round(top_n / n, 2),
        "phrase_echo_runs_per_100_sent": round(100 * echo_runs / n, 1),
        "top_phrase": f"{top_gram} ({top_gram_n})", "top_phrase_sentence_share": round(gram_sent_share, 2),
        "vague_subjects_per_100_sent": round(100 * len(findings["vague_subjects"]) / n, 1),
        "flat_runs": len(findings["flat_runs"]), "bare_answers": len(findings["bare_answers"]),
        "table_cells": cells, "cell_sentence_share": round(cell_sentence_share, 2), "table_cell_flags": len(findings["table_cells"]),
        "you_per_1000w": round(1000 * len(re.findall(r"\byou(r|rs)?\b", " ".join(sents_all), re.I)) / max(1, total_words), 1),
    }
    fails = []
    def gate(key, op, why):
        v, lim = metrics[key], T[key]
        if (op == ">" and v > lim) or (op == "<" and v < lim):
            fails.append(f"{why}: {key} {v} (limit {op.replace('>', '<=').replace('<', '>=') if False else ('max' if op == '>' else 'min')} {lim})")
    if len(lens) >= 20:
        gate("opener_repeats_per_100_sent", ">", "consecutive sentences open the same way; vary the subject or join the sentences")
        gate("top_opener_share", ">", "too many sentences start with the same words")
        gate("phrase_echo_runs_per_100_sent", ">", "the same phrase is repeated sentence after sentence; use a pronoun or a clear short reference")
        gate("top_phrase_sentence_share", ">", "one phrase appears in too large a share of sentences")
        gate("vague_subjects_per_100_sent", ">", "sentences open on a vague or abstract subject; name who or what acts")
        gate("flat_runs", ">", "runs of short flat statements; connect them with the reason, example or consequence")
        gate("short_share", "<", "almost no short sentences; rhythm is monotone")
        gate("long_share", "<", "almost no long sentences; ideas are never developed in one breath")
        gate("mid_band_share", ">", "most sentences sit in the same 12-22 word band; rhythm is monotone")
        gate("bare_answers", ">", "'It depends.' style openers; give the answer and its condition in one sentence")
    if cells >= 6:
        gate("cell_sentence_share", ">", "table cells are written as full sentences; use short parallel phrases")
        gate("table_cell_flags", ">", "table cells restate their row label or column header, or run long")
    return {"pass": not fails, "metrics": metrics, "fails": fails, "findings": {k: v[:12] for k, v in findings.items() if v}}


# Set 2026-11-10 (see the module docstring).
DEFAULTS = {
    "flat_max_words": 14, "cell_max_words": 16,
    "opener_repeats_per_100_sent": 3.0, "top_opener_share": 0.08,
    "phrase_echo_runs_per_100_sent": 3.0, "top_phrase_sentence_share": 0.16,
    "vague_subjects_per_100_sent": 2.0, "flat_runs": 1, "bare_answers": 0,
    "short_share": 0.08, "long_share": 0.10, "mid_band_share": 0.62,
    "cell_sentence_share": 0.25, "table_cell_flags": 2,
}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    r = check(open(a.path, encoding="utf-8").read())
    if a.json:
        print(json.dumps(r, indent=1, ensure_ascii=False))
    else:
        print(f"{'PASS' if r['pass'] else 'FAIL'} {a.path}")
        m = r["metrics"]
        print("  " + " · ".join(f"{k} {v}" for k, v in m.items()))
        for f in r["fails"]:
            print("  FAIL", f)
        for k, v in r["findings"].items():
            print(f"  [{k}]")
            for x in v[:6]:
                print("     ", x)
    sys.exit(0 if (r["pass"] or a.report_only) else 1)
