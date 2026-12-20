#!/usr/bin/env python3
"""Crawl a client's website (sitemaps first, link-following fallback) and keep knowledge/ up to date.
Usage: crawl_site.py <slug> [--max 500] [--workers 8] [--url https://site] [--render auto|always|never] [--no-text] [--dry-run]
(--render auto re-reads pages with <150 words of text in a real browser, for JavaScript-rendered sites)
Writes:
  knowledge/site-inventory.json      every page: url, path, section, content_type, title, meta, h1, headings, author,
                                     published, modified, word_count, schema types, internal links, text hash
  knowledge/site/pages/<path>.md     cleaned page text with front matter (what /plan-content and writers read)
  knowledge/site/sync-<date>.json    diff vs the previous inventory: new / updated / removed
  knowledge/config.json              website.sitemaps, website.sections (auto-detected), website.last_synced
Standard library only."""
import argparse, concurrent.futures as cf, gzip, hashlib, html, json, re, subprocess, sys, urllib.parse, urllib.request
import urllib.error, urllib.robotparser, ipaddress, socket, threading, time, collections
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from common import ROOT, client_dir, read_json, write_json, today, now, append_changelog

UA = "Mozilla/5.0 (compatible; AEOHarnessBot/1.0; SEO content research)"  # local 2026-10-30: honest UA (not every crawl is for the site owner)
MAX_BODY = 12 * 1024 * 1024
_POLICIES = {}
_POLICY_LOCK = threading.RLock()


def normalize_url(url):
    p = urllib.parse.urlsplit(url)
    if p.scheme.lower() not in ('http', 'https') or not p.hostname or p.username or p.password:
        raise ValueError('Only public HTTP(S) URLs without credentials may be crawled')
    if p.port not in (None, 80, 443):
        raise ValueError('Only standard HTTP(S) ports may be crawled')
    host = p.hostname.lower().encode('idna').decode('ascii')
    netloc = host if p.port in (None, 80 if p.scheme.lower() == 'http' else 443) else f'{host}:{p.port}'
    return urllib.parse.urlunsplit((p.scheme.lower(), netloc, p.path or '/', p.query, ''))


