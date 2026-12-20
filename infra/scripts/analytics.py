"""Import analytics exports or explicitly collect GSC/GA4; retain immutable raw evidence.

Examples:
  analytics.py acme --import clients/acme/input/export.csv --source google-ai --from 2026-11-01 --to 2026-11-07 --timezone America/Los_Angeles
  analytics.py acme --collect gsc --from 2026-11-01 --to 2026-11-07 --timezone America/Los_Angeles

CSV/JSON rows need a date and numeric metric columns, or normalized metric/value/dimension
fields. GSC query JSON needs dimensions (including date); GA4 API JSON carries headers.
Google-AI and Bing-AI are export imports only. Missing values remain null, never zero.
"""
import argparse, csv, datetime as dt, hashlib, io, json, math, pathlib, re, time
from urllib.parse import quote, urlparse
from zoneinfo import ZoneInfo
from common import client_dir, client_path, load_config, now, read_json, write_json, load_env, today
from contracts import require_valid
import store

SOURCES = ('gsc', 'ga4', 'google-ai', 'bing-ai', 'crm')
AI_HOSTS = ('chatgpt.com', 'chat.openai.com', 'perplexity.ai', 'gemini.google.com', 'claude.ai', 'copilot.microsoft.com',
            'copilot.com', 'chat.deepseek.com', 'meta.ai', 'grok.com', 'you.com', 'kagi.com', 'phind.com')
METRICS = {
    'gsc': {'clicks', 'impressions', 'ctr', 'position'},
    'ga4': {'sessions', 'engaged_sessions', 'users', 'active_users', 'total_users', 'key_events', 'conversions', 'total_revenue'},
    'google-ai': {'impressions'},
    'bing-ai': {'citations', 'total_citations', 'average_cited_pages'},
    'crm': {'leads', 'qualified_leads', 'pipeline', 'revenue', 'conversions'},
}
ALIASES = {'engagedSessions':'engaged_sessions', 'activeUsers':'active_users', 'totalUsers':'total_users',
           'keyEvents':'key_events', 'totalRevenue':'total_revenue', 'Average position':'position',
           'Average cited pages':'average_cited_pages', 'Total citations':'total_citations',
           'sessionSource':'session_source', 'landingPagePlusQueryString':'landing_page'}


def ai_referral(source):
    host = urlparse(source if '://' in source else 'https://' + source).hostname or ''
    host = host.lower().removeprefix('www.')
    return next((d for d in AI_HOSTS if host == d or host.endswith('.' + d)), None)


def date_value(value):
    value = str(value)
    if re.fullmatch(r'\d{8}', value):
        value = f'{value[:4]}-{value[4:6]}-{value[6:]}'
    return dt.date.fromisoformat(value).isoformat()


def period(start, end, timezone):
    start, end = date_value(start), date_value(end)
    if start > end:
        raise ValueError('Period start must not follow end')
    ZoneInfo(timezone)
    return {'from': start, 'to': end, 'timezone': timezone}


def number(value):
    if value is None or str(value).strip().lower() in ('', '-', '~', 'n/a', 'null', 'unavailable'):
        return None
    raw = str(value).strip().replace(',', '')
    n = float(raw[:-1]) / 100 if raw.endswith('%') else float(raw)
    if not math.isfinite(n):
        raise ValueError('Metric values must be finite')
    return n


def field(name):
    return ALIASES.get(name, re.sub(r'[^a-z0-9]+', '_', name.strip().lower()).strip('_'))


