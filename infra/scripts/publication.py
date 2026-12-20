"""Version-bound export, Sanity draft staging, explicit publication, and live verification.

Sanity mappings are reviewed CMS-native JSON in cms-document.json, not a lossy Markdown conversion.
No remote writes happen unless --apply is passed. Publishing additionally requires a current approval.
"""
import argparse, hashlib, json, os, pathlib, re, urllib.parse, urllib.request
from common import client_dir, client_path, read_json, write_json, now, front_matter
from quality import readiness, artifact_hash
from contracts import require_valid
from store import save, event


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def approved(folder, slug):
    ready = readiness(folder, slug)
    review = read_json(folder / 'review.json', {})
    if not ready['pass'] or review.get('artifact_hash') != ready['artifact_hash'] or review.get('decision') != 'approved' or not review.get('reviewer', '').strip():
        raise ValueError('Current QA and named editorial approval are required')
    doc = read_json(folder / 'content.json', {})
    meta, body = front_matter((folder / 'content.md').read_text(encoding='utf-8'))
    research = read_json(folder / 'research.json', {})
    if doc.get('meta') != meta or doc.get('body_markdown') != body.strip():
        raise ValueError('Assembled content differs from approved Markdown; reassemble and review')
    for key, default in (('short_answer',''), ('schema_jsonld',{}), ('key_numbers',[]), ('sources',[]),
                         ('fact_ledger',[]), ('internal_links',[]), ('jtbd_questions',[]), ('competitor_gaps',[]),
                         ('original_elements',[]), ('client_data_requests',[])):
        if doc.get(key,default) != research.get(key,default):
            raise ValueError(f'Assembled {key} differs from approved research')
    return ready['artifact_hash']


def prepare(slug, folder, adapter='export'):
    folder = client_path(slug, folder, 'output/content')
    version = approved(folder, slug)
    doc = read_json(folder / 'content.json')
    payload = {k: v for k, v in doc.items() if k not in ('qa', 'folder', 'stage', 'assembled')}
    if adapter == 'sanity':
        payload = read_json(folder / 'cms-document.json', {})
        if not payload.get('_type') or not payload.get('body') or not isinstance(payload.get('slug'), dict):
            raise ValueError('Prepare reviewed cms-document.json with _type, Portable Text body, and slug.current')
        if payload['slug'].get('current') != doc['meta'].get('slug'):
            raise ValueError('CMS document slug differs from approved content')
        if payload.get('title') != doc['meta'].get('title'):
            raise ValueError('CMS title differs from approved content')
        # Required fields per document type come from the client's config (integrations.sanity.required_fields); no invented references.
        required = (read_json(client_dir(slug) / 'knowledge/config.json', {}).get('integrations', {}).get('sanity', {})
                    .get('required_fields', {}).get(payload['_type'], []))
        absent = [f for f in required if not payload.get(f)]
        if absent:
            raise ValueError(f"{payload['_type']} requires {', '.join(required)} (missing: {', '.join(absent)})")
        payload = {**payload, '_id': 'drafts.harness-' + doc['content_id']}
        payload = {k:v for k,v in payload.items() if k not in ('_rev','_createdAt','_updatedAt')}
    previous = read_json(folder / 'publication.json', {})
    if previous.get('artifact_hash') == version and previous.get('adapter') == adapter and previous.get('payload_hash') == digest(payload):
        # Preparing an already published version must not reset the replay guard.
        return previous
    record = {'schema_version': 1, 'client': slug, 'content_id': doc['content_id'], 'artifact_hash': version,
              'status': 'staged', 'adapter': adapter, 'payload_hash': digest(payload), 'staged_at': now()}
    require_valid('publication', record)
    write_json(folder / 'publication-payload.json', payload)
    write_json(folder / 'publication.json', record)
    save('publication', slug, doc['content_id'], record)
    return record


def approve_mapping(slug, folder, reviewer, version, payload_hash):
    folder = client_path(slug, folder, 'output/content')
    record = read_json(folder / 'publication.json', {})
    current = approved(folder, slug)
    payload = read_json(folder / 'publication-payload.json', {})
    if (not reviewer.strip() or version != current or record.get('artifact_hash') != current
            or payload_hash != digest(payload) or payload_hash != record.get('payload_hash')):
        raise ValueError('Mapping review requires named reviewer, current artifact hash and exact payload hash')
    review = {'reviewer':reviewer.strip(), 'decision':'approved', 'artifact_hash':current,
              'payload_hash':payload_hash, 'at':now()}
    write_json(folder / 'cms-review.json', review)
    return review


