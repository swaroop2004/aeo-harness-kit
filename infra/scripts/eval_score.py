#!/usr/bin/env python3
"""Score distinct engine × prompt × attempt observations, with matched comparisons."""
import json, re, sys, pathlib
from common import client_path, load_config, read_json, write_json, now
from eval_common import domain, domain_matches, digest, cohort, deduplicate, interval, observation_key
from contracts import require_valid


def first_pos(text, names):
    pos = [m.start() for n in names if n for m in [re.search(rf'(?<![\w]){re.escape(n)}(?![\w])', text, re.I)] if m]
    return min(pos) if pos else None


def aggregate(items):
    ok = [x for x in items if x['ok']]
    n = len(ok)
    mentions, citations = sum(x['mentioned'] for x in ok), sum(x['cited'] for x in ok)
    orders = [x['first_mention_order'] for x in ok if x['first_mention_order'] is not None]
    order = round(sum(orders)/len(orders), 2) if orders else None
    return {'answers': n, 'failed': len(items)-n, 'observations': len(items),
            'mention_rate': round(mentions/n, 3) if n else None, 'citation_rate': round(citations/n, 3) if n else None,
            'mention_interval_95': interval(mentions, n), 'citation_interval_95': interval(citations, n),
            'avg_first_mention_order': order, 'avg_rank_when_mentioned': order}


