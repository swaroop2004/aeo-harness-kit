import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'infra/scripts'))
import common
import publication as p


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        clients = pathlib.Path(self.temp.name)
        self.root = clients / 'demo'
        self.folder = self.root / 'output/content/final/example'
        self.folder.mkdir(parents=True)
        (self.root/'knowledge').mkdir()
        self.version = 'a'*64
        self.doc = {'content_id':'abc', 'meta':{'slug':'example','title':'Example','url':'https://example.com/example','meta_description':'Description'},
                    'body_markdown':'Approved body', 'short_answer':'Approved answer', 'schema_jsonld':{'@type':'Article'},'images':[{'file':'images/x.png'}],
                    'artifact_hash':self.version,'qa':{},'stage':'final'}
        self.put('content.json', self.doc)
        self.put('cms-document.json', {'_type':'article', 'title':'Example', 'slug':{'current':'example'}, 'body':[{'_type':'block','children':[]}], 'extra':'retained'})
        common.write_json(self.root/'knowledge/config.json',{'client':{'website':'https://example.com'}})
        self.patchers = [patch.object(common,'CLIENTS',clients), patch.object(p,'approved',return_value=self.version),
                         patch.object(p,'save'),patch.object(p,'event')]
        for patcher in self.patchers: patcher.start(); self.addCleanup(patcher.stop)

    def put(self,name,value): common.write_json(self.folder/name,value)

    def stage_local(self):
        record = p.prepare('demo',self.folder,'sanity')
        p.approve_mapping('demo',self.folder,'Editor',self.version,record['payload_hash'])
        return record, common.read_json(self.folder/'publication-payload.json')

    def test_export_preserves_approved_fields(self):
        p.prepare('demo',self.folder)
        payload = common.read_json(self.folder/'publication-payload.json')
        for key in ('meta','body_markdown','short_answer','schema_jsonld','images'):
            self.assertEqual(payload[key],self.doc[key])

    def test_mapping_review_and_no_overwrite(self):
        record = p.prepare('demo',self.folder,'sanity')
        with self.assertRaises(ValueError): p.remote('demo',self.folder,apply=True)
        p.approve_mapping('demo',self.folder,'Editor',self.version,record['payload_hash'])
        with patch.object(p,'sanity_query',return_value={'title':'Changed in Studio'}), patch.object(p,'sanity_request') as req:
            with self.assertRaises(ValueError): p.remote('demo',self.folder,apply=True)
            req.assert_not_called()

    def test_create_only_stage_idempotent(self):
        record,payload = self.stage_local()
        with patch.object(p,'sanity_query',return_value=None), patch.object(p,'sanity_request',return_value={'transactionId':'tx'}) as req:
            p.remote('demo',self.folder,apply=True)
            self.assertEqual(req.call_args.args[2]['mutations'],[{'create':payload}])
        with patch.object(p,'sanity_query',return_value={**payload,'_rev':'r1'}), patch.object(p,'sanity_request') as req:
            p.remote('demo',self.folder,apply=True)
            req.assert_not_called()

    def test_publish_revision_guard_rollback_and_replay(self):
        record,payload = self.stage_local()
        record['remote_staged_at']='2026-11-10'; self.put('publication.json',record)
        draft = {**payload,'_rev':'d1'}
        previous = {'_id':payload['_id'].removeprefix('drafts.'),'_rev':'p1','title':'Prior article','body':['retain rollback']}
        def request(slug, route, value):
            self.assertEqual(common.read_json(self.folder/'publication-rollback.json')['previous_document'],previous)
            mutations = value['mutations']
            self.assertEqual(mutations[0]['patch']['ifRevisionID'],'d1')
            self.assertEqual(mutations[1]['patch']['ifRevisionID'],'p1')
            self.assertFalse(any('delete' in m or 'createOrReplace' in m for m in mutations))
            return {'transactionId':'published'}
        with patch.object(p,'sanity_query',side_effect=[draft,previous]), patch.object(p,'sanity_request') as req:
            with self.assertRaises(ValueError):
                p.remote('demo',self.folder,True,True,'Editor',self.version,record['payload_hash'])
            req.assert_not_called()
        with patch.object(p,'sanity_query',side_effect=[draft,previous]), patch.object(p,'sanity_request',side_effect=request):
            result = p.remote('demo',self.folder,True,True,'Editor',self.version,record['payload_hash'],'p1')
            self.assertEqual(result['status'],'published')
        self.assertEqual(p.prepare('demo',self.folder,'sanity')['status'],'published')
        with self.assertRaises(ValueError):
            p.remote('demo',self.folder,True,True,'Editor',self.version,record['payload_hash'],'p1')

    def test_tampered_payload_rejected(self):
        record,payload = self.stage_local()
        self.put('publication-payload.json',{**payload,'title':'Unapproved'})
        with self.assertRaises(ValueError): p.remote('demo',self.folder,apply=True)

    def test_live_check_is_partial(self):
        record = p.prepare('demo',self.folder)
        record['status']='published'; self.put('publication.json',record)
        observed = {'status':200,'noindex':False,'title':'Example','meta_description':'Description','_text':'Approved answer'}
        with patch('crawl_site.parse',return_value=observed):
            result = p.verify('demo',self.folder)
            self.assertEqual(result['status'],'verified_partial')
            self.assertFalse(result['verification']['complete'])
            self.assertIn('images',result['verification']['manual_checks_required'])


if __name__ == '__main__': unittest.main()
