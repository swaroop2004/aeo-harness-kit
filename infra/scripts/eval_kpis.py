#!/usr/bin/env python3
"""Count citations, not inferred quotations. Keeps every independent attempt."""
import collections, json, pathlib, sys
from common import client_path, write_json
from eval_score import score


def kpis(slug, run):
    run = client_path(slug, pathlib.Path(run).resolve(), 'output/evals')
    card = score(slug, run)
    res = {'schema_version': 2, 'client': slug, 'by_engine': {}, 'engines': sorted(card['by_engine']),
           'definitions': {'cited_own_site': 'Valid answers with a captured owned-domain URL; not proof of quotation',
                           'sources': 'Distinct captured citation URLs per answer; unlinked source chips excluded'},
           'coverage': card['coverage'], 'warnings': card['warnings']}
    total, competitors, category_n = collections.Counter(), collections.Counter(), 0
    for engine in res['engines']:
        e = {}
        for group in ('brand', 'category', 'unclassified'):
            all_rows = [r for r in card['per_answer'] if r['engine'] == engine and r['cohort'] == group]
            rows = [r for r in all_rows if r['ok']]
            values = {'answers': len(rows), 'failed': len(all_rows)-len(rows), 'mentioned': sum(r['mentioned'] for r in rows),
                      'cited_own_site': sum(r['cited'] for r in rows), 'sources': sum(len(r['citation_urls']) for r in rows),
                      'own_sources': sum(len(r['own_citation_urls']) for r in rows)}
            e[group] = values
            for k,v in values.items(): total[f'{group}.{k}'] += v
            if group == 'category':
                category_n += len(rows)
                for r in rows:
                    competitors.update(r['competitors_mentioned']); competitors['client'] += r['mentioned']
        res['by_engine'][engine] = e
    res['totals'] = dict(total)
    res['category_share_of_voice'] = {'answers': category_n, **competitors}
    write_json(run/'kpis.json', res)
    return res


if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit('usage: eval_kpis.py <run dir> [--client <slug>]')
    run = pathlib.Path(sys.argv[1]).resolve()
    slug = sys.argv[sys.argv.index('--client')+1] if '--client' in sys.argv else run.parents[2].name
    print(json.dumps(kpis(slug, run), indent=2))