def sanity_request(slug, route, payload=None):
    cfg = read_json(client_dir(slug) / 'knowledge/config.json', {}).get('integrations', {}).get('sanity', {})
    project, dataset = cfg.get('project_id', ''), cfg.get('dataset', '')
    if not re.fullmatch(r'[a-z0-9]+', project) or not re.fullmatch(r'[a-zA-Z0-9_-]+', dataset):
        raise ValueError('Configure integrations.sanity.project_id and dataset')
    token = os.environ.get(cfg.get('token_env', 'SANITY_API_TOKEN'))
    if not token: raise ValueError('Configured Sanity token environment variable is missing')
    url = f'https://{project}.api.sanity.io/v2025-02-19/data/{route}/{dataset}'
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload else None,
          headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=45) as r: return json.load(r)


def remote(slug, folder, publish=False, apply=False, reviewer='', version='', payload_hash='', base_revision=''):
    folder = client_path(slug, folder, 'output/content')
    record = read_json(folder / 'publication.json', {})
    current = approved(folder, slug)
    payload = read_json(folder / 'publication-payload.json', {})
    if record.get('artifact_hash') != current or digest(payload) != record.get('payload_hash'):
        raise ValueError('Staging is stale; stage and review this version again')
    if record.get('adapter') != 'sanity': raise ValueError('Remote operation requires Sanity adapter')
    mapping = read_json(folder / 'cms-review.json', {})
    if (mapping.get('decision') != 'approved' or not mapping.get('reviewer', '').strip()
            or mapping.get('artifact_hash') != current or mapping.get('payload_hash') != record['payload_hash']):
        raise ValueError('Exact CMS payload needs a named mapping approval before upload')
    if record.get('status') != 'staged':
        raise ValueError('This version is already published; publication replay refused')
    docid = payload['_id'].removeprefix('drafts.')
    draft = sanity_query(slug, '*[_id == $id][0]', {'id':payload['_id']})
    clean = lambda d: {k:v for k,v in (d or {}).items() if k not in ('_rev','_createdAt','_updatedAt')}
    if draft and digest(clean(draft)) != digest(payload):
        raise ValueError('Remote draft differs from approved payload; refusing overwrite')
    # create fails on races rather than replacing another editor's work.
    mutations = [{'create': payload}] if not draft else []
    if publish:
        if not reviewer.strip() or version != current or payload_hash != record['payload_hash']:
            raise ValueError('Publication requires named reviewer, current --hash and --payload-hash')
        if record.get('status') != 'staged' or not record.get('remote_staged_at'):
            raise ValueError('Upload and review the CMS draft before publication')
        # Refuse overwrite if a newer draft was edited in Studio.
        query = '*[_id == $id][0]'
        if not draft or not draft.get('_rev'): raise ValueError('CMS draft with revision required')
        previous = sanity_query(slug, query, {'id':docid})
        if previous and (not base_revision or base_revision != previous.get('_rev')):
            raise ValueError('Existing publication requires explicit matching --base-revision approval')
        published = {**payload, '_id': docid}
        # Guard the draft revision in the same transaction as publication; preserve the draft.
        mutations = [{'patch':{'id':payload['_id'], 'ifRevisionID':draft['_rev'], 'set':{'title':payload['title']}}}]
        if previous:
            removed = [k for k in previous if k not in published and k not in ('_rev','_createdAt','_updatedAt')]
            patch = {'id':docid, 'ifRevisionID':base_revision, 'set':{k:v for k,v in published.items() if k != '_id'}}
            if removed: patch['unset'] = removed
            mutations.append({'patch':patch})
        else:
            mutations.append({'create':published})
    if not apply: return {'dry_run': True, 'operation': 'publish' if publish else 'stage-draft', 'id': docid, 'artifact_hash': current, 'payload_hash': record['payload_hash']}
    if publish:
        event(slug, 'publication-approval', record['content_id'], {'reviewer': reviewer, 'artifact_hash': current, 'payload_hash': record['payload_hash']})
        rollback = {'previous_document': previous, 'artifact_hash':current, 'payload_hash':payload_hash, 'at':now()}
        # Versioned rollback evidence is retained before any remote write.
        write_json(folder / 'publication-history' / (digest(rollback) + '-rollback.json'), rollback)
        write_json(folder / 'publication-rollback.json', rollback)
    response = sanity_request(slug, 'mutate', {'mutations': mutations}) if mutations else {}
    record.update(remote_id=docid, transaction_id=response.get('transactionId'))
    record['published_at' if publish else 'remote_staged_at'] = now()
    if publish: record.update(status='published', reviewer=reviewer)
    write_json(folder / 'publication.json', record); save('publication', slug, record['content_id'], record)
    return record


