"""Observation identity, cohort migration and domain matching for evals."""
import hashlib, json, math, re
from urllib.parse import urlparse


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def domain(value):
    value = str(value or '').strip().lower()
    try:
        return (urlparse(value if '://' in value else 'https://' + value).hostname or '').removeprefix('www.')
    except ValueError:
        return ''


def domain_matches(host, target):
    host, target = domain(host), domain(target)
    return bool(target and (host == target or host.endswith('.' + target)))


def cohort(row, prompt=None):
    p = prompt or {}
    group = row.get('cohort') or p.get('cohort')
    if group in ('brand', 'category'):
        return group, row.get('cohort_migration') or p.get('cohort_migration') or 'explicit'
    intent = row.get('intent') or p.get('intent')
    if intent:
        return ('brand' if intent == 'brand' else 'category'), 'legacy_intent'
    if re.match(r'^[bc]\d', row.get('prompt_id', '')):
        return ('brand' if row['prompt_id'].startswith('b') else 'category'), 'legacy_id_prefix'
    return 'unclassified', 'missing_metadata'


def observation_key(row):
    return (row.get('engine'), row.get('prompt_id'), row.get('attempt', 1),
            row.get('prompt_hash') or digest(row.get('prompt', '')),
            row.get('surface_hash') or 'legacy-unknown')


def deduplicate(rows):
    chosen = {}
    for row in rows:
        key = observation_key(row)
        if key not in chosen or row.get('ok') or not chosen[key].get('ok'):
            chosen[key] = row
    return list(chosen.values())


def interval(hits, count):
    if not count:
        return None
    p, z = hits / count, 1.96
    den = 1 + z*z/count
    center = (p + z*z/(2*count))/den
    half = z*math.sqrt(p*(1-p)/count + z*z/(4*count*count))/den
    return [round(max(0, center-half), 3), round(min(1, center+half), 3)]
