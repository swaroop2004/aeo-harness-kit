"""Explainable mixed-action prioritization; scores are judgments, never forecasts."""
import argparse, hashlib, json, pathlib, math
from common import client_dir, client_path, read_json, write_json, now
from contracts import require_valid
from store import save, records

WEIGHTS = {'business_value': .35, 'demand': .20, 'traction': .20, 'confidence': .25}


def rank(item):
    require_valid('opportunity', item)
    c = item['components']
    if any(not math.isfinite(v) for v in c.values()):
        raise ValueError('Priority components must be finite numbers')
    score = 100 * sum(c[k] / 5 * v for k, v in WEIGHTS.items()) / ((c['effort'] + c['time_to_impact']) / 2)
    return {**item, 'priority_score': round(score, 2), 'scoring_version': 1, 'weights': WEIGHTS,
            'scored_at': now(), 'score_meaning': 'Relative operator prioritization, not predicted traffic or revenue'}


def import_items(slug, path):
    client_dir(slug)
    path = client_path(slug, path)
    data = read_json(path)
    items = data.get('items', []) if isinstance(data, dict) else data
    ranked = [rank(x) for x in items]
    for it in ranked: save('opportunity', slug, it['id'], it)
    ranked.sort(key=lambda x: -x['priority_score'])
    write_json(client_dir(slug) / 'knowledge/opportunities/backlog.json', {'schema_version': 1, 'client': slug, 'updated': now(), 'items': ranked})
    return ranked


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('client'); ap.add_argument('--import', dest='source')
    a = ap.parse_args(); client_dir(a.client)
    print(json.dumps(import_items(a.client, a.source) if a.source else records('opportunity', a.client), indent=2))
