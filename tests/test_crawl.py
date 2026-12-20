import pathlib, sys, unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'infra/scripts'))
from crawl_site import FetchResult, normalize_url, public_url, parse, page_file, merge_inventory, CrawlPolicy
from technical_audit import audit_inventory


class CrawlTests(unittest.TestCase):
    def test_url_normalization_and_credentials(self):
        self.assertEqual(normalize_url('HTTPS://EXAMPLE.COM:443/a?q=1#x'), 'https://example.com/a?q=1')
        for u in ('file:///etc/passwd','http://u:p@example.com/', 'https://example.com:8000/'):
            with self.assertRaises(ValueError): normalize_url(u)

    @patch('crawl_site.socket.getaddrinfo', return_value=[(2,1,6,'',('127.0.0.1',0))])
    def test_private_and_cross_host_blocked(self, _):
        with self.assertRaises(ValueError): public_url('https://example.com/', 'example.com')
        with self.assertRaises(ValueError): public_url('https://evil.com/', 'example.com')

    def test_collision_free_snapshot_names(self):
        self.assertNotEqual(page_file('https://example.com/a-b'),page_file('https://example.com/a/b'))
        self.assertNotEqual(page_file('https://example.com/a?q=1'),page_file('https://example.com/a?q=2'))

    def test_headers_canonical_hreflang_and_raw_status(self):
        body=b'<html lang="en"><title>Title</title><link rel="canonical" href="/a"><link rel="alternate" hreflang="fr" href="/fr/a"><h1>A</h1><script type="application/ld+json">{bad}</script><a href="/b">B</a></html>'
        result=FetchResult(200,'https://example.com/a','text/html',body,{'headers':{'x-robots-tag':'noindex'},'redirect_chain':[]})
        with patch('crawl_site.fetch',return_value=result):
            p=parse('https://example.com/a','','example.com')
        self.assertTrue(p['noindex']); self.assertEqual(p['canonical'],'https://example.com/a')
        self.assertEqual(p['hreflang'],[{'lang':'fr','href':'https://example.com/fr/a'}])
        self.assertEqual(p['h1_count'],1); self.assertTrue(p['schema_errors'])
        self.assertEqual(parse(p['url'],'','example.com',{'url':p['url'],'html':'<h1>Test</h1>'})['status'],'unmeasured')
        rendered=parse(p['url'],'','example.com',{'url':p['url'],'html':'<h1>Missing</h1>','status':404})
        self.assertEqual(rendered['status'],404)

    def test_partial_crawl_preserves_history_and_only_confirmed_removals(self):
        previous=[{'url':'https://example.com/a','hash':'a','file':'old.md'}, {'url':'https://example.com/b','hash':'b'}, {'url':'https://example.com/c','hash':'c'}]
        fetched=[{'url':'https://example.com/a','hash':'changed','status':200,'_text':'ok'}, {'url':'https://example.com/b','status':404}]
        pages,diff=merge_inventory(previous,fetched,{'complete':False})
        self.assertEqual(diff['removed'],['https://example.com/b'])
        self.assertEqual(diff['not_observed'],['https://example.com/c'])
        self.assertTrue(next(p for p in pages if p['url'].endswith('/c'))['stale'])
        self.assertEqual(diff['updated'],['https://example.com/a'])

    def test_robots_failure_fails_closed(self):
        p=CrawlPolicy('https://example.com')
        with patch.object(p,'_request',side_effect=TimeoutError): p.load_robots()
        self.assertEqual(p.robots_state,'unavailable')
        self.assertFalse(p.robot.can_fetch('AEOHarnessBot','https://example.com/a'))

    def test_robots_disallow(self):
        p=CrawlPolicy('https://example.com')
        with patch.object(p,'_request',return_value=FetchResult(200,'https://example.com/robots.txt','text/plain',b'User-agent: *\nDisallow: /private')):
            p.load_robots()
        self.assertFalse(p.robot.can_fetch('AEOHarnessBot','https://example.com/private'))
        self.assertTrue(p.robot.can_fetch('AEOHarnessBot','https://example.com/public'))

    def test_audit_tracks_resolution_only_when_rechecked(self):
        p={'url':'https://example.com/a','title':'','h1':'A','canonical':'https://example.com/a','meta_description':'description'}
        first=audit_inventory({'pages':[p],'coverage':{'complete':True}},at='2026-01-01')
        second=audit_inventory({'pages':[{**p,'title':'Fixed'}],'coverage':{'complete':True}},first,at='2026-01-02')
        f=next(x for x in second['findings'] if x['code']=='missing_title')
        self.assertEqual(f['change'],'fixed'); self.assertEqual(f['first_seen'],'2026-01-01')
        third=audit_inventory({'pages':[{**p,'stale':True}],'coverage':{'complete':False}},first,at='2026-01-03')
        f=next(x for x in third['findings'] if x['code']=='missing_title')
        self.assertEqual(f['change'],'not_rechecked'); self.assertEqual(f['status'],'open')

    def test_broken_links_and_depth(self):
        pages=[]
        paths=['/','/a','/b','/c','/d']
        for i,path in enumerate(paths):
            pages.append({'url':'https://example.com'+path,'title':path,'h1':path,'canonical':'https://example.com'+path,
                          'meta_description':path,'internal_links':([paths[i+1]] if i+1<len(paths) else ['/missing'])})
        inv={'pages':pages,'observations':pages+[{'url':'https://example.com/missing','status':404}],'coverage':{'complete':True}}
        audit=audit_inventory(inv)
        self.assertEqual(audit['link_depth']['/d'],4)
        self.assertTrue(any(f['code']=='broken_internal_link' for f in audit['findings']))
        self.assertTrue(any(f['code']=='deep_page' for f in audit['findings']))


if __name__=='__main__': unittest.main()