def export_rows(raw, suffix):
    if suffix.lower() == '.csv':
        return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
    data = json.loads(raw.decode('utf-8-sig'))
    if isinstance(data, list):
        return data
    if 'dimensionHeaders' in data:  # GA4 Data API export
        dims = [h['name'] for h in data['dimensionHeaders']]
        mets = [h['name'] for h in data.get('metricHeaders', [])]
        return [{**dict(zip(dims, [v['value'] for v in row.get('dimensionValues', [])])),
                 **dict(zip(mets, [v['value'] for v in row.get('metricValues', [])]))} for row in data.get('rows', [])]
    rows = data.get('rows', data.get('observations', []))
    if rows and 'keys' in rows[0]:  # GSC export with explicit grouping metadata
        dims = data.get('dimensions')
        if not dims or 'date' not in dims:
            raise ValueError('GSC API exports require dimensions metadata including date')
        return [{**dict(zip(dims, r['keys'])), **{k:v for k,v in r.items() if k != 'keys'}} for r in rows]
    return rows


def normalize(rows, source, selected_period, provenance):
    observations, outside = [], 0
    for raw in rows:
        if not isinstance(raw, dict):
            raise ValueError('Each analytics row must be an object')
        row = {field(k):v for k,v in raw.items()}
        if not row.get('date'):
            raise ValueError('Each row needs a date; undated aggregates cannot be assigned to a day')
        day = date_value(row['date'])
        if not selected_period['from'] <= day <= selected_period['to']:
            outside += 1; continue
        if 'metric' in row:
            values = [(field(row['metric']), row.get('value'))]
            dimensions = row.get('dimension', {})
            if isinstance(dimensions, str): dimensions = json.loads(dimensions or '{}')
        else:
            values = [(k,v) for k,v in row.items() if k in METRICS[source]]
            dimensions = {k:v for k,v in row.items() if k not in METRICS[source] and k not in ('date', 'status', 'timezone', 'provenance', 'source')}
        if not values:
            raise ValueError(f'No recognized {source} metrics in row')
        if not isinstance(dimensions, dict): raise ValueError('dimension must be an object')
        if row.get('source', source) != source or row.get('timezone', selected_period['timezone']) != selected_period['timezone']:
            raise ValueError('Row source/timezone conflicts with import settings')
        for metric, value in values:
            if metric not in METRICS[source]: raise ValueError(f'Unsupported {source} metric: {metric}')
            value = number(value)
            status = row.get('status') or ('unavailable' if value is None else 'observed')
            if status == 'unavailable': value = None
            if value is None: status = 'unavailable'
            observation = {'source':source, 'date':day, 'metric':metric, 'value':value,
                           'dimension':dimensions, 'timezone':selected_period['timezone'],
                           'provenance':provenance, 'status':status}
            require_valid('metric', observation)
            observations.append(observation)
    # Exact duplicate export rows are safe to deduplicate; never sum aggregate and page rows.
    seen, unique = set(), []
    for row in observations:
        key = json.dumps(row, sort_keys=True)
        if key not in seen: seen.add(key); unique.append(row)
    return unique, outside


def snapshot(slug, source, raw, suffix, start, end, timezone, provenance, completeness='export-coverage-unverified'):
    if source not in SOURCES: raise ValueError('Unsupported analytics source')
    selected = period(start, end, timezone)
    sha = hashlib.sha256(raw).hexdigest()
    settings = json.dumps({'source':source, 'period':selected, 'parser_version':1}, sort_keys=True)
    ident = hashlib.sha256((sha + settings).encode()).hexdigest()[:24]
    base = client_path(slug, client_dir(slug) / 'knowledge/analytics' / source / ident, 'knowledge')
    existing = read_json(base / 'snapshot.json')
    if existing:
        if hashlib.sha256((base / ('raw' + suffix)).read_bytes()).hexdigest() != sha:
            raise ValueError('Existing raw snapshot integrity check failed')
        return existing
    observations, outside = normalize(export_rows(raw, suffix), source, selected, f'{provenance} [sha256:{sha}]')
    days = sorted({r['date'] for r in observations})
    expected = (dt.date.fromisoformat(end) - dt.date.fromisoformat(start)).days + 1
    result = {'schema_version':1, 'id':ident, 'client':slug, 'source':source, 'period':selected, 'collected_at':now(),
              'raw_sha256':sha, 'raw_file':'raw'+suffix, 'provenance':provenance,
              'status':'available' if observations else 'empty', 'coverage':{'status':completeness, 'observed_days':len(days),
              'expected_days':expected, 'outside_period_rows':outside, 'latest_observed_date':days[-1] if days else None},
              'observations':observations}
    result['coverage']['latest_observed_lag_days'] = ((dt.datetime.now(dt.timezone.utc).date() - dt.date.fromisoformat(days[-1])).days if days else None)
    result['limitations'] = ['Export/API coverage is not proof of complete traffic; never sum totals and dimension breakdowns together.']
    if source == 'google-ai':
        result['limitations'].append('Google exports may serialize unavailable markers as zero; confirm ambiguous exported zeros against the source UI.')
    base.mkdir(parents=True, exist_ok=True)
    raw_file = base / ('raw' + suffix)
    with raw_file.open('xb') as f: f.write(raw)
    write_json(base / 'snapshot.json', result)
    store.save('analytics', slug, ident, result)
    return result


