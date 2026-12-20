"""Version-bound readiness and evidence checks. Never edits source content."""
import hashlib, json, pathlib, re
from urllib.parse import urlparse
from common import ROOT, client_dir, client_path, read_json, within, front_matter

REQUIRED_GATES = ('lint', 'prose', 'quote_check', 'trace_figures', 'fact_ledger', 'structure',
                  'visuals', 'editorial', 'schema', 'links', 'facts', 'contract')
RUBRIC_WEIGHTS = {'sentence_craft': 2, 'expert_voice': 1.5, 'research_evidence': 1.5,
                  'information_gain': 1.5, 'answer_structure': 1, 'jtbd_coverage': .5,
                  'tables': .5, 'visuals': .5, 'client_fit': .5, 'clean_gates': .5}
# 2026-11-16 (brand perspective, R4): rubric v2 adds client_spine ("is the client's angle the spine of the page, or a section at
# the end?"). Pages planned from this date carry research.json angle/product_job/entry and score 11 dimensions; older pages keep
# the 10-dimension rubric above, unchanged. Score = weighted mean x 10 (same 60-100 scale). Do not compare scores across this date.
RUBRIC_V2_DATE = '2026-11-16'
RUBRIC_V2_WEIGHTS = {**RUBRIC_WEIGHTS, 'client_spine': 1.5}
SPINE_FLOOR = 6
PAGE_ANGLE_FIELDS = ('angle', 'product_job', 'entry')


def evidence_path(folder, slug, reference):
    """Folder-relative evidence remains valid through stage changes; accept legacy client paths."""
    ref = pathlib.PurePosixPath(str(reference).replace('\\', '/'))
    if ref.parts and ref.parts[0] in ('sources', 'data', 'images'):
        return client_path(slug, pathlib.Path(folder) / str(ref))
    if len(ref.parts) >= 5 and ref.parts[:2] == ('output', 'content') and ref.parts[3] == pathlib.Path(folder).name:
        return client_path(slug, pathlib.Path(folder).joinpath(*ref.parts[4:]))
    return client_path(slug, client_dir(slug) / str(ref))