def public_url(url, host):
    url = normalize_url(url)
    name = urllib.parse.urlsplit(url).hostname
    if name.removeprefix('www.') != host.removeprefix('www.'):
        raise ValueError('Cross-host crawl/redirect blocked')
    addresses = socket.getaddrinfo(name, None, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError('Private or non-public network target blocked')
    return url


class FetchResult(tuple):
    def __new__(cls, status, url, ctype, data, evidence=None):
        obj = super().__new__(cls, (status, url, ctype, data))
        obj.evidence = evidence or {}
        return obj


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class CrawlPolicy:
    """Per-host robots and throttling shared by worker threads. No proxy bypass."""
    def __init__(self, site, delay=0.25):
        self.host = urllib.parse.urlsplit(site).hostname.removeprefix('www.')
        self.origin = urllib.parse.urlunsplit((*urllib.parse.urlsplit(site)[:2], '', '', ''))
        self.delay, self.last = delay, 0
        self.pause_until = 0.0  # local 2026-10-30: one 429/5xx with Retry-After pauses every worker on this host, not just one
        self.lock = threading.RLock()
        self.robot = None
        self.robots_state = 'not_fetched'
        self.robot_text = ''
        self.opener = urllib.request.build_opener(NoRedirect())

    def _request(self, url, timeout=20):
        chain = []
        for hop in range(7):
            url = public_url(url, self.host)
            if self.robot is not None and urllib.parse.urlsplit(url).path != '/robots.txt' and not self.robot.can_fetch('AEOHarnessBot', url):
                raise ValueError('Redirect target blocked by robots.txt')
            with self.lock:
                time.sleep(max(0, self.delay - (time.monotonic() - self.last), self.pause_until - time.monotonic()))
                self.last = time.monotonic()
            request = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'})
            response = None
            for attempt in range(3):
                try:
                    response = self.opener.open(request, timeout=timeout)
                except urllib.error.HTTPError as e:
                    response = e
                except (urllib.error.URLError, TimeoutError):
                    if attempt == 2: raise
                    time.sleep(0.5 * 2 ** attempt)
                    continue
                if response.code in (429, 500, 502, 503, 504) and attempt < 2:
                    # local 2026-10-30 (Shopify rate-limited 115 of 149 pages): honour Retry-After up to 60 s, shared by the host
                    ra = (response.headers.get('Retry-After', '') if response.headers else '').strip()
                    wait = min(60, int(ra)) if ra.isdigit() else 0.5 * 2 ** attempt
                    with self.lock:
                        self.pause_until = max(self.pause_until, time.monotonic() + wait)
                    response.close(); time.sleep(wait); continue
                break
            with response as r:
                headers = {k.lower(): v for k, v in r.headers.items()}
                if r.code in (301, 302, 303, 307, 308):
                    target = urllib.parse.urljoin(url, headers.get('location', ''))
                    chain.append({'url': url, 'status': r.code, 'location': target})
                    if not headers.get('location') or hop == 6:
                        raise ValueError('Invalid redirect or redirect hop limit exceeded')
                    url = target; continue
                data = r.read(MAX_BODY + 1)
                if len(data) > MAX_BODY:
                    raise ValueError('Response exceeds crawler size limit')
                if headers.get('content-encoding') == 'gzip' or url.endswith('.gz'):
                    import io
                    with gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
                        data = gz.read(MAX_BODY + 1)
                    if len(data) > MAX_BODY: raise ValueError('Decompressed response exceeds size limit')
                return FetchResult(r.code, url, headers.get('content-type', ''), data,
                                   {'headers': headers, 'redirect_chain': chain, 'fetched_at': now()})
        raise ValueError('Redirect hop limit exceeded')

    def load_robots(self):
        with self.lock:
            if self.robot is not None: return
            self.robot = urllib.robotparser.RobotFileParser()
            try:
                status, _, _, data = self._request(self.origin + '/robots.txt')
                if status == 200:
                    self.robot_text = data.decode('utf-8', 'replace')
                    self.robot.parse(self.robot_text.splitlines())
                    self.robots_state = 'loaded'
                    delay = self.robot.crawl_delay('AEOHarnessBot') or self.robot.crawl_delay('*')
                    if delay is not None: self.delay = max(self.delay, float(delay))
                elif status in (404, 410):
                    self.robot.parse([]); self.robots_state = 'absent'
                else:
                    self.robot.parse(['User-agent: *', 'Disallow: /'])
                    self.robots_state = f'unavailable_http_{status}'
            except Exception:
                self.robot.parse(['User-agent: *', 'Disallow: /'])
                self.robots_state = 'unavailable'

    def fetch(self, url, timeout=20):
        self.load_robots()
        url = public_url(url, self.host)
        if not self.robot.can_fetch('AEOHarnessBot', url):
            raise ValueError('Crawl blocked by robots.txt or robots availability policy')
        result = self._request(url, timeout)
        result.evidence['robots_state'] = self.robots_state
        return result


def policy_for(url):
    u = urllib.parse.urlsplit(normalize_url(url))
    key = u.hostname.removeprefix('www.')
    with _POLICY_LOCK:
        if key not in _POLICIES: _POLICIES[key] = CrawlPolicy(f'{u.scheme}://{u.netloc}')
        return _POLICIES[key]
TYPE_HINTS = [  # (path regex, content type)
    (r"/(blog|blogs|news|articles?|insights|posts?)(/|$)", "blog"),
    (r"/(guides?|learn|academy|resources/guides)(/|$)", "guide"),
    (r"(/vs/|-vs-|/compare|/comparison|/alternatives?)", "comparison"),
    (r"/(reports?|research|state-of|benchmarks?|whitepapers?)(/|$)", "report"),
    (r"/(glossary|dictionary|what-is|definitions?)(/|$)", "glossary"),
    (r"/(how-to|tutorials?|docs?)(/|$)", "how-to"),
    (r"/(case-studies|customers|stories|success)(/|$)", "case-study"),
    (r"/(solutions?|use-cases?|industries|features?|products?|platform)(/|$)", "landing"),
    (r"/(pricing|about|contact|careers|legal|privacy|terms)(/|$)", "company"),
]


def fetch(url, timeout=20):
    return policy_for(url).fetch(url, timeout)


def sitemap_urls(site):
    seeds, found, seen = [], [], set()
    try:
        policy = policy_for(site)
        policy.load_robots()
        seeds += re.findall(r"(?im)^\s*sitemap:\s*(\S+)", policy.robot_text)
    except Exception:
        pass
    seeds += [site + "/sitemap.xml", site + "/sitemap_index.xml"]
    queue, used = list(dict.fromkeys(seeds)), []
    while queue and len(seen) < 200:
        sm = queue.pop(0)
        if urllib.parse.urlsplit(sm).hostname not in (urllib.parse.urlsplit(site).hostname,
                'www.' + urllib.parse.urlsplit(site).hostname.removeprefix('www.'),
                urllib.parse.urlsplit(site).hostname.removeprefix('www.')):
            continue
        if sm in seen:
            continue
        seen.add(sm)
        try:
            status, _, _, data = fetch(sm)
            if status != 200: continue
            root = ET.fromstring(data)
        except Exception:
            continue
        used.append(sm)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        for loc in root.findall(".//s:sitemap/s:loc", ns):
            queue.append(loc.text.strip())
        for u in root.findall(".//s:url", ns):
            loc = u.find("s:loc", ns)
            lm = u.find("s:lastmod", ns)
            if loc is not None and loc.text:
                found.append((loc.text.strip(), (lm.text.strip() if lm is not None and lm.text else "")))
    return used, found


class Page(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "form", "iframe", "template", "button"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta, self.links, self.headings, self.jsonld = {}, [], [], []
        self.hreflang, self.schema_errors = [], []
        self.title, self.canonical, self.lang = "", "", ""
        self.stack, self.skip, self.in_main, self.svg = [], 0, 0, 0
        self.text_all, self.text_main = [], []
        self._cur_h, self._buf_ld, self._in_title, self._in_ld = None, [], False, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang", "")
        if tag == "meta":
            k = a.get("name") or a.get("property") or a.get("itemprop")
            if k and a.get("content"):
                self.meta[k.lower()] = a["content"]
        elif tag == "link" and "canonical" in (a.get("rel") or ""):
            self.canonical = a.get("href", "")
        elif tag == 'link' and a.get('hreflang') and a.get('href'):
            self.hreflang.append({'lang': a['hreflang'], 'href': a['href']})
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "title" and not self.svg and not self.title:  # icon <svg><title> labels are not the page title (local 2026-10-30)
            self._in_title = True
        if tag == "svg":
            self.svg += 1
        elif tag == "script" and "ld+json" in (a.get("type") or ""):
            self._in_ld, self._buf_ld = True, []
        if tag in self.SKIP:
            self.skip += 1
        if tag in ("main", "article"):
            self.in_main += 1
        if tag in ("h1", "h2", "h3"):
            self._cur_h = [tag, []]
        if tag in ("p", "li", "h1", "h2", "h3", "h4", "tr", "br", "div", "section"):
            self._emit("\n")
        if tag in ("h1", "h2", "h3", "h4"):
            self._emit("#" * int(tag[1]) + " ")
        if tag == "li":
            self._emit("- ")

    def handle_endtag(self, tag):
        if tag == "svg" and self.svg:
            self.svg -= 1
        if tag == "title":
            self._in_title = False
        if tag == "script" and self._in_ld:
            self._in_ld = False
            try:
                self.jsonld.append(json.loads("".join(self._buf_ld)))
            except Exception as e:
                self.schema_errors.append(str(e))
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        if tag in ("main", "article") and self.in_main:
            self.in_main -= 1
        if self._cur_h and tag == self._cur_h[0]:
            self.headings.append((tag, " ".join("".join(self._cur_h[1]).split())))
            self._cur_h = None
        if tag in ("p", "li", "h1", "h2", "h3", "h4", "tr"):
            self._emit("\n")

    def _emit(self, s):
        if self.skip:
            return
        self.text_all.append(s)
        if self.in_main:
            self.text_main.append(s)

    def handle_data(self, d):
        if self._in_title:
            self.title += d
        if self._in_ld:
            self._buf_ld.append(d)
            return
        if self._cur_h is not None:
            self._cur_h[1].append(d)
        self._emit(d)


def walk_ld(obj, out):
    if isinstance(obj, list):
        for x in obj:
            walk_ld(x, out)
    elif isinstance(obj, dict):
        out.append(obj)
        for k in ("@graph", "mainEntity", "itemListElement"):
            if k in obj:
                walk_ld(obj[k], out)


def clean_text(chunks):
    t = html.unescape("".join(chunks))
    lines = [" ".join(l.split()) for l in t.splitlines()]
    out, blank = [], False
    for l in lines:
        if not l or l in ("#", "##", "###", "-"):
            if not blank:
                out.append("")
            blank = True
            continue
        out.append(l); blank = False
    return "\n".join(out).strip()


def classify(path):
    for rx, t in TYPE_HINTS:
        if re.search(rx, path, re.I):
            return t
    return "page" if path not in ("", "/") else "home"


def parse(url, lastmod, site_host, rendered=None):
    evidence = {}
    if rendered is not None:
        status, final, ctype, data = rendered.get('status'), rendered["url"], "text/html", rendered["html"].encode("utf-8")
        if status is None:
            return {'url': url, 'status': 'unmeasured', 'error': 'Renderer did not report HTTP status'}
        evidence = {'headers': rendered.get('headers', {}), 'rendered': True, 'fetched_at': rendered.get('fetched_at', now())}
    else:
        try:
            response = fetch(url)
            status, final, ctype, data = response
            evidence = getattr(response, 'evidence', {})
        except Exception as e:
            return {"url": url, "status": getattr(e, "code", 0) or "error", "error": str(e)[:160]}
    if "html" not in ctype:
        return {"url": final, 'requested_url': url, "status": status, "skipped": ctype, **evidence}
    p = Page()
    try:
        p.feed(data.decode("utf-8", "replace"))
    except Exception:
        pass
    lds = []
    for j in p.jsonld:
        walk_ld(j, lds)
    types = sorted({t for d in lds for t in ([d.get("@type")] if isinstance(d.get("@type"), str) else d.get("@type") or [])})
    def ld(key):
        for d in lds:
            v = d.get(key)
            if v:
                if isinstance(v, dict):
                    return v.get("name", "")
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    return ", ".join(x.get("name", "") for x in v)
                return v if isinstance(v, str) else str(v)
        return ""
    t_main, t_all = clean_text(p.text_main), clean_text(p.text_all)
    text = t_main if len(t_main.split()) >= 0.6 * len(t_all.split()) else t_all  # hero/intro often sits outside <main>
    path = urllib.parse.urlparse(final).path or "/"
    internal = set()
    for h in p.links:
        u = urllib.parse.urljoin(final, h.split("#")[0])
        pu = urllib.parse.urlparse(u)
        if (pu.hostname or '').removeprefix('www.') == site_host and pu.scheme in ('http', 'https'):
            internal.add((pu.path.rstrip("/") or "/") + ('?' + pu.query if pu.query else ''))
    robots = p.meta.get("robots", "") + ',' + evidence.get('headers', {}).get('x-robots-tag', '')
    return {
        "url": final, 'requested_url': url, "path": path, "status": status, **evidence,
        "section": "/" + path.strip("/").split("/")[0] if path.strip("/") else "/",
        "content_type": classify(path), "title": " ".join(p.title.split()), "meta_description": p.meta.get("description", ""),
        "h1": next((h for t, h in p.headings if t == "h1"), ""), "headings": [f"{t}: {h}" for t, h in p.headings if h][:60],
        "author": ld("author") or p.meta.get("author", "") or p.meta.get("article:author", ""),
        "published": ld("datePublished") or p.meta.get("article:published_time", ""),
        "modified": ld("dateModified") or p.meta.get("article:modified_time", "") or lastmod,
        "sitemap_lastmod": lastmod, "canonical": urllib.parse.urljoin(final, p.canonical) if p.canonical else '',
        'robots': robots, "noindex": "noindex" in robots.lower(), "lang": p.lang,
        'hreflang': [{'lang': x['lang'], 'href': urllib.parse.urljoin(final, x['href'])} for x in p.hreflang],
        'schema_errors': p.schema_errors,
        'h1_count': sum(1 for tag, _ in p.headings if tag == 'h1'),
        "schema_types": types, "word_count": len(text.split()), "internal_links": sorted(internal)[:300],
        "hash": hashlib.sha256(text.encode()).hexdigest()[:16], "_text": text,
    }


def link_crawl(site, host, limit):
    seen, queue, out = set(), [site + "/"], []
    while queue and len(out) < limit:
        u = queue.pop(0)
        if u in seen:
            continue
        seen.add(u)
        r = parse(u, "", host)
        if r.get("status") != 200 or "_text" not in r:
            continue
        out.append(r)
        for path in r["internal_links"]:
            nu = site + path
            if nu not in seen and not re.search(r"\.(pdf|jpg|png|zip|svg|webp|gif|mp4)$", path, re.I):
                queue.append(nu)
    return out


def page_file(url):
    path = urllib.parse.urlsplit(url).path if '://' in url else url
    name = re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-") or "home"
    return name[:95] + '-' + hashlib.sha256(url.encode()).hexdigest()[:12] + ".md"


def merge_inventory(previous, fetched, coverage):
    """A capped/failed crawl must never erase previously known pages."""
    cur = {p['url']: {**p, 'stale': False} for p in fetched if p.get('status') == 200 and '_text' in p}
    confirmed_removed = {p.get('requested_url', p['url']) for p in fetched if p.get('status') in (404, 410)}
    confirmed_removed |= {p['url'] for p in fetched if p.get('status') in (404, 410)}
    prev = {p['url']: p for p in previous}
    unseen = set(prev) - set(cur) - confirmed_removed
    for url in unseen:
        cur[url] = {**prev[url], 'stale': True}
    diff = {'date': now(), 'new': sorted(set(cur) - set(prev)),
            'removed': sorted(set(prev) & confirmed_removed), 'not_observed': sorted(unseen),
            'updated': sorted(u for u in set(cur) & set(prev) if not cur[u].get('stale') and cur[u].get('hash') != prev[u].get('hash')),
            'coverage': coverage,
            'errors': [{'url': p['url'], 'status': p.get('status'), 'error': p.get('error', '')}
                       for p in fetched if p.get('status') != 200 and not p.get('skipped')]}
    return list(cur.values()), diff


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--max", type=int, default=500)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--url", default="")
    ap.add_argument("--no-text", action="store_true")
    ap.add_argument("--render", choices=["auto", "always", "never"], default="auto")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--all-locales", action="store_true", help="also crawl locale copies like /en-us/<path> when <path> exists")
    a = ap.parse_args()
    if a.max < 1 or not 1 <= a.workers <= 32: ap.error('--max must be positive; --workers must be 1..32')
    d = client_dir(a.slug)
    cfg = read_json(d / "knowledge" / "config.json", {})
    site = (a.url or cfg.get("client", {}).get("website", "")).rstrip("/")
    if not site:
        sys.exit("No website in config.json (client.website) and no --url given.")
    site = normalize_url(site).rstrip('/')
    site_parts = urllib.parse.urlsplit(site)
    if site_parts.path not in ('', '/') or site_parts.query:
        ap.error('The crawl target must be a website origin, not a page URL')
    host = urllib.parse.urlparse(site).hostname.removeprefix('www.')
    public_url(site, host)
    used, urls = sitemap_urls(site)
    urls = [(normalize_url(u), lm) for u, lm in dict(urls).items() if (urllib.parse.urlparse(u).hostname or '').removeprefix('www.') == host]
    # Shopify Markets etc. publish every page again under /en-us/, /en-ae/...; those copies can triple a crawl.
    # Skip a locale-prefixed URL when the same path exists without the prefix (default; --all-locales keeps them).
    LOC = re.compile(r"^/[a-z]{2}(?:-[a-z]{2})?(?=/)", re.I)
    base_paths = {urllib.parse.urlparse(u).path.rstrip("/") for u, _ in urls if not LOC.match(urllib.parse.urlparse(u).path)}
    def locale_copy(path):
        path = path.split("?", 1)[0]
        return (not a.all_locales) and bool(LOC.match(path)) and (LOC.sub("", path, 1).rstrip("/") in base_paths)
    before = len(urls)
    urls = [(u, lm) for u, lm in urls if not locale_copy(urllib.parse.urlparse(u).path)]
    if before != len(urls):
        print(f"skipping {before - len(urls)} locale copies (use --all-locales to include)", flush=True)
    sitemap_count = len(urls)
    if not urls:
        print("no sitemap found; following links from the homepage")
    # sitemap URLs first, then pages only reachable by links (sites often leave whole sections out of the sitemap)
    in_sitemap = {u for u, _ in urls}
    queue = [(site + "/", "")] + urls
    seen, pages = set(), []
    skip = re.compile(r"\.(pdf|jpe?g|png|gif|svg|webp|zip|mp4|xml|txt|css|js|ico)$|^/(cdn-cgi|api|_next|wp-json|wp-admin)/", re.I)
    with cf.ThreadPoolExecutor(a.workers) as ex:
        while queue and len(pages) < a.max:
            batch = []
            while queue and len(batch) < a.workers * 4 and len(pages) + len(batch) < a.max:
                u, lm = queue.pop(0)
                key = u.rstrip("/")
                if key not in seen:
                    seen.add(key); batch.append((u, lm))
            for r in ex.map(lambda x: parse(x[0], x[1], host), batch):
                pages.append(r)
                r["in_sitemap"] = r.get("url", "").rstrip("/") in {x.rstrip("/") for x in in_sitemap}
                for path in r.get("internal_links", []):
                    if not skip.search(path) and (site + path).rstrip("/") not in seen and not locale_copy(path):
                        queue.append((site + path, ""))
                if len(pages) % 25 == 0:
                    print(f"  crawled {len(pages)} pages ({sum(1 for p in pages if p.get('status') != 200)} not 200)", flush=True)
    # JavaScript-rendered sites: re-read thin pages in a real browser (auto) or every page (always)
    thin = [p for p in pages if p.get("status") == 200 and "_text" in p and (a.render == "always" or (a.render == "auto" and p["word_count"] < 150))]
    if thin:
        print(f"rendering {len(thin)} thin/JS pages in a browser")
        got = {}
        try:
            r = subprocess.run(["node", str(ROOT / "infra" / "scripts" / "fetch_rendered.mjs")], input=json.dumps([p["url"] for p in thin]),
                               capture_output=True, text=True, encoding="utf-8", timeout=60 * 30)
            got = json.loads(r.stdout or "{}") if r.returncode == 0 else {}
            if r.returncode != 0:
                print("  browser render failed:", (r.stderr or "")[-300:])
        except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError) as e:
            print('  browser render unavailable; keeping raw observations:', str(e)[:160])
        for p in thin:
            if p["url"] in got and got[p["url"]].get("html"):
                new = parse(p["url"], p.get("sitemap_lastmod", ""), host, rendered=got[p["url"]])
                p['render_observation'] = {k:v for k,v in got[p['url']].items() if k != 'html'}
                if new.get('status') == 200 and new.get("word_count", 0) > p["word_count"]:
                    new['raw_evidence'] = {k: v for k, v in p.items() if k not in ('_text', 'raw_evidence')}
                    new["in_sitemap"], new["rendered"] = p.get("in_sitemap"), True
                    pages[pages.index(p)] = new
                    for path in new.get("internal_links", []):  # links only visible after rendering
                        if not skip.search(path) and (site + path).rstrip("/") not in seen and len(pages) < a.max:
                            seen.add((site + path).rstrip("/"))
                            extra = parse(site + path, "", host)
                            extra["in_sitemap"] = False
                            pages.append(extra)
            else:
                p['render_error'] = got.get(p['url'], {}).get('error', 'Renderer unavailable')
    by_url = {}
    for p in pages:  # redirects can land two queue entries on the same final URL
        by_url.setdefault(p.get("url", "").rstrip("/"), p)
    pages = list(by_url.values())
    ok = [p for p in pages if p.get("status") == 200 and "_text" in p]
    errors = [p for p in pages if p.get("status") != 200 and not p.get("skipped")]

    inv_path = d / "knowledge" / "site-inventory.json"
    coverage = {'attempted': len(pages), 'fetched': len(ok), 'errors': len(errors), 'sitemap_urls': sitemap_count,
                'render_attempted':len(thin), 'render_failed':sum(bool(p.get('render_error')) for p in pages),
                'limit': a.max, 'limited': bool(queue) or sitemap_count > a.max,
                'robots_state': policy_for(site).robots_state, 'complete': not queue and not errors,
                'render_complete':not any(p.get('render_error') for p in pages)}
    ok, diff = merge_inventory(read_json(inv_path, {}).get('pages', []), pages, coverage)

    sections = {}
    for p in ok:
        s = sections.setdefault(p["section"], {"path": p["section"], "count": 0, "types": {}, "sample_titles": []})
        s["count"] += 1
        s["types"][p["content_type"]] = s["types"].get(p["content_type"], 0) + 1
        if len(s["sample_titles"]) < 8 and p["h1"]:
            s["sample_titles"].append(p["h1"])
    sec_list = sorted(({"name": k.strip("/") or "home", "path": k, "content_type": max(v["types"], key=v["types"].get),
                        "count": v["count"], "topics": v["sample_titles"]} for k, v in sections.items()), key=lambda x: -x["count"])
    summary = (f"sync {site}: {len(ok)} pages ({len(diff['new'])} new, {len(diff['updated'])} updated, "
               f"{len(diff['removed'])} removed, {len(diff['not_observed'])} kept from the last crawl, {len(errors)} errors)")
    if a.dry_run:
        print(summary); print(json.dumps(sec_list[:10], indent=1)); return

    if not a.no_text:
        pdir = d / "knowledge" / "site" / "pages"
        pdir.mkdir(parents=True, exist_ok=True)
        live = set()
        for p in ok:
            if p.get('stale') or '_text' not in p: continue
            fn = page_file(p["url"]); live.add(fn)
            fm = "\n".join(f"{k}: {json.dumps(p[k], ensure_ascii=False)}" for k in
                           ("url", "title", "content_type", "author", "published", "modified", "word_count"))
            (pdir / fn).write_text(f"---\n{fm}\n---\n\n{p['_text']}\n", encoding="utf-8")
    for p in ok:
        if not p.get('stale') and not a.no_text:
            p["file"] = "site/pages/" + page_file(p["url"])
        p.pop("_text", None)
    write_json(inv_path, {"schema_version": 2, "site": site, "crawled": now(), "sitemaps": used, "count": len(ok), 'coverage': coverage,
                          'observations': [{k:v for k,v in p.items() if k != '_text'} for p in pages], "sections": sec_list,
                          "pages": sorted(ok, key=lambda x: x["path"])})
    write_json(d / "knowledge" / "site" / f"sync-{today()}.json", diff)
    w = cfg.setdefault("website", {})
    w["sitemaps"], w["last_synced"] = used, now()
    known = {s.get("path"): s for s in w.get("sections", []) if s.get("path")}
    for s in sec_list:  # keep hand-written notes on known sections, refresh counts and topics
        known[s["path"]] = {**known.get(s["path"], {}), **{k: s[k] for k in ("path", "count", "topics")},
                            "content_type": known.get(s["path"], {}).get("content_type") or s["content_type"],
                            "name": known.get(s["path"], {}).get("name") or s["name"]}
    w["sections"] = sorted(known.values(), key=lambda x: -x.get("count", 0))
    write_json(d / "knowledge" / "config.json", cfg)
    append_changelog(a.slug, summary)
    print(summary)
    for k in ("new", "updated", "removed"):
        for u in diff[k][:15]:
            print(f"  {k:<8} {u}")


if __name__ == "__main__":
    main()
