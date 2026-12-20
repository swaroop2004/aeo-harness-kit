"""Organize client source material without modifying originals. Dry run unless --apply.

Imported copies remain private under knowledge/<category>/source-material/.
The source index records exact hashes and provenance, not factual endorsement.
"""
import argparse
import hashlib
import json
import pathlib
import shutil
from common import client_dir, client_path, now, read_json, write_json


def category(relative):
    name = relative.name.lower()
    if 'keyword' in name and relative.suffix.lower() == '.csv':
        return 'keyword-research'
    if any(s in name for s in ('projection', 'keywords &', 'kpi', 'share_of_answer', 'share-of-answer')):
        return 'strategy'
    if any(s in name for s in ('26_week', '26-week', 'execution_plan')):
        return 'content-plans'
    if 'meeting' in name:
        return 'meetings'
    if any(s in name for s in ('answer', 'edited_')):
        return 'client-feedback'
    if any(s in name for s in ('sample',)):
        return 'editorial'
    return 'reference'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def organize(slug, apply=False):
    root = client_dir(slug)
    entries = []
    for source in sorted((root / 'input').rglob('*')):
        if not source.is_file() or source.name.startswith('.'):
            continue
        source = client_path(slug, source, 'input')
        relative = source.relative_to(root / 'input')
        group = category(relative)
        dest = client_path(slug, root / 'knowledge' / group / 'source-material' / relative, 'knowledge')
        sha = digest(source)
        if dest.exists() and digest(dest) != sha:
            raise ValueError(f'Existing working copy differs; refusing overwrite: {dest}')
        entries.append({'source': source.relative_to(root).as_posix(),
                        'working_copy': dest.relative_to(root).as_posix(), 'category': group,
                        'sha256': sha, 'bytes': source.stat().st_size,
                        'received_date': relative.parts[0] if len(relative.parts) > 1 else None,
                        'privacy': 'private-client-material', 'status': 'unchanged' if dest.exists() else 'copy',
                        'evidence_status': 'source material; claims require current verification'})
    # Validate the complete plan before copying anything.
    if apply:
        for entry in entries:
            dest = client_path(slug, root / entry['working_copy'], 'knowledge')
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(root / entry['source'], dest)
            if digest(dest) != entry['sha256']:
                raise OSError(f'Copy verification failed: {dest}')
        index = root / 'knowledge/source-index.json'
        existing = read_json(index, {})
        # Do not rewrite timestamps on an identical second run.
        normalized = [{**e, 'status': 'indexed'} for e in entries]
        if existing.get('entries') != normalized:
            write_json(index, {'schema_version': 1, 'client': slug, 'created_at': now(),
                               'privacy': 'private-client-material', 'entries': normalized})
        added = sum(e['status'] == 'copy' for e in entries)
        if added:
            with (root / 'knowledge/changelog.md').open('a', encoding='utf-8') as f:
                f.write(f'\n- {now()} Organized {added} source documents into knowledge categories; originals retained in input. Provenance: knowledge/source-index.json.\n')
    return {'client': slug, 'applied': apply, 'files': len(entries),
            'new_copies': sum(e['status'] == 'copy' for e in entries), 'entries': entries}


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('client')
    modes = ap.add_mutually_exclusive_group()
    modes.add_argument('--apply', action='store_true')
    modes.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    try:
        print(json.dumps(organize(a.client, a.apply), ensure_ascii=False, indent=2))
    except (ValueError, OSError) as e:
        ap.exit(1, str(e) + '\n')
