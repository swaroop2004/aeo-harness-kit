"""Versioned change annotations and evidence-led 28/56/90-day review queues.

Changes JSON is a list or {"changes": [...]}. Each change requires content_id or url,
published_at, change_type, hypothesis, success_metric and baseline_period {from,to,timezone}.
success_metric can be a metric name or {metric,source,timezone}. Optional sources have
url/review_due; product_updates have date/evidence. Annotations are observations, not causal proof.
"""
import argparse, datetime as dt, hashlib, json, pathlib
from urllib.parse import urlparse, urljoin
from common import client_dir, client_path, read_json, write_json, now, load_config
import store


def day(value):
    return dt.date.fromisoformat(str(value)[:10])


def validate(change, slug):
    if not isinstance(change, dict): raise ValueError('Change annotation must be an object')
    if change.get('client', slug) != slug: raise ValueError('Change belongs to a different client')
    if not (change.get('content_id') or change.get('url')): raise ValueError('Stable content_id or URL required')
    for key in ('published_at','change_type','hypothesis','success_metric','baseline_period'):
        if not change.get(key): raise ValueError(f'Missing {key}')
    published = day(change['published_at'])
    baseline = change['baseline_period']
    if not baseline.get('timezone'): raise ValueError('Baseline timezone required')
    from zoneinfo import ZoneInfo
    ZoneInfo(baseline['timezone'])
    if not day(baseline['from']) <= day(baseline['to']) < published:
        raise ValueError('Baseline must precede publication and have valid bounds')
    metric = change['success_metric']
    if not isinstance(metric, (str, dict)) or (isinstance(metric,dict) and not metric.get('metric')):
        raise ValueError('success_metric must name a metric')
    if change.get('url'):
        host = urlparse(load_config(slug).get('client',{}).get('website','')).hostname
        u = urlparse(change['url'])
        if u.scheme not in ('https','http') or not host or u.hostname != host:
            raise ValueError('Change URL must belong to configured client website')
    for source in change.get('sources',[]):
        if not source.get('url') or not source.get('review_due'): raise ValueError('Source review needs URL and review_due')
        day(source['review_due'])
    for update in change.get('product_updates',[]):
        if not update.get('evidence'): raise ValueError('Product update needs evidence')
        day(update['date'])
    return change


def annotate(slug, filename):
    source = client_path(slug, filename)
    raw = read_json(source)
    if raw is None: raise ValueError('Changes file is missing')
    if isinstance(raw,dict) and raw.get('client',slug)!=slug: raise ValueError('Changes file belongs to another client')
    changes = raw.get('changes',[]) if isinstance(raw,dict) else raw
    if not isinstance(changes,list): raise ValueError('Changes must be a list')
    for c in changes: validate(c,slug)
    results=[]
    for change in changes:
        ident=hashlib.sha256(json.dumps(change,sort_keys=True).encode()).hexdigest()[:24]
        path=client_dir(slug)/'knowledge/outcomes/annotations'/f'{ident}.json'
        record=read_json(path)
        if not record:
            record={'schema_version':1,'id':ident,'client':slug,'recorded_at':now(),
                    'provenance':source.relative_to(client_dir(slug)).as_posix(),**change}
            write_json(path,record); store.save('change',slug,ident,record)
        results.append(record)
    return results


def matches_url(row, url, website):
    dimensions=row.get('dimension',{})
    value=dimensions.get('page') or dimensions.get('landing_page') or dimensions.get('url')
    if not value or not url: return False
    a,b=urlparse(urljoin(website,value)),urlparse(url)
    return a.hostname==b.hostname and (a.path.rstrip('/') or '/')==(b.path.rstrip('/') or '/') and a.query==b.query


def observations(change, snapshots, start, end, website):
    metric=change['success_metric']
    metric={'metric':metric} if isinstance(metric,str) else metric
    timezone=metric.get('timezone',change['baseline_period']['timezone'])
    found={}
    # Latest snapshot wins for the same source/date/dimension; don't count overlapping imports twice.
    for snapshot in sorted(snapshots,key=lambda x:x.get('collected_at','')):
        for row in snapshot.get('observations',[]):
            if (row.get('metric')==metric['metric'] and (not metric.get('source') or row.get('source')==metric['source'])
                    and row.get('timezone')==timezone and start <= row.get('date','') <= end
                    and matches_url(row,change.get('url',''),website)):
                key=(row['source'],row['date'],json.dumps(row.get('dimension',{}),sort_keys=True))
                found[key]=row
    return list(found.values())


def review_queue(slug, as_of):
    date=day(as_of)
    root=client_dir(slug)
    changes=[read_json(p) for p in sorted((root/'knowledge/outcomes/annotations').glob('*.json'))]
    snapshots=store.records('analytics',slug)
    website=load_config(slug).get('client',{}).get('website','')
    audit=sorted(p for p in (root/'knowledge/audit').glob('*-technical.json') if p.name[:10]<=date.isoformat())
    findings=read_json(audit[-1],{}).get('findings',[]) if audit else []
    reviews=[]
    for change in changes:
        validate(change,slug)
        for offset in (28,56,90):
            due=day(change['published_at'])+dt.timedelta(days=offset)
            if due>date: continue
            baseline=change['baseline_period']
            start=day(change['published_at']).isoformat(); end=(due-dt.timedelta(days=1)).isoformat()
            current=observations(change,snapshots,start,end,website)
            previous=observations(change,snapshots,baseline['from'],baseline['to'],website)
            triggers=[]
            for source in change.get('sources',[]):
                if day(source['review_due'])<=date:
                    triggers.append({'reason':'source-review-due','evidence':source})
            for update in change.get('product_updates',[]):
                if day(change['published_at'])<=day(update['date'])<=date:
                    triggers.append({'reason':'product-fact-update','evidence':update})
            for finding in findings:
                if finding.get('status')=='open' and (finding.get('severity')=='critical' or finding.get('code')=='broken_internal_link'):
                    if finding.get('url','').split('#')[0]==change.get('url'):
                        triggers.append({'reason':'unresolved-audit-finding','evidence':finding})
            reviews.append({'change_id':change['id'],'content_id':change.get('content_id'),'url':change.get('url'),
                            'milestone_days':offset,'due_date':due.isoformat(),'status':'review_due',
                            'hypothesis':change['hypothesis'],'success_metric':change['success_metric'],
                            'baseline_period':baseline,'observation_period':{'from':start,'to':end,'timezone':baseline['timezone']},
                            'baseline_observations':previous,'current_observations':current,'refresh_triggers':triggers,
                            'measurement_status':'observations_available' if current and previous else 'insufficient_data',
                            'interpretation':'Observational review only. No automated causal gain or decline claim; coverage, seasonality and comparison-group suitability require review.',
                            'comparison_group':change.get('comparison_group')})
    report={'schema_version':1,'client':slug,'as_of':date.isoformat(),'reviews':reviews,
            'pending_future_milestones':sum(day(c['published_at'])+dt.timedelta(days=o)>date for c in changes for o in (28,56,90))}
    write_json(root/'knowledge/outcomes/reviews'/f'{date.isoformat()}.json',report)
    store.save('outcome-review',slug,date.isoformat(),report)
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('client'); ap.add_argument('--changes')
    ap.add_argument('--review-as-of',required=True); a=ap.parse_args()
    try:
        day(a.review_as_of)
        if a.changes: annotate(a.client,a.changes)
        print(json.dumps(review_queue(a.client,a.review_as_of),indent=2))
    except (ValueError,OSError,KeyError) as e: ap.exit(1,str(e)+'\n')
