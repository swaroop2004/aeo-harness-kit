"""Stable CLI entry point for the harness helpers (run `python infra/scripts/harness.py --help`)."""
import argparse, json, pathlib, subprocess, sys
from common import ROOT, client_dir, read_json
from quality import readiness
from store import records

COMMANDS = {'organize': 'organize_inputs.py', 'analytics': 'analytics.py', 'audit': 'technical_audit.py',
            'priorities': 'opportunities.py', 'publication': 'publication.py', 'move': 'workflow.py',
            'assemble': 'assemble_content.py', 'score': 'eval_score.py', 'kpis': 'eval_kpis.py', 'outcomes': 'outcomes.py', 'backup': 'backup.py',
            'lint': 'content_lint.py', 'prose': 'prose_check.py', 'schema': 'schema_build.py', 'facts': 'facts.py',
            'publish': 'publish.py', 'competitors': 'competitor_watch.py', 'crawl': 'crawl_site.py', 'validate-config': 'validate_config.py',
            'cannibalization': 'cannibalization.py'}


def status(slug):
    d = client_dir(slug)
    content = []
    for stage in ('draft','review','final'):
        for folder in sorted((d / 'output/content' / stage).glob('*')):
            if folder.is_dir() and (folder / 'content.md').is_file():
                try: qa = readiness(folder, slug)
                except (ValueError, OSError, TypeError, KeyError) as e: qa = {'pass':False,'failures':[str(e)]}
                content.append({'folder':folder.name, 'stage':stage, **qa})
    return {'schema_version':1,'client':slug,'content':content,
            'analytics':[{k:v for k,v in x.items() if k!='observations'} for x in records('analytics',slug)],
            'opportunities':records('opportunity',slug),'publications':records('publication',slug),
            'jobs':records('job',slug)}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command',choices=['status',*COMMANDS]); a=ap.parse_args(sys.argv[1:2]); rest=sys.argv[2:]
    if a.command=='status':
        if len(rest)!=1: ap.error('status requires <client>')
        print(json.dumps(status(rest[0]),indent=2,ensure_ascii=False))
    else:
        sys.exit(subprocess.call([sys.executable,str(ROOT/'infra/scripts'/COMMANDS[a.command]),*rest]))
