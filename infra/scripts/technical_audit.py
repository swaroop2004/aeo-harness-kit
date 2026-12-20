"""Evidence-based local inventory audit; never edits a website or invents an SEO score."""
import argparse, collections, hashlib, json, urllib.error, urllib.request
from urllib.parse import urlparse, urljoin
from common import client_dir, read_json, write_json, now, today


# AI crawlers: search/answer bots (must stay allowed to be cited) and training bots (a business choice; reported, not judged)
AI_BOTS = {'OAI-SearchBot': 'search', 'ChatGPT-User': 'search', 'PerplexityBot': 'search', 'Perplexity-User': 'search',
           'Claude-SearchBot': 'search', 'Claude-User': 'search', 'Bingbot': 'search', 'Googlebot': 'search', 'Applebot': 'search',
           'GPTBot': 'training', 'ClaudeBot': 'training', 'Google-Extended': 'training', 'Applebot-Extended': 'training',
           'CCBot': 'training', 'Meta-ExternalAgent': 'training', 'Bytespider': 'training'}


def fetch_text(url, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': 'aeo-harness-audit/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(500_000).decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, ''
    except Exception as e:  # a network failure is evidence too, never a pass
        return None, str(e)[:200]


def robots_blocks_root(robots, agent):
    """True when robots.txt disallows '/' for this agent (its own group, else the * group). 'Allow: /' in the group wins."""
    groups, current, seen_rule = {}, [], False
    for raw in robots.splitlines():
        line = raw.split('#', 1)[0].strip()
        if ':' not in line:
            continue
        key, value = (x.strip() for x in line.split(':', 1))
        key = key.lower()
        if key == 'user-agent':
            if seen_rule:
                current, seen_rule = [], False
            current.append(value.lower())
            groups.setdefault(value.lower(), [])
        elif key in ('allow', 'disallow') and current:
            seen_rule = True
            for ua in current:
                groups[ua].append((key, value))
    rules = groups.get(agent.lower())
    if rules is None:
        rules = groups.get('*', [])
    if any(k == 'allow' and v == '/' for k, v in rules):
        return False
    return any(k == 'disallow' and v == '/' for k, v in rules)


def stale_on_site(slug_dir, llms_text, llms_url):
    """Superseded client facts (knowledge/facts.json 'stale' patterns) still on the live site or in llms.txt.
    AI engines quote these surfaces, so an old number there outlives any fix in our drafts."""
    import re
    facts = read_json(slug_dir / 'knowledge/facts.json', {}).get('facts', [])
    surfaces = [(llms_url, llms_text or '')]
    for page in sorted((slug_dir / 'knowledge/site/pages').glob('*.md')):
        text = page.read_text(encoding='utf-8')
        m = re.search(r'^url:\s*(\S+)', text, re.M)
        surfaces.append((m.group(1).strip(chr(34)+chr(39)) if m else page.name, text))
    out = []
    for fact in facts:
        for rx in fact.get('stale', []):
            for url, text in surfaces:
                hit = re.search(rx, text, re.I | re.M)
                if hit:
                    out.append(('stale_fact_on_site', url + '#' + fact['id'], 'warning',
                                f"Superseded fact on the site: '{hit.group(0)}' (now: {fact.get('value')})",
                                {'fact_id': fact['id'], 'found': hit.group(0), 'current_value': fact.get('value')}))
    return out


def ai_access(site, pages, fetch=fetch_text):
    """AI-answer access findings: robots.txt per AI bot, llms.txt, home-page Organization schema. Returns (findings, checked_urls)."""
    out, checked = [], []
    root = site.rstrip('/') + '/'
    robots_url, llms_url = urljoin(root, 'robots.txt'), urljoin(root, 'llms.txt')
    status, robots = fetch(robots_url)
    checked.append(robots_url)
    if status != 200:
        out.append(('robots_unavailable', robots_url, 'warning', 'robots.txt could not be read',
                    {'status': status, 'error': robots if status is None else ''}))
    else:
        blocked = {b: kind for b, kind in AI_BOTS.items() if robots_blocks_root(robots, b)}
        for bot, kind in blocked.items():
            if kind == 'search':
                out.append(('ai_search_bot_blocked', robots_url + '#' + bot, 'critical',
                            f'{bot} is blocked: pages cannot be fetched for AI answers', {'bot': bot, 'kind': kind}))
        training = sorted(b for b, k in blocked.items() if k == 'training')
        if training:
            out.append(('ai_training_bots_blocked', robots_url + '#training', 'opportunity',
                        'AI training crawlers are blocked (business choice; confirm it is intended)', {'bots': training}))
        if 'sitemap:' not in robots.lower():
            out.append(('robots_no_sitemap', robots_url + '#sitemap', 'opportunity', 'robots.txt does not list the sitemap', {}))
    status, llms = fetch(llms_url)
    checked.append(llms_url)
    ai_access.last_llms = llms if status == 200 else ''
    if status != 200 or not llms.strip().startswith('#'):
        out.append(('llms_txt_missing', llms_url, 'opportunity',
                    'No llms.txt (optional: a curated index of key pages for AI agents)', {'status': status}))
    home = next((p for p in pages if (urlparse(p.get('url', '')).path.rstrip('/') or '/') == '/'), None)
    if home is not None:
        types = set(home.get('schema_types') or [])
        checked.append(home['url'] + '#schema')
        if not types & {'Organization', 'Corporation', 'LocalBusiness', 'OnlineBusiness'}:
            out.append(('org_schema_missing', home['url'] + '#schema', 'warning',
                        'Home page has no Organization JSON-LD (name, logo, sameAs profiles)', {'schema_types': sorted(types)}))
    return out, checked


def audit_inventory(inventory, previous=None, at=None, extra=None, extra_checked=()):
    at = at or now()
    prior = {x['id']: x for x in (previous or {}).get('findings', [])}
    pages = inventory.get('pages', [])
    observations = inventory.get('observations', pages)
    fresh = [p for p in pages if not p.get('stale')]
    observed_paths = {(urlparse(p.get('requested_url',p.get('url',''))).path.rstrip('/') or '/'):p for p in observations}
    findings = []
    def finding(code, url, severity, title, evidence, owner='developer'):
        fid = hashlib.sha256((code+'|'+url).encode()).hexdigest()[:20]
        old = prior.get(fid,{})
        findings.append({'id':fid,'code':code,'url':url,'severity':severity,'title':title,'evidence':evidence,
                         'owner':owner,'first_seen':old.get('first_seen',at),'last_seen':at,
                         'status':'open','change':'still_open' if old.get('status')=='open' else 'new'})
    incoming = collections.Counter()
    graph = {}
    for p in fresh:
        path = urlparse(p['url']).path.rstrip('/') or '/'
        graph[path] = [urlparse(x).path.rstrip('/') or '/' for x in p.get('internal_links',[])]
        incoming.update(graph[path])
        if not p.get('title'): finding('missing_title',p['url'],'warning','Missing title',{'title':p.get('title','')},'content')
        if not p.get('meta_description'): finding('missing_description',p['url'],'warning','Missing meta description',{'meta_description':''},'content')
        if p.get('noindex'): finding('noindex',p['url'],'critical' if p.get('in_sitemap') else 'warning','Page excluded from indexing',{'robots':p.get('robots'), 'in_sitemap':p.get('in_sitemap')})
        if p.get('h1_count', 1 if p.get('h1') else 0) != 1:
            finding('h1_count',p['url'],'warning','Review H1 structure',{'h1_count':p.get('h1_count'), 'h1':p.get('h1')},'content')
        if not p.get('canonical'): finding('missing_canonical',p['url'],'warning','Missing canonical link',{'canonical':''})
        elif p['canonical'].rstrip('/') != p['url'].rstrip('/'):
            finding('canonical_elsewhere',p['url'],'warning','Canonical points to another URL',{'canonical':p['canonical']})
        if p.get('schema_errors'): finding('invalid_jsonld',p['url'],'warning','Invalid JSON-LD',{'errors':p['schema_errors']})
        if len(p.get('redirect_chain',[])) > 1: finding('redirect_chain',p['url'],'warning','Multiple redirects',{'chain':p['redirect_chain']})
        for target in graph[path]:
            observed = observed_paths.get(target,{})
            if observed.get('status') in (404,410):
                finding('broken_internal_link',p['url']+'#'+target,'warning','Internal link target is missing',{'source':p['url'],'target':target,'status':observed['status']},'content')
    depth, queue = {'/':0}, collections.deque(['/'])
    while queue:
        path = queue.popleft()
        for target in graph.get(path,[]):
            if target not in depth: depth[target]=depth[path]+1; queue.append(target)
    for p in fresh:
        path = urlparse(p['url']).path.rstrip('/') or '/'
        if path != '/' and not incoming[path] and p.get('in_sitemap'):
            finding('orphan_candidate',p['url'],'warning','No incoming links observed',{'crawl_complete':inventory.get('coverage',{}).get('complete',False),'candidate_only':True},'content')
        if depth.get(path,0)>3:
            finding('deep_page',p['url'],'opportunity','Page takes more than three clicks from home',{'depth':depth[path]},'content')
    for field, code in (('hash','duplicate_content'),('title','duplicate_title'),('meta_description','duplicate_description')):
        groups = collections.defaultdict(list)
        for p in fresh:
            if p.get(field): groups[p[field]].append(p['url'])
        for urls in groups.values():
            if len(urls)>1:
                finding(code,sorted(urls)[0],'warning',code.replace('_',' ').capitalize(),{'urls':sorted(urls)},'content')
    for p in observations:
        if p.get('status') != 200 and not p.get('skipped'):
            finding('fetch_failure',p['url'],'warning','Page could not be fetched successfully',{'status':p.get('status'),'error':p.get('error','')})
    for code, url, severity, title, evidence in (extra or []):
        finding(code, url, severity, title, evidence)
    current = {x['id'] for x in findings}
    fresh_urls = {p['url'] for p in fresh} | set(extra_checked)
    for fid, old in prior.items():
        if fid in current: continue
        if old.get('status') == 'resolved':
            findings.append({**old, 'change':'resolved_previously'}); continue
        observable = old.get('url','') in fresh_urls or old.get('url','').split('#')[0] in fresh_urls
        # Global graph/group conclusions need a complete crawl before being resolved.
        if old.get('code') in ('duplicate_content','duplicate_title','duplicate_description','orphan_candidate','deep_page'):
            observable = observable and inventory.get('coverage',{}).get('complete',False)
        findings.append({**old,'status':'resolved' if observable else old.get('status','open'),
                         'change':'fixed' if observable else 'not_rechecked',
                         **({'resolved_at':at} if observable else {})})
    return {'schema_version':1,'at':at,'site':inventory.get('site'),'inventory_crawled':inventory.get('crawled'),
            'coverage':inventory.get('coverage',{'complete':False,'reason':'legacy inventory lacks coverage'}),
            'findings':sorted(findings,key=lambda x:({'critical':0,'warning':1,'opportunity':2}.get(x['severity'],3),x['id'])),
            'link_depth':depth,'not_measured':['Field Core Web Vitals','Lab performance','Search Console indexing and generative AI inclusion setting',
                                             'AI bot access through a WAF/CDN (robots.txt rules are checked, firewall behavior is not)','Near-duplicate semantic similarity','hreflang return-link validation'],
            'method':'Deterministic observed inventory checks; no aggregate SEO score; thresholds are heuristics'}


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('client'); ap.add_argument('--json',action='store_true')
    ap.add_argument('--offline',action='store_true',help='skip the live robots.txt / llms.txt fetch')
    a=ap.parse_args(); d=client_dir(a.client)
    inventory=read_json(d/'knowledge/site-inventory.json')
    if not inventory: ap.error('Run crawl_site.py first; site inventory is missing')
    out=d/'knowledge/audit'
    paths=sorted(out.glob('*-technical.json'))
    site=read_json(d/'knowledge/config.json',{}).get('client',{}).get('website') or inventory.get('site','')
    extra, checked = ([], []) if a.offline else ai_access(site, inventory.get('pages',[]))
    llms_url = site.rstrip('/') + '/llms.txt'
    extra += stale_on_site(d, '' if a.offline else getattr(ai_access, 'last_llms', ''), llms_url)
    checked = list(checked) + [p['url'] for p in inventory.get('pages', [])]
    report=audit_inventory(inventory,read_json(paths[-1],{}) if paths else {},extra=extra,extra_checked=checked); report['client']=a.client
    report['ai_access_checked']=not a.offline
    target=out/f'{today()}-technical.json'; write_json(target,report)
    lines=['# Technical audit', '', f"Generated: {report['at']}",f"Inventory: {report.get('inventory_crawled')}",
           '', 'Checks are based on the saved crawl. No live-site changes were made.', '',
           '| Severity | Status | Issue | URL | Evidence |', '|---|---|---|---|---|']
    for f in report['findings']:
        evidence=json.dumps(f['evidence'],ensure_ascii=False).replace('|','\\|').replace('\n',' ')
        lines.append(f"| {f['severity']} | {f['change']} | {f['title']} | {f['url']} | {evidence} |")
    lines.extend(['','Not measured: '+ '; '.join(report['not_measured']), '', report['method']])
    target.with_suffix('.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2) if a.json else str(target))


if __name__=='__main__': main()
