"""Validated local content transitions. Publication remains a separate approval."""
import argparse, json, pathlib
from common import client_dir, client_path, read_json, write_json, now, append_changelog
from quality import readiness

TRANSITIONS = {'plan': ('draft',), 'draft': ('review',), 'review': ('draft', 'final'), 'final': ('review',)}


def move(slug, folder, source, target, reviewer='', expected_hash=''):
    if source not in TRANSITIONS or target not in TRANSITIONS[source]:
        raise ValueError('Invalid stage transition')
    if not folder or pathlib.Path(folder).name != folder or folder in ('.', '..') or '/' in folder or '\\' in folder:
        raise ValueError('Invalid content folder')
    base = client_dir(slug) / 'output/content'
    src = client_path(slug, base / source / folder, 'output/content')
    dst = client_path(slug, base / target / folder, 'output/content')
    if not src.is_dir() or dst.exists():
        raise ValueError('Content missing or destination already exists')
    if target in ('review', 'final'):
        ready = readiness(src, slug)
        if not ready['pass']:
            raise ValueError('; '.join(ready['failures']))
        if target == 'final':
            if not reviewer.strip() or expected_hash != ready['artifact_hash']:
                raise ValueError('Named reviewer and current artifact hash required for final approval')
            write_json(src / 'review.json', {'schema_version': 1, 'client': slug, 'reviewer': reviewer.strip(),
                       'artifact_hash': ready['artifact_hash'], 'decision': 'approved', 'at': now()})
    dst.parent.mkdir(parents=True, exist_ok=True)
    src.rename(dst)
    doc = read_json(dst / 'content.json')
    if doc:
        doc.update(stage=target, folder=str(dst.relative_to(client_dir(slug).parents[1])).replace('\\', '/'))
        write_json(dst / 'content.json', doc)
    append_changelog(slug, f'moved {folder}: {source} → {target}' + (f' (reviewer: {reviewer})' if target == 'final' else ''))
    return {'ok': True, 'stage': target}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('client'); ap.add_argument('folder'); ap.add_argument('--from', dest='source', required=True)
    ap.add_argument('--to', required=True); ap.add_argument('--reviewer', default=''); ap.add_argument('--hash', default='')
    a = ap.parse_args()
    try: print(json.dumps(move(a.client, a.folder, a.source, a.to, a.reviewer, a.hash)))
    except (ValueError, OSError) as e: ap.exit(1, str(e) + '\n')