def score(slug, run):
    run = client_path(slug, pathlib.Path(run).resolve(), 'output/evals')
    cfg = load_config(slug)
    aliases = [a for a in cfg.get('brand', {}).get('aliases', []) if a] or [cfg.get('client', {}).get('name', slug)]
    domains = [domain(x) for x in cfg.get('brand', {}).get('domains', []) if x]
    if not domains: domains = [domain(cfg.get('client', {}).get('website', ''))]
    comps = [c for c in cfg.get('competitors', []) if c.get('name')]
    manifest = read_json(run/'manifest.json', {})
    if manifest:
        require_valid('evaluation', manifest)
        if manifest['client'] != slug:
            raise ValueError('Evaluation manifest belongs to another client')
    prompts = {str(p['id']): p for p in manifest.get('prompts', [])}
    rows = [json.loads(l) for l in (run/'answers.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('engine'), str) or not isinstance(row.get('prompt_id'), str):
            raise ValueError('Evaluation observations need engine and prompt_id strings')
        attempt = row.get('attempt', 1)
        if not isinstance(attempt, int) or isinstance(attempt, bool) or attempt < 1:
            raise ValueError('Evaluation attempt must be a positive integer')
        if row.get('prompt_hash') and 'prompt' in row and row['prompt_hash'] != digest(row['prompt']):
            raise ValueError('Prompt text no longer matches its recorded hash')
    unique = deduplicate(rows)
    existing = read_json(run/'scorecard.json', {})
    annotations = {observation_key(x): {k:x[k] for k in ('sentiment', 'client_claim', 'claim_review', 'reviewer_notes') if k in x}
                   for x in existing.get('per_answer', []) if x.get('prompt_hash') and x.get('surface_hash')}
    per, warnings = [], set()
    for r in unique:
        group, origin = cohort(r, prompts.get(str(r.get('prompt_id'))))
        if origin != 'explicit': warnings.add('Cohort migration used: ' + origin)
        base = {k: r.get(k) for k in ('engine', 'prompt_id', 'intent', 'at', 'extraction_confidence')}
        base.update(attempt=r.get('attempt', 1), cohort=group, cohort_source=origin,
                    prompt_hash=r.get('prompt_hash') or digest(r.get('prompt', '')), surface_hash=r.get('surface_hash') or 'legacy-unknown',
                    comparison_eligible=r.get('comparison_eligible', True))
        if not base['comparison_eligible']:
            warnings.add('Unknown account state or region excluded from comparative deltas')
        if not r.get('ok') or not isinstance(r.get('answer'), str) or not r['answer'].strip():
            per.append({**base, 'ok': False, 'error': r.get('error') or 'Missing answer text'}); continue
        cited_urls = sorted(set(u for u in r.get('citations', []) if isinstance(u, str) and u.startswith(('http://', 'https://'))))
        cited = [domain(u) for u in cited_urls]
        pos = {'client': first_pos(r.get('answer', ''), aliases)}
        for c in comps: pos[c['name']] = first_pos(r.get('answer', ''), [c['name'], *c.get('aliases', [])])
        mentioned = [k for k,v in sorted(pos.items(), key=lambda kv: (kv[1] is None, kv[1] or 0)) if v is not None]
        order = mentioned.index('client')+1 if 'client' in mentioned else None
        per.append({**base, **annotations.get(observation_key(base), {}), 'ok': True, 'mentioned': pos['client'] is not None,
                    'cited': any(domain_matches(cd, dd) for cd in cited for dd in domains),
                    'first_mention_order': order, 'rank_among_brands': order,
                    'competitors_mentioned': [m for m in mentioned if m != 'client'],
                    'competitors_cited': sorted({c['name'] for c in comps if c.get('domain') and any(domain_matches(cd, c['domain']) for cd in cited)}),
                    'citation_urls': cited_urls, 'citation_domains': sorted(set(cited)),
                    'own_citation_urls': [u for u in cited_urls if any(domain_matches(u, d) for d in domains)]})
    by = lambda key: {k: aggregate([x for x in per if x.get(key) == k]) for k in sorted({x.get(key) for x in per if x.get(key)})}
    ok, sov = [x for x in per if x['ok']], {}
    for c in [{'name': 'client'}] + comps:
        name = c['name']
        hits = sum(x['mentioned'] if name == 'client' else name in x['competitors_mentioned'] for x in ok)
        sov[cfg.get('client', {}).get('name', slug) if name == 'client' else name] = round(hits/len(ok), 3) if ok else None
    card = {'schema_version': 2, 'client': slug, 'run': run.name, 'scored': now(), 'manifest_hash': digest(manifest) if manifest else None,
            'totals': aggregate(per), 'by_engine': by('engine'), 'by_intent': by('intent'), 'by_cohort': by('cohort'),
            'share_of_voice': dict(sorted(sov.items(), key=lambda kv: -(kv[1] or 0))), 'per_answer': per,
            'coverage': {'raw_rows': len(rows), 'raw_failed_rows': sum(not r.get('ok') for r in rows), 'distinct_observations': len(per), 'retry_rows_removed': len(rows)-len(per), 'engines': sorted({x['engine'] for x in per})},
            'warnings': sorted(warnings), 'definitions': {'rank_among_brands': 'Deprecated alias for first textual mention order, not recommendation rank',
            'share_of_voice': 'Fraction of valid answers mentioning each brand; values need not sum to one',
            'intervals': 'Descriptive Wilson intervals; repeated prompts may be correlated'}}
    prev = sorted(p for p in run.parent.iterdir() if p.is_dir() and p.name < run.name and (p/'scorecard.json').exists())
    if prev:
        pc = read_json(prev[-1]/'scorecard.json', {})
        previous = {observation_key(x): x for x in pc.get('per_answer', []) if x.get('ok') and x.get('comparison_eligible', True) and x.get('prompt_hash') and x.get('surface_hash') and x.get('surface_hash') != 'legacy-unknown'}
        current = {observation_key(x): x for x in per if x.get('ok') and x.get('comparison_eligible', True) and x.get('surface_hash') != 'legacy-unknown'}
        matched = sorted(current.keys() & previous.keys())
        comparison = {'run': prev[-1].name, 'comparable': bool(matched), 'matched_answers': len(matched), 'current_valid': len(ok),
                      'previous_valid': pc.get('totals', {}).get('answers'),
                      'reason': 'Matched prompt text, engine, attempt and surface configuration' if matched else 'No verified matching observations; legacy or changed configuration'}
        for field, result in (('mentioned', 'mention_rate'), ('cited', 'citation_rate')):
            comparison[result] = round(sum(current[k][field]-previous[k][field] for k in matched)/len(matched), 3) if matched else None
        card['vs_previous'] = comparison
    write_json(run/'scorecard.json', card)
    return card


if __name__ == '__main__':
    if len(sys.argv) < 3: sys.exit('usage: eval_score.py <client> <run dir> [--json]')
    result = score(sys.argv[1], pathlib.Path(sys.argv[2]))
    print(json.dumps({k:v for k,v in result.items() if k != 'per_answer'}, indent=2, ensure_ascii=False))