def import_export(slug, source, filename, start, end, timezone):
    p = client_path(slug, pathlib.Path(filename))
    if p.suffix.lower() not in ('.csv', '.json'): raise ValueError('Use CSV or JSON export')
    return snapshot(slug, source, p.read_bytes(), p.suffix.lower(), start, end, timezone,
                    p.relative_to(client_dir(slug)).as_posix())


def request_json(session, url, payload):
    for attempt in range(4):
        response = session.post(url, json=payload, timeout=60)
        if response.status_code not in (429, 500, 502, 503, 504):
            response.raise_for_status(); return response.json()
        if attempt < 3: time.sleep(min(2 ** attempt, 8))
    raise RuntimeError(f'Analytics API unavailable (HTTP {response.status_code}); retry later')


def collect(slug, source, start, end, timezone, max_pages=100):
    selected = period(start, end, timezone)
    if source not in ('gsc', 'ga4'): raise ValueError('This source supports export import only')
    config = load_config(slug).get('integrations', {})
    prop = str(config.get('gsc_property' if source == 'gsc' else 'ga4_property', ''))
    if not prop: raise ValueError(f'{source} property not configured')
    if source == 'gsc' and timezone != 'America/Los_Angeles':
        raise ValueError('GSC dates are Pacific Time; use --timezone America/Los_Angeles')
    load_env()  # GOOGLE_APPLICATION_CREDENTIALS may live in .env
    import google.auth
    from google.auth.transport.requests import AuthorizedSession
    scopes = ['https://www.googleapis.com/auth/webmasters.readonly' if source == 'gsc' else 'https://www.googleapis.com/auth/analytics.readonly']
    credentials, _ = google.auth.default(scopes=scopes)
    session = AuthorizedSession(credentials)
    collected, responses, complete = [], [], False
    for page in range(max_pages):
        if source == 'gsc':
            url = 'https://www.googleapis.com/webmasters/v3/sites/' + quote(prop, safe='') + '/searchAnalytics/query'
            dims = ['date', 'query', 'page']
            response = request_json(session, url, {'startDate':start, 'endDate':end, 'dimensions':dims,
                                    'rowLimit':25000, 'startRow':page*25000, 'dataState':'final'})
            responses.append(response)
            rows = response.get('rows', [])
            collected.extend({**dict(zip(dims, r['keys'])), **{k:v for k,v in r.items() if k != 'keys'}} for r in rows)
            if len(rows) < 25000: complete = True; break
        else:
            if not re.fullmatch(r'(?:properties/)?\d+', prop): raise ValueError('Invalid GA4 property ID')
            prop = prop.removeprefix('properties/')
            url = f'https://analyticsdata.googleapis.com/v1beta/properties/{prop}:runReport'
            response = request_json(session, url, {'dateRanges':[{'startDate':start, 'endDate':end}],
                        'dimensions':[{'name':n} for n in ('date','landingPagePlusQueryString','sessionSource')],
                        'metrics':[{'name':n} for n in ('sessions','engagedSessions','keyEvents','totalRevenue')],
                        'limit':'10000', 'offset':str(page*10000)})
            responses.append(response)
            reported_tz = response.get('metadata', {}).get('timeZone')
            if reported_tz and reported_tz != timezone: raise ValueError(f'GA4 property timezone is {reported_tz}; use that timezone')
            collected.extend(export_rows(json.dumps(response).encode(), '.json'))
            if (page+1)*10000 >= response.get('rowCount', 0): complete = True; break
    if not complete: raise RuntimeError('Pagination safety limit reached; narrow the period instead of saving partial totals')
    raw = json.dumps({'rows':collected, 'request_period':selected, 'api_responses':responses}, sort_keys=True).encode()
    return snapshot(slug, source, raw, '.json', start, end, timezone, f'{source} read-only API; property={prop}',
                    'api-pagination-complete; platform omissions/thresholding still apply')


