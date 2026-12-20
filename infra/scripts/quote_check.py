#!/usr/bin/env python3
"""Every quotation in a draft must appear word for word in a saved source.

Usage: quote_check.py <post.md> [--sources DIR ...] [--list]
Default sources: <draft dir>/sources plus the client's synced site pages (knowledge/site/pages) for quotes of the client's own site.
Saved source pages are NOT shipped in this repo (copyright). Before checking, save each page in the post's Sources list as text into
<post dir>/sources/ (git-ignored). --list prints the quotations that would be checked and exits 3 (NOT VERIFIED).
Exit 0 = every quote of 4+ words found in a saved source. Exit 1 = a quote is missing (or no sources saved). Exit 3 = --list, not verified.

Why: blog_lint.py checks that a figure has a link beside it, not that the linked page says it. On 2026-10-15 an
independent scorer found a press release quoted with "enables" for "enabling" inside quotation marks, and a
sample description that was not on the cited page. Both passed the lint.
"""
import html, re, sys, pathlib
sys.stdout.reconfigure(encoding='utf-8')

def norm(s: str) -> str:
    s = html.unescape(html.unescape(s))   # feeds (RSS) escape twice
    s = s.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"')
    s = re.sub(r'<[^>]+>', ' ', s)
    s = re.sub(r'[^a-z0-9%$.,\' ]+', ' ', s.lower())
    return re.sub(r'\s+', ' ', s).strip()

def quotes(md: str):
    body = re.sub(r'^---\n.*?\n---\n', '', md, flags=re.S)
    body = body.split('\n## Sources')[0]                     # the sources list names titles, not claims
    body = re.sub(r'\]\([^)]*\)', ']', body)                 # drop link targets
    body = body.replace('\u201c', '"').replace('\u201d', '"')   # curly quotes count too (found in review)
    for q in re.findall(r'"([^"\n]{3,400})"', body):
        parts = [p.strip(' .,;:') for p in re.split(r'\.\.\.|…', q)]
        parts = [p for p in parts if len(p.split()) >= 4]
        if parts:
            yield q, parts

def main():
    a = sys.argv[1:]
    if not a: print(__doc__); sys.exit(2)
    post = pathlib.Path(a[0])
    if '--list' in a:
        qs = list(quotes(post.read_text(encoding='utf-8')))
        print(f'NOT VERIFIED {post}: {len(qs)} quotation(s) of 4+ words listed, none checked against a saved source')
        for q, parts in qs:
            for p in parts: print(f'  - "{p}"')
        sys.exit(3)
    dirs = [pathlib.Path(a[i + 1]) for i, x in enumerate(a) if x == '--sources']
    if not dirs:
        client = next((p for p in post.resolve().parents if p.parent.name == 'clients'), None)
        dirs = [post.parent / 'sources'] + ([client / 'knowledge' / 'site' / 'pages'] if client else [])
    files = [p for d in dirs if d.is_dir() for p in d.rglob('*') if p.is_file()]
    if not (post.parent / 'sources').is_dir() and '--sources' not in a:
        print(f'FAIL {post}: no sources/ folder beside the post - save every quoted page before quoting it'); sys.exit(1)
    if not files:
        print(f'FAIL {post}: no saved sources found'); sys.exit(1)
    corpus = ' '.join(norm(p.read_text(encoding='utf-8', errors='ignore')) for p in files)
    missing = [(q, p) for q, parts in quotes(post.read_text(encoding='utf-8')) for p in parts if norm(p) not in corpus]
    n = sum(1 for _ in quotes(post.read_text(encoding='utf-8')))
    if missing:
        print(f'FAIL {post}: {len(missing)} quoted passage(s) not found word for word in {len(files)} saved source(s)')
        for q, p in missing: print(f'  - "{p}"')
        sys.exit(1)
    print(f'PASS {post}: {n} quotation(s) of 4+ words, all found in {len(files)} saved source(s)')

if __name__ == '__main__':
    main()
