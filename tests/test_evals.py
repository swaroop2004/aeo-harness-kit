import json, pathlib, sys, tempfile, unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'infra/scripts'))
import common
from eval_common import cohort, deduplicate, digest, domain_matches
from eval_score import score
from eval_kpis import kpis


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.client = self.root / 'clients/acme'
        (self.client / 'knowledge').mkdir(parents=True)
        (self.client / 'output/evals').mkdir(parents=True)
        (self.client / 'knowledge/config.json').write_text(json.dumps({
            'client': {'name': 'Acme', 'website': 'https://acme.test'},
            'brand': {'aliases': ['Acme'], 'domains': ['acme.test']},
            'competitors': [{'name': 'Other', 'domain': 'other.test'}]}), encoding='utf-8')
        self.patch = patch.object(common, 'CLIENTS', self.root/'clients'); self.patch.start()

    def tearDown(self):
        self.patch.stop(); self.tmp.cleanup()

    def row(self, **kwargs):
        return dict({'engine': 'sample', 'prompt_id': 'p01', 'prompt': 'Which platform?', 'attempt': 1,
                     'cohort': 'category', 'intent': 'commercial', 'ok': True, 'answer': 'Acme and Other.',
                     'citations': ['https://acme.test/docs', 'https://notother.test/'],
                     'prompt_hash': digest('Which platform?'), 'surface_hash': 'surface1'}, **kwargs)

    def run_dir(self, name, rows):
        d = self.client/'output/evals'/name; d.mkdir()
        (d/'answers.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows), encoding='utf-8')
        return d

    def test_domain_boundaries(self):
        self.assertTrue(domain_matches('https://docs.other.test/x', 'other.test'))
        self.assertFalse(domain_matches('notother.test', 'other.test'))
        self.assertFalse(domain_matches('other.test.evil.test', 'other.test'))
        self.assertFalse(domain_matches('x', ''))

    def test_retry_removed_attempts_preserved(self):
        rows = [self.row(ok=False, error='blocked'), self.row(), self.row(attempt=2, answer='Other.')]
        card = score('acme', self.run_dir('2026-01-01', rows))
        self.assertEqual(card['totals']['answers'], 2)
        self.assertEqual(card['coverage']['retry_rows_removed'], 1)
        self.assertEqual(card['totals']['mention_rate'], .5)
        self.assertFalse(card['per_answer'][0]['competitors_cited'])

    def test_failed_retry_does_not_erase_success(self):
        self.assertTrue(deduplicate([self.row(), self.row(ok=False)])[0]['ok'])

    def test_changed_prompt_not_retry(self):
        a, b = self.row(), self.row(prompt='Changed', prompt_hash=digest('Changed'))
        self.assertEqual(len(deduplicate([a,b])), 2)

    def test_explicit_cohort_independent_of_id(self):
        self.assertEqual(cohort(self.row(prompt_id='b99', cohort='category')), ('category','explicit'))
        self.assertEqual(cohort({'intent':'brand'}), ('brand','legacy_intent'))
        self.assertEqual(cohort({'prompt_id':'c10'}), ('category','legacy_id_prefix'))
        self.assertEqual(cohort({'prompt_id':'p01'}), ('unclassified','missing_metadata'))

    def test_kpis_count_all_attempts_not_labels(self):
        run = self.run_dir('2026-01-01', [self.row(), self.row(attempt=2, citations=[], answer='Acme\n+ 2')])
        result = kpis('acme', run)
        v = result['by_engine']['sample']['category']
        self.assertEqual(v['answers'], 2)
        self.assertEqual(v['mentioned'], 2)
        self.assertEqual(v['cited_own_site'], 1)
        self.assertEqual(v['sources'], 2)
        self.assertNotIn('quoted_own_site', v)

    def test_matching_comparison_only(self):
        score('acme', self.run_dir('2026-01-01', [self.row()]))
        card = score('acme', self.run_dir('2026-01-02', [self.row(answer='Other.'), self.row(attempt=2)]))
        self.assertEqual(card['vs_previous']['matched_answers'], 1)
        self.assertEqual(card['vs_previous']['mention_rate'], -1)

    def test_configuration_change_has_no_delta(self):
        score('acme', self.run_dir('2026-01-01', [self.row()]))
        card = score('acme', self.run_dir('2026-01-02', [self.row(surface_hash='changed')]))
        self.assertFalse(card['vs_previous']['comparable'])
        self.assertIsNone(card['vs_previous']['mention_rate'])

    def test_unknown_region_not_comparable(self):
        score('acme', self.run_dir('2026-01-01', [self.row(comparison_eligible=False)]))
        card = score('acme', self.run_dir('2026-01-02', [self.row(comparison_eligible=False)]))
        self.assertFalse(card['vs_previous']['comparable'])

    def test_failures_are_not_zero_visibility(self):
        card = score('acme', self.run_dir('2026-01-01', [self.row(ok=False, error='login')]))
        self.assertIsNone(card['totals']['mention_rate'])
        self.assertEqual(card['totals']['failed'], 1)
        self.assertIsNone(card['totals']['avg_first_mention_order'])

    def test_client_mismatch_rejected(self):
        outside = self.root/'other'; outside.mkdir()
        with self.assertRaises(ValueError): score('acme', outside)

    def test_changed_text_with_old_hash_is_rejected(self):
        run = self.run_dir('2026-01-01', [self.row(prompt='Edited after collection')])
        with self.assertRaises(ValueError): score('acme', run)

    def test_rescoring_preserves_version_matched_editor_annotations(self):
        run = self.run_dir('2026-01-01', [self.row()])
        card = score('acme', run)
        card['per_answer'][0]['sentiment'] = {'label':'positive', 'reviewer':'Editor'}
        (run/'scorecard.json').write_text(json.dumps(card), encoding='utf-8')
        kpis('acme', run)
        card = json.loads((run/'scorecard.json').read_text(encoding='utf-8'))
        self.assertEqual(card['per_answer'][0]['sentiment']['reviewer'], 'Editor')

    def test_empty_text_is_extraction_failure(self):
        card = score('acme', self.run_dir('2026-01-01', [self.row(answer='')]))
        self.assertEqual(card['totals']['answers'], 0)
        self.assertEqual(card['totals']['failed'], 1)


if __name__ == '__main__': unittest.main()