def sanity_query(slug, query, params):
    cfg = read_json(client_dir(slug) / 'knowledge/config.json', {}).get('integrations', {}).get('sanity', {})
    project, dataset = cfg.get('project_id', ''), cfg.get('dataset', '')
    if not re.fullmatch(r'[a-z0-9]+', project) or not re.fullmatch(r'[a-zA-Z0-9_-]+', dataset): raise ValueError('Invalid Sanity configuration')
    token = os.environ.get(cfg.get('token_env', 'SANITY_API_TOKEN'))
    if not token: raise ValueError('Missing configured Sanity token')
    qs = urllib.parse.urlencode({'query': query, 'perspective': 'raw', **{'$'+k: json.dumps(v) for k,v in params.items()}})
    req = urllib.request.Request(f'https://{project}.api.sanity.io/v2025-02-19/data/query/{dataset}?{qs}', headers={'Authorization': 'Bearer '+token})
    with urllib.request.urlopen(req, timeout=45) as r: return json.load(r).get('result')


def verify(slug, folder):
    folder = client_path(slug, folder, 'output/content')
    record = read_json(folder / 'publication.json', {})
    doc = read_json(folder / 'content.json', {})
    current = approved(folder, slug)
    if record.get('artifact_hash') != current or record.get('status') not in ('published', 'verified', 'verified_partial', 'verification_failed'):
        raise ValueError('Verify the exact version already published')
    url = doc['meta'].get('url', '')
    website = read_json(client_dir(slug) / 'knowledge/config.json', {})['client']['website']
    u = urllib.parse.urlparse(url)
    if u.scheme not in ('https','http') or u.hostname != urllib.parse.urlparse(website).hostname:
        raise ValueError('Publication URL must use the configured client host')
    # Reuse safe crawler transport and semantic parser.
    from crawl_site import parse
    observed = parse(url, '', u.netloc.removeprefix('www.'))
    failures = []
    if observed.get('status') != 200: failures.append('Published URL is not HTTP 200')
    if observed.get('noindex'): failures.append('Published page is noindex')
    if observed.get('title') != doc['meta'].get('title'): failures.append('Live title differs from approved title')
    if observed.get('meta_description') != doc['meta'].get('meta_description'): failures.append('Live description differs')
    expected_answer = ' '.join(str(doc.get('short_answer', '')).split())
    if expected_answer and expected_answer not in ' '.join(observed.get('_text', '').split()): failures.append('Approved short answer missing from live page')
    record.update(status='verification_failed' if failures else 'verified_partial', verified_at=now(), canonical_url=observed.get('canonical') or url,
                  verification={'failures': failures, 'checks': ['HTTP status','indexability','title','description','short answer'],
                                'manual_checks_required': ['full body','schema semantic consistency','images','internal links','conversion action'],
                                'complete': False})
    write_json(folder / 'publication.json', record); save('publication', slug, record['content_id'], record)
    return record


if __name__ == '__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('action', choices=['prepare','approve-mapping','stage','publish','verify']); ap.add_argument('client'); ap.add_argument('folder')
    ap.add_argument('--adapter', choices=['export','sanity'], default='export'); ap.add_argument('--apply', action='store_true')
    ap.add_argument('--reviewer', default=''); ap.add_argument('--hash', default=''); ap.add_argument('--payload-hash', default='')
    ap.add_argument('--base-revision', default='')
    a=ap.parse_args()
    try:
        if a.action=='prepare': result=prepare(a.client,a.folder,a.adapter)
        elif a.action=='approve-mapping': result=approve_mapping(a.client,a.folder,a.reviewer,a.hash,a.payload_hash)
        elif a.action=='verify': result=verify(a.client,a.folder)
        else: result=remote(a.client,a.folder,a.action=='publish',a.apply,a.reviewer,a.hash,a.payload_hash,a.base_revision)
        print(json.dumps(result,indent=2))
    except (ValueError, OSError, KeyError) as e: ap.exit(1,str(e)+'\n')