def write_query_page(slug, result):
    """Derive keyword-research/gsc-query-page-<to>.json ([{query, page, clicks, impressions, position}]) from a GSC snapshot,
    so /plan-content, /refreshes and cannibalization.py read the same numbers as /report. Clicks and impressions are summed
    over the period's days for each query+page pair (one pair counted once per day); position is impression-weighted."""
    pairs = {}
    for row in result.get('observations', []):
        dim = row.get('dimension', {})
        if not dim.get('query') or not dim.get('page') or row.get('value') is None: continue
        key = (dim['query'], dim['page'])
        agg = pairs.setdefault(key, {'clicks': 0, 'impressions': 0, 'pos_x_impr': 0.0, 'pos_rows': []})
        if row['metric'] in ('clicks', 'impressions'): agg[row['metric']] += row['value']
        elif row['metric'] == 'position': agg['pos_rows'].append((row['date'], row['value']))
    impressions_by_day = {}
    for row in result.get('observations', []):
        dim = row.get('dimension', {})
        if row.get('metric') == 'impressions' and dim.get('query') and dim.get('page') and row.get('value') is not None:
            impressions_by_day[(dim['query'], dim['page'], row['date'])] = row['value']
    out = []
    for (query, page), agg in pairs.items():
        weights = [(impressions_by_day.get((query, page, d), 0), v) for d, v in agg['pos_rows']]
        total = sum(w for w, _ in weights)
        position = round(sum(w * v for w, v in weights) / total, 1) if total else None
        out.append({'query': query, 'page': page, 'clicks': agg['clicks'], 'impressions': agg['impressions'], 'position': position})
    out.sort(key=lambda r: (-r['impressions'], r['query']))
    end = result.get('period', {}).get('to') or today()
    target = client_dir(slug) / 'knowledge' / 'keyword-research' / f'gsc-query-page-{end}.json'
    write_json(target, out)
    return target


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('client'); action = ap.add_mutually_exclusive_group(required=True)
    action.add_argument('--import', dest='filename'); action.add_argument('--collect', choices=('gsc','ga4'))
    ap.add_argument('--source', choices=SOURCES); ap.add_argument('--from', dest='start', required=True)
    ap.add_argument('--to', dest='end', required=True); ap.add_argument('--timezone', required=True)
    ap.add_argument('--write-query-page', action='store_true', help='with --collect gsc: also write keyword-research/gsc-query-page-<to>.json')
    a = ap.parse_args()
    try:
        if a.filename and not a.source: raise ValueError('--source required for import')
        result = (import_export(a.client, a.source, a.filename, a.start, a.end, a.timezone) if a.filename
                  else collect(a.client, a.collect, a.start, a.end, a.timezone))
        if a.write_query_page and a.collect == 'gsc':
            result['query_page_file'] = str(write_query_page(a.client, result))
        print(json.dumps({k:v for k,v in result.items() if k != 'observations'}, indent=2))
    except Exception as e: ap.exit(1, f'Analytics operation failed: {type(e).__name__}: {e}\n')
