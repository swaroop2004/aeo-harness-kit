"""Regression checks for versioned editorial gates and client-bound transitions."""
import copy, io, json, pathlib, runpy, shutil, subprocess, sys, tempfile, unittest
from contextlib import ExitStack, redirect_stdout
from unittest.mock import patch

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'infra/scripts'))
import common, contracts, quality, workflow, content_lint


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.client = self.root / 'clients/example'
        self.folder = self.client / 'output/content/draft/2026-11-10_sample'
        self.folder.mkdir(parents=True)
        self.stack = ExitStack(); self.addCleanup(self.stack.close)
        for module, name, value in ((common,'ROOT',self.root),(common,'CLIENTS',self.root/'clients'),
                                    (common,'TEMPLATES',self.root/'infra/templates'),(quality,'ROOT',self.root),
                                    (contracts,'ROOT',self.root)):
            self.stack.enter_context(patch.object(module,name,value))
        self.write('infra/schemas/content.schema.json', (REPO/'infra/schemas/content.schema.json').read_text(encoding='utf-8'))
        self.write('infra/templates/rules.default.json', '{}')
        for name in ('quality.py','content_lint.py','prose_check.py','quote_check.py','trace_figures.py','assemble_content.py','contracts.py','common.py'):
            self.write('infra/scripts/'+name,'# fixture '+name)
        self.write('infra/references/writing-rules.md','# Writing rules')
        self.write('.claude/skills/generate-content/references/quality-rubric.md','# Rubric')
        self.write('clients/example/knowledge/config.json',json.dumps({'client':{'website':'https://example.com'}}))
        self.write('clients/example/knowledge/rules.json','{}')
        self.write('clients/example/knowledge/site-inventory.json',json.dumps({'pages':[{'url':'https://example.com/known','status':200}]}))
        self.write('clients/example/knowledge/site/pages/home.md','Company evidence')
        self.write('clients/example/knowledge/client-feedback/proof.txt','The measured result was 50%.')
        (self.folder/'content.md').write_text('---\ntitle: Sample\nslug: sample\ncontent_type: blog\n---\n# Sample\n\nThe measured result was 50%.\n',encoding='utf-8')
        self.research = {'fact_ledger':[{'claim':'The measured result was 50%.','status':'verified','own_data':True,
            'evidence':[{'file':'knowledge/client-feedback/proof.txt','excerpt':'The measured result was 50%.',
                         'origin':'company-record-1','retrieved_at':'2026-11-10'}],
            'review':{'reviewer':'Editor','decision':'supported'}}],
            'editor_pass':{'reviewer':'Editor','decision':'pass'},
            'quality_rubric':{'score':85,'dimensions':{key:8.5 for key in quality.RUBRIC_WEIGHTS}}}
        common.write_json(self.folder/'research.json',self.research)
        (self.folder/'sources').mkdir(); (self.folder/'sources/source.txt').write_text('The measured result was 50%.',encoding='utf-8')
        self.doc = {'schema_version':2,'client':'example','content_id':'stable-sample-id',
                    'artifact_hash':quality.artifact_hash(self.folder,'example'),
                    'meta':{'title':'Sample','slug':'sample','content_type':'blog'},
                    'body_markdown':'# Sample\n\nThe measured result was 50%.',
                    'qa':{gate:{'pass':True} for gate in (*quality.REQUIRED_GATES,'contract')},
                    'stage':'draft','folder':'clients/example/output/content/draft/2026-11-10_sample'}
        self.seal()

    def write(self, name, text):
        p = self.root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(text,encoding='utf-8'); return p

    def seal(self):
        self.doc['artifact_hash']=quality.artifact_hash(self.folder,'example')
        self.doc['document_hash']=quality.document_hash(self.doc)
        common.write_json(self.folder/'content.json',self.doc)

    def test_ready_artifact_and_move_preserve_version_identity(self):
        self.assertTrue(quality.readiness(self.folder,'example')['pass'])
        before = self.doc['artifact_hash']
        workflow.move('example',self.folder.name,'draft','review')
        reviewed=self.folder.parent.parent/'review'/self.folder.name
        self.assertEqual(quality.artifact_hash(reviewed,'example'),before)
        workflow.move('example',self.folder.name,'review','final','Human Editor',before)
        final=self.folder.parent.parent/'final'/self.folder.name
        self.assertTrue(quality.readiness(final,'example')['pass'])
        self.assertEqual(common.read_json(final/'review.json')['reviewer'],'Human Editor')

    def test_all_relevant_evidence_and_policies_invalidate_hash(self):
        paths=['clients/example/knowledge/site-inventory.json','clients/example/knowledge/site/pages/home.md',
               'clients/example/knowledge/client-feedback/proof.txt','clients/example/knowledge/rules.json',
               'infra/schemas/content.schema.json','infra/scripts/contracts.py','infra/scripts/common.py',
               'infra/references/writing-rules.md','.claude/skills/generate-content/references/quality-rubric.md']
        baseline=quality.artifact_hash(self.folder,'example')
        for name in paths:
            with self.subTest(dependency=name):
                p=self.root/name; original=p.read_bytes(); p.write_bytes(original+b'\nchanged')
                try: self.assertNotEqual(quality.artifact_hash(self.folder,'example'),baseline)
                finally: p.write_bytes(original)

    def test_source_and_content_edits_make_checks_stale(self):
        for p in (self.folder/'sources/source.txt',self.folder/'content.md'):
            with self.subTest(path=str(p)):
                original=p.read_bytes(); p.write_bytes(original+b'\nChanged')
                try: self.assertFalse(quality.readiness(self.folder,'example')['pass'])
                finally: p.write_bytes(original)

    def test_cached_assembled_content_and_qa_tampering_rejected(self):
        for key,value in [('body_markdown','Changed assembled body'),('meta',{'title':'Tampered'}),('qa',{'lint':{'pass':True}})]:
            with self.subTest(field=key):
                doc=copy.deepcopy(self.doc); doc[key]=value
                common.write_json(self.folder/'content.json',doc)
                self.assertFalse(quality.readiness(self.folder,'example')['pass'])
        self.seal()

    def test_contract_gate_client_and_raw_body_consistency(self):
        for mutation in ('contract','client','body'):
            with self.subTest(mutation=mutation):
                original=copy.deepcopy(self.doc)
                if mutation=='contract': self.doc['qa'].pop('contract',None)
                elif mutation=='client': self.doc['client']='different'
                else: self.doc['body_markdown']='Tampered but resealed'
                self.seal()
                self.assertFalse(quality.readiness(self.folder,'example')['pass'])
                self.doc=original
        self.seal()

    def test_failed_mandatory_gates_block_transitions(self):
        for gate in quality.REQUIRED_GATES:
            with self.subTest(gate=gate):
                self.doc['qa'][gate]['pass']=False; self.seal()
                with self.assertRaises(ValueError): workflow.move('example',self.folder.name,'draft','review')
                self.doc['qa'][gate]['pass']=True
        self.seal()

    def test_named_reviewer_and_exact_hash_required_for_final(self):
        workflow.move('example',self.folder.name,'draft','review')
        for reviewer,digest in [('',self.doc['artifact_hash']),('Editor','stale')]:
            with self.subTest(reviewer=reviewer,digest=digest):
                with self.assertRaises(ValueError):
                    workflow.move('example',self.folder.name,'review','final',reviewer,digest)

    def test_traversal_and_client_mismatch_rejected(self):
        for folder in ('..','../other','a/b','a\\b','.'):
            with self.subTest(folder=folder):
                with self.assertRaises(ValueError): workflow.move('example',folder,'draft','review')
        with self.assertRaises(ValueError): common.client_dir('../example')
        with self.assertRaises(ValueError): quality.artifact_hash(self.root/'outside','example')

    def test_symlink_escape_rejected(self):
        outside=self.root/'outside'; outside.mkdir()
        link=self.folder.parent/'linked'
        try: link.symlink_to(outside,target_is_directory=True)
        except OSError: self.skipTest('Symlink creation requires Windows developer mode or elevated privileges')
        with self.assertRaises(ValueError): workflow.move('example','linked','draft','review')

    def test_claims_require_saved_support_independence_and_review(self):
        self.assertTrue(quality.evidence_check(self.research,self.folder,'example')['pass'])
        self.assertFalse(quality.evidence_check({'fact_ledger':[]},self.folder,'example')['pass'])
        unsupported=copy.deepcopy(self.research); unsupported['fact_ledger'][0]['evidence'][0]['excerpt']='Not present'
        self.assertFalse(quality.evidence_check(unsupported,self.folder,'example')['pass'])
        external=copy.deepcopy(self.research); c=external['fact_ledger'][0]; c['own_data']=False
        c['evidence'][0]['url']='https://source.example/report'; c['evidence']*=2
        self.assertFalse(quality.evidence_check(external,self.folder,'example')['pass'])
        unreviewed=copy.deepcopy(self.research); unreviewed['fact_ledger'][0].pop('review')
        self.assertFalse(quality.evidence_check(unreviewed,self.folder,'example')['pass'])

    def test_derived_claim_requires_inputs_formula_units_and_files(self):
        derived=copy.deepcopy(self.research); claim=derived['fact_ledger'][0]; claim['derived']=True
        self.assertFalse(quality.evidence_check(derived,self.folder,'example')['pass'])
        self.write('clients/example/output/content/draft/2026-11-10_sample/data/calc.py','print(50)')
        self.write('clients/example/output/content/draft/2026-11-10_sample/data/result.txt','50%')
        claim['derivation']={'inputs':[100,50],'formula':'50 / 100 * 100','units':'percent',
                            'script':'output/content/draft/2026-11-10_sample/data/calc.py',
                            'output':'output/content/draft/2026-11-10_sample/data/result.txt'}
        self.assertTrue(quality.evidence_check(derived,self.folder,'example')['pass'])

    def test_editorial_rubric_bounds_and_shapes(self):
        self.assertTrue(quality.editorial_check(self.research)['pass'])
        bad_values=[{'score':101,'dimensions':{'x':8}}, {'score':85,'dimensions':{'x':11}},
                    {'score':85,'dimensions':{'x':True}}, {'score':85,'dimensions':['x']},
                    {'score':True,'dimensions':{'x':8}}, {'score':85,'dimensions':{}}]
        for rubric in bad_values:
            with self.subTest(rubric=rubric):
                r=copy.deepcopy(self.research); r['quality_rubric']=rubric
                self.assertFalse(quality.editorial_check(r)['pass'])

    def test_assembler_traces_saved_derived_output(self):
        data=self.folder/'data'; data.mkdir(); (data/'result.txt').write_text('50%',encoding='utf-8')
        calls=[]
        def fake_run(argv,**kwargs):
            calls.append(argv)
            return subprocess.CompletedProcess(argv,0,stdout='PASS',stderr='')
        argv=['assemble_content.py',str(self.folder),'--client','example']
        with patch.object(sys,'argv',argv), patch.object(content_lint,'lint',return_value={'pass':True,'fails':[]}), patch('subprocess.run',side_effect=fake_run), redirect_stdout(io.StringIO()):
            try: runpy.run_path(str(REPO/'infra/scripts/assemble_content.py'),run_name='__main__')
            except SystemExit: pass
        trace=next(args for args in calls if 'trace_figures.py' in args[1])
        self.assertIn(str(data/'result.txt'),trace)


if __name__=='__main__': unittest.main()