def document_hash(doc):
    value = {k: v for k, v in doc.items() if k not in ('document_hash', 'stage', 'folder', 'assembled')}
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def artifact_hash(folder, slug):
    folder = client_path(slug, folder, 'output/content')
    h = hashlib.sha256()
    files = [folder / 'content.md', folder / 'research.json']
    for name in ('images', 'sources', 'data'):
        files.extend(p for p in (folder / name).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    files.extend(client_dir(slug) / 'knowledge' / n for n in ('config.json', 'rules.json', 'site-inventory.json', 'facts.json'))
    files.extend((client_dir(slug) / 'knowledge/site/pages').glob('*.md'))
    research = read_json(folder / 'research.json', {})
    for claim in research.get('fact_ledger', []):
        for e in claim.get('evidence', []):
            if e.get('file'):
                files.append(evidence_path(folder, slug, e['file']))
        for field in ('script', 'output'):
            p = claim.get('derivation', {}).get(field)
            if p: files.append(evidence_path(folder, slug, p))
    files.extend((ROOT / 'infra/templates').rglob('*.json'))
    files.extend((ROOT / 'infra/schemas').glob('*.json'))
    files.extend((ROOT / 'infra/references').glob('*.md'))
    files.append(ROOT / '.claude/skills/generate-content/references/quality-rubric.md')
    files.extend(ROOT / 'infra/scripts' / n for n in
                 ('quality.py', 'common.py', 'contracts.py', 'content_lint.py', 'prose_check.py', 'quote_check.py', 'trace_figures.py', 'assemble_content.py',
                  'schema_build.py', 'facts.py'))
    for p in sorted(set(files), key=lambda p: str(p)):
        if p.exists():
            if p.is_relative_to(client_dir(slug)):
                within(client_dir(slug), p)
            elif p.is_relative_to(ROOT / 'infra'):
                within(ROOT / 'infra', p)
            else:
                within(ROOT / '.claude', p)
            # Content folder moves must not change its identity.
            label = str(p.relative_to(folder)) if p.is_relative_to(folder) else str(p.relative_to(ROOT))
            h.update(label.encode()); h.update(b'\0'); h.update(p.read_bytes()); h.update(b'\0')
    return h.hexdigest()


def readiness(folder, slug):
    folder = client_path(slug, folder, 'output/content')
    doc = read_json(folder / 'content.json', {})
    failures = [f'{k}: missing or failed' for k in REQUIRED_GATES if doc.get('qa', {}).get(k, {}).get('pass') is not True]
    current = artifact_hash(folder, slug)
    if doc.get('artifact_hash') != current:
        failures.append('Quality checks are stale; reassemble this content version')
    if doc.get('document_hash') != document_hash(doc):
        failures.append('Assembled content or QA results changed; reassemble')
    if doc.get('client') != slug:
        failures.append('Assembled client does not match selected client')
    from contracts import validate
    failures.extend(validate('content', doc))
    fm, body = front_matter((folder / 'content.md').read_text(encoding='utf-8'))
    if doc.get('meta') != fm or doc.get('body_markdown') != body.strip():
        failures.append('Assembled content differs from source')
    return {'pass': not failures, 'failures': failures, 'artifact_hash': current}


def evidence_check(research, folder, slug):
    failures = []
    ledger = research.get('fact_ledger', [])
    if not ledger:
        failures.append('No claim ledger; record supported claims before review')
    for claim in ledger:
        label = claim.get('claim', '')[:100]
        evidence = claim.get('evidence', [])
        required = 1 if claim.get('own_data') else 2
        origins = set()
        if claim.get('status') != 'verified' or not label:
            failures.append(f'{label}: claim not verified')
        for e in evidence:
            try:
                p = evidence_path(folder, slug, e['file'])
                excerpt = e.get('excerpt', '').strip()
                if not excerpt or excerpt not in p.read_text(encoding='utf-8', errors='replace'):
                    raise ValueError('supporting excerpt absent from saved evidence')
                if not e.get('retrieved_at') or not e.get('origin'):
                    raise ValueError('retrieval date and independent origin required')
                if not claim.get('own_data') and not urlparse(e.get('url', '')).hostname:
                    raise ValueError('external evidence needs a source URL')
                origins.add(e['origin'].casefold())
            except (ValueError, KeyError, OSError) as ex:
                failures.append(f'{label}: {ex}')
        if len(origins) < required:
            failures.append(f'{label}: needs {required} independent evidence origin(s)')
        review = claim.get('review', {})
        if review.get('decision') != 'supported' or not isinstance(review.get('reviewer'), str) or not review['reviewer'].strip():
            failures.append(f'{label}: evidence support review required')
        if claim.get('derived'):
            derivation = claim.get('derivation', {})
            for field in ('inputs', 'formula', 'units', 'script', 'output'):
                if not derivation.get(field):
                    failures.append(f'{label}: derived claim missing {field}')
            for field in ('script', 'output'):
                try:
                    p = evidence_path(folder, slug, derivation[field])
                    if not p.is_file():
                        raise ValueError('missing derivation file')
                except (ValueError, KeyError):
                    failures.append(f'{label}: invalid derivation {field}')
    return {'pass': not failures, 'claims': len(ledger), 'failures': failures}


def is_new_content(research):
    """A page planned from 2026-11-16 carries the page angle fields (R1). Older pages are grandfathered until refreshed."""
    return isinstance(research, dict) and any(k in research for k in PAGE_ANGLE_FIELDS)


def rubric_version(research):
    rubric = research.get('quality_rubric') if isinstance(research, dict) else None
    dims = rubric.get('dimensions') if isinstance(rubric, dict) else None
    return 2 if (isinstance(dims, dict) and 'client_spine' in dims) or is_new_content(research) else 1


def new_content_missing(research, fm, structure, template=None):
    """R6: fields a NEW page of this type must carry (e.g. client_section, cta). Old pages: [] (structure gate unchanged).
    A client's content_structures entry without the key falls back to the house template's list."""
    if not is_new_content(research):
        return []
    need = (structure or {}).get('fields_for_new_content')
    if need is None:
        need = (template or {}).get('fields_for_new_content') or []
    have = research.get('structure_fields') if isinstance(research.get('structure_fields'), dict) else {}
    return [f for f in need if not (fm.get(f) or have.get(f))]


def editorial_check(research, placement=None):
    if rubric_version(research) == 2:
        return editorial_check_v2(research, placement)
    review = research.get('editor_pass', {})
    rubric = research.get('quality_rubric', {})
    numeric = lambda n, lo, hi: type(n) in (int, float) and lo <= n <= hi
    valid = (isinstance(review, dict) and isinstance(review.get('reviewer'), str) and review['reviewer'].strip() and review.get('decision') == 'pass'
             and isinstance(rubric, dict) and numeric(rubric.get('score'), 80, 100)
             and isinstance(rubric.get('dimensions'), dict) and rubric['dimensions']
             and set(rubric['dimensions']) == set(RUBRIC_WEIGHTS)
             and all(numeric(v, 6, 10) for v in rubric['dimensions'].values()))
    if valid:
        calculated = sum(rubric['dimensions'][key] * weight for key, weight in RUBRIC_WEIGHTS.items())
        valid = abs(calculated - rubric['score']) < .051
    return {'pass': bool(valid), 'message': 'Named editor, all 10 rubric dimensions (6–10), and matching weighted total (80–100) required'}


def editorial_check_v2(research, placement=None):
    """Rubric v2 (2026-11-16): 11 dimensions incl. client_spine (floor 6), editor_pass.spine answered, weighted mean x 10."""
    review = research.get('editor_pass', {})
    rubric = research.get('quality_rubric', {})
    numeric = lambda n, lo, hi: type(n) in (int, float) and lo <= n <= hi
    failures = []
    if not (isinstance(review, dict) and isinstance(review.get('reviewer'), str) and review['reviewer'].strip() and review.get('decision') == 'pass'):
        failures.append('editor_pass needs a named reviewer and decision "pass"')
    spine = review.get('spine') if isinstance(review, dict) else None
    if not (isinstance(spine, str) and spine.strip()):
        failures.append("editor_pass.spine is empty: answer 'Is the client's angle the spine of the page, or a section at the end?'")
    dims = rubric.get('dimensions') if isinstance(rubric, dict) else None
    if not isinstance(dims, dict) or not dims:
        failures.append('quality_rubric.dimensions missing')
        dims = {}
    elif 'client_spine' not in dims:
        failures.append(f'client_spine missing: pages planned from {RUBRIC_V2_DATE} carry angle/product_job/entry and score all 11 dimensions')
    elif set(dims) != set(RUBRIC_V2_WEIGHTS):
        failures.append('quality_rubric.dimensions must be exactly: ' + ', '.join(RUBRIC_V2_WEIGHTS))
    cs = dims.get('client_spine')
    if type(cs) in (int, float) and cs < SPINE_FLOOR:
        failures.append(f'client_spine below {SPINE_FLOOR}: not shippable regardless of total')
    bad = [k for k, v in dims.items() if k != 'client_spine' and not numeric(v, 6, 10)] + \
          (['client_spine'] if 'client_spine' in dims and not numeric(cs, 0, 10) else [])
    if bad:
        failures.append('dimensions outside 6-10: ' + ', '.join(bad))
    score = rubric.get('score') if isinstance(rubric, dict) else None
    if not numeric(score, 80, 100):
        failures.append('quality_rubric.score must be 80-100')
    elif not failures and set(dims) == set(RUBRIC_V2_WEIGHTS):
        calculated = sum(dims[k] * w for k, w in RUBRIC_V2_WEIGHTS.items()) / sum(RUBRIC_V2_WEIGHTS.values()) * 10
        if abs(calculated - score) >= .051:
            failures.append(f'quality_rubric.score {score} does not match the weighted total {calculated:.2f}')
    out = {'pass': not failures, 'rubric_version': 2, 'failures': failures,
           'message': f'Rubric v2 ({RUBRIC_V2_DATE}): named editor, editor_pass.spine answered, all 11 dimensions (6–10, client_spine '
                      f'floor {SPINE_FLOOR}), score = weighted mean x 10 (80–100); not comparable with scores before {RUBRIC_V2_DATE}'}
    if placement is not None:
        out['placement'] = placement
    return out


def link_check(body, slug):
    host = urlparse(read_json(client_dir(slug) / 'knowledge/config.json', {}).get('client', {}).get('website', '')).hostname
    pages = read_json(client_dir(slug) / 'knowledge/site-inventory.json', {}).get('pages', [])
    known = {urlparse(p['url']).path.rstrip('/') or '/' for p in pages if p.get('status', 200) == 200}
    planned = planned_paths(slug)
    missing, pending = [], []
    for href in re.findall(r'(?<!!)\[[^\]]*\]\(([^\s)]+)', body):
        u = urlparse(href)
        if href.startswith('/') or (host and u.hostname == host):
            path = u.path.rstrip('/') or '/'
            if path in known:
                continue
            (pending if path in planned else missing).append(href)
    return {'pass': not missing, 'unverified_internal_links': sorted(set(missing)),
            'pending_internal_links': sorted(set(pending)),
            'method': 'Against latest site inventory; links to pages we have planned or drafted pass as pending and must be live before publishing'}


def planned_paths(slug):
    """URL paths of pages we plan or have drafted for this client (content plans + content folders), so a cluster can link
    to itself before every page is live."""
    root = client_dir(slug)
    paths = set()
    for plan in (root / 'knowledge/content-plans').glob('*.json'):
        data = read_json(plan, {})
        rows = data if isinstance(data, list) else (data.get('items') or data.get('topics') or data.get('plan') or [])
        for row in rows if isinstance(rows, list) else []:
            if isinstance(row, dict) and isinstance(row.get('url'), str):
                paths.add(urlparse(row['url']).path.rstrip('/') or '/')
    for md in (root / 'output/content').glob('*/*/content.md'):
        try:
            url = front_matter(md.read_text(encoding='utf-8'))[0].get('url')
        except Exception:
            continue
        if isinstance(url, str):
            paths.add(urlparse(url).path.rstrip('/') or '/')
    return paths


def schema_check(schema, required=None):
    failures = []
    def walk(v):
        if isinstance(v, list):
            for x in v: walk(x)
        elif isinstance(v, dict):
            if not v.get('@type') and '@graph' not in v:
                failures.append('Each root JSON-LD object needs @type or @graph')
            if '@graph' in v: walk(v['@graph'])
        else:
            failures.append('JSON-LD must be an object or array')
    if not schema:
        failures.append('No JSON-LD: run infra/scripts/schema_build.py or set research.schema_jsonld')
    else:
        walk(schema)
    found = set()
    def types(v):
        if isinstance(v, list):
            for x in v: types(x)
        elif isinstance(v, dict):
            t = v.get('@type')
            found.update(t if isinstance(t, list) else [t] if t else [])
            for x in v.values():
                if isinstance(x, (dict, list)): types(x)
    types(schema)
    if schema and required:
        # BlogPosting and other Article subtypes satisfy "Article"
        article_like = {'Article', 'BlogPosting', 'NewsArticle', 'TechArticle', 'ScholarlyArticle', 'Report'}
        missing = [t for t in required if t not in found and not (t == 'Article' and found & article_like)]
        if missing:
            failures.append('JSON-LD is missing required types: ' + ', '.join(missing))
    return {'pass': not failures, 'failures': failures, 'types': sorted(found),
            'method': 'Structural + required types for the content type; editor verifies visible-content consistency'}
