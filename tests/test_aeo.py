"""AEO structure: JSON-LD builder, schema gate, FAQ parsing and the question-led lint checks."""
import json, pathlib, sys, tempfile, unittest
from unittest import mock

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'infra' / 'scripts'))
import schema_build, content_lint  # noqa: E402
from quality import schema_check  # noqa: E402

PAGE = """---
title: "What is a currency sink and why do games need one"
meta_description: "A currency sink removes in-game currency from the economy. See how sinks stop inflation and where redemptions fit in free-to-play games."
slug: currency-sink
url: /resources/guides/currency-sink
content_type: glossary
target_keyword: currency sink
search_intent: informational
author: "Ada Lane, Head of Products"
published: 2026-11-01
last_updated: 2026-11-05
---
# What is a currency sink?

> A currency sink is any place where players spend in-game currency so it leaves the economy.

## What does a currency sink do?

A currency sink removes coins from circulation so prices stay stable.

## Why do games need sinks?

It keeps prices stable.

## Overview of the market

Sinks appear in most free-to-play games.

## FAQ

### Is a sink the same as a store?
No. A store is one kind of sink.

### Do sinks hurt retention?
Not when players choose them.

## Sources

1. Example https://example.com
"""


class AeoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        self.client = root / 'clients' / 'example'
        (self.client / 'knowledge').mkdir(parents=True)
        (self.client / 'knowledge' / 'config.json').write_text(json.dumps(
            {'client': {'name': 'Example', 'website': 'https://example.com'}, 'brand': {'same_as': ['https://www.linkedin.com/company/example']}}))
        self.page = self.client / 'output' / 'content' / 'draft' / '2026-11-05_currency-sink'
        self.page.mkdir(parents=True)
        (self.page / 'content.md').write_text(PAGE, encoding='utf-8')
        (self.page / 'research.json').write_text(json.dumps({'short_answer': 'A currency sink is where coins leave the economy.',
                                                              'jtbd_questions': ['Do sinks hurt retention?', 'How do taxes on trades work?']}))
        self.patch = mock.patch.object(schema_build, 'client_dir', lambda slug: self.client)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_faq_questions_do_not_swallow_answers(self):
        from common import front_matter
        pairs = schema_build.faq_pairs(front_matter(PAGE)[1])
        self.assertEqual([q for q, _ in pairs], ['Is a sink the same as a store?', 'Do sinks hurt retention?'])
        self.assertNotIn('## Sources', pairs[-1][1])

    def test_builder_emits_required_types_from_page_facts_only(self):
        schema = schema_build.build(self.page, 'example')
        types = [n['@type'] for n in schema['@graph']]
        for t in ('Organization', 'Person', 'Article', 'BreadcrumbList', 'DefinedTerm', 'FAQPage'):
            self.assertIn(t, types)
        person = next(n for n in schema['@graph'] if n['@type'] == 'Person')
        self.assertEqual((person['name'], person['jobTitle']), ('Ada Lane', 'Head of Products'))
        article = next(n for n in schema['@graph'] if n['@type'] == 'Article')
        self.assertEqual(article['dateModified'], '2026-11-05')
        self.assertNotIn('image', article)  # local image paths are not hosted URLs
        self.assertTrue(schema_check(schema, schema_build.expected_types(self.page, 'example'))['pass'])

    def test_schema_gate_fails_empty_or_incomplete(self):
        self.assertFalse(schema_check({}, ['Article'])['pass'])
        partial = {'@context': 'https://schema.org', '@graph': [{'@type': 'BlogPosting'}]}
        self.assertTrue(schema_check(partial, ['Article'])['pass'])  # subtype satisfies Article
        self.assertFalse(schema_check(partial, ['Article', 'FAQPage'])['pass'])

    def test_lint_flags_non_question_h2_weak_lead_and_uncovered_jtbd(self):
        with mock.patch.object(content_lint, 'load_rules', lambda slug: {**json.loads((REPO / 'infra/templates/rules.default.json').read_text(encoding='utf-8'))}), \
             mock.patch.object(content_lint, 'client_dir', lambda slug: self.client):
            r = content_lint.lint(str(self.page / 'content.md'), 'example')
        msgs = r['fails'] + r['warnings']
        self.assertTrue(any(m.startswith('question H2s 2/3') for m in r['fails']), msgs)
        self.assertTrue(any(m.startswith('section leads') and 'Why do games need sinks?' in m for m in r['fails']), msgs)
        self.assertTrue(any(m.startswith('jtbd coverage') and 'taxes' in m for m in msgs), msgs)
        self.assertFalse(any('Do sinks hurt retention' in m for m in msgs if m.startswith('jtbd')))


if __name__ == '__main__':
    unittest.main()


class FactsTests(unittest.TestCase):
    def setUp(self):
        import facts
        self.facts = facts
        self.tmp = tempfile.TemporaryDirectory()
        self.client = pathlib.Path(self.tmp.name) / 'clients' / 'example'
        (self.client / 'knowledge').mkdir(parents=True)
        (self.client / 'knowledge' / 'facts.json').write_text(json.dumps({'facts': [
            {'id': 'share', 'claim': 'Studio share', 'value': '40% to 70%', 'status': 'public', 'patterns': [r'40% to 70%'], 'stale': [r'\b30% share\b']},
            {'id': 'acme', 'claim': 'Acme example', 'value': 'internal', 'status': 'internal', 'patterns': [r'\bAcme\b'], 'note': 'no permission'},
            {'id': 'partner', 'claim': 'Partnership', 'value': '?', 'status': 'confirm', 'patterns': [r'partnership with Xsolla']}]}))
        self.page = self.client / 'output' / 'content' / 'draft' / '2026-11-05_x'
        self.page.mkdir(parents=True)
        self.patch = mock.patch.object(facts, 'client_dir', lambda slug: self.client)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def write(self, body):
        (self.page / 'content.md').write_text('---\ntitle: "T"\nauthor: "Acme Person"\n---\n' + body, encoding='utf-8')
        return self.page / 'content.md'

    def test_public_fact_passes_and_is_recorded(self):
        r = self.facts.check('example', self.write('Studios keep 40% to 70% of profit.'))
        self.assertTrue(r['pass']); self.assertEqual(r['uses'], ['share'])

    def test_internal_confirm_and_stale_fail_but_byline_is_ignored(self):
        r = self.facts.check('example', self.write('Acme returns ad revenue. We have a partnership with Xsolla. A 30% share.'))
        self.assertFalse(r['pass'])
        self.assertEqual(len(r['failures']), 3, r['failures'])
        clean = self.facts.check('example', self.write('Nothing private here.'))  # author: "Acme Person" is not page text
        self.assertTrue(clean['pass'])

    def test_impact_lists_folders_using_a_fact(self):
        self.write('Studios keep 40% to 70% of profit.')
        fact, rows = self.facts.impact('example', 'share')
        self.assertEqual([r['folder'] for r in rows], ['output/content/draft/2026-11-05_x'])


class DataPathTests(unittest.TestCase):
    def test_query_page_file_sums_days_and_weights_position(self):
        import analytics
        obs = []
        for day, clicks, impr, pos in (('2026-11-01', 2, 10, 4.0), ('2026-11-02', 1, 30, 8.0)):
            dim = {'query': 'in game currency', 'page': 'https://example.com/a'}
            obs += [{'metric': 'clicks', 'value': clicks, 'date': day, 'dimension': dim},
                    {'metric': 'impressions', 'value': impr, 'date': day, 'dimension': dim},
                    {'metric': 'position', 'value': pos, 'date': day, 'dimension': dim}]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            with mock.patch.object(analytics, 'client_dir', lambda slug: root):
                target = analytics.write_query_page('example', {'observations': obs, 'period': {'to': '2026-11-02'}})
            rows = json.loads(target.read_text(encoding='utf-8'))
        self.assertEqual(target.name, 'gsc-query-page-2026-11-02.json')
        self.assertEqual(rows, [{'query': 'in game currency', 'page': 'https://example.com/a', 'clicks': 3, 'impressions': 40, 'position': 7.0}])

    def test_env_loader_keeps_existing_values(self):
        import os, common
        with tempfile.TemporaryDirectory() as tmp:
            env = pathlib.Path(tmp) / '.env'
            env.write_text('# comment\nAEO_TEST_A="one"\nexport AEO_TEST_B=two\nAEO_TEST_C=\n', encoding='utf-8')
            with mock.patch.dict(os.environ, {'AEO_TEST_B': 'kept'}, clear=False):
                loaded = common.load_env(env)
                self.assertEqual((os.environ['AEO_TEST_A'], os.environ['AEO_TEST_B']), ('one', 'kept'))
                self.assertEqual(loaded, ['AEO_TEST_A'])
                os.environ.pop('AEO_TEST_A', None)


class AiAccessTests(unittest.TestCase):
    def test_robots_groups(self):
        from technical_audit import robots_blocks_root as blocks
        self.assertTrue(blocks('User-agent: *\nDisallow: /\n', 'GPTBot'))
        self.assertFalse(blocks('User-agent: GPTBot\nAllow: /\n\nUser-agent: *\nDisallow: /\n', 'GPTBot'))
        self.assertTrue(blocks('User-agent: GPTBot\nUser-agent: CCBot\nDisallow: /\n', 'ccbot'))
        self.assertFalse(blocks('User-agent: *\nDisallow: /api/\n', 'OAI-SearchBot'))

    def test_ai_access_findings(self):
        from technical_audit import ai_access
        files = {'https://example.com/robots.txt': (200, 'User-agent: OAI-SearchBot\nDisallow: /\nUser-agent: GPTBot\nDisallow: /\n'),
                 'https://example.com/llms.txt': (404, '')}
        found, checked = ai_access('https://example.com', [{'url': 'https://example.com/', 'schema_types': ['WebSite']}],
                                   fetch=lambda u: files[u])
        codes = sorted(f[0] for f in found)
        self.assertEqual(codes, ['ai_search_bot_blocked', 'ai_training_bots_blocked', 'llms_txt_missing', 'org_schema_missing', 'robots_no_sitemap'])
        self.assertEqual(next(f for f in found if f[0] == 'ai_search_bot_blocked')[2], 'critical')
        self.assertIn('https://example.com/llms.txt', checked)


class LintSmokeTests(unittest.TestCase):
    def test_good_sample_passes_and_bad_sample_fails(self):
        smoke = REPO / 'infra' / 'templates' / 'smoke'
        self.assertTrue(content_lint.lint(str(smoke / 'good.md'), None)['pass'])
        self.assertFalse(content_lint.lint(str(smoke / 'bad.md'), None)['pass'])


class CompetitorWatchTests(unittest.TestCase):
    def test_diff_new_updated_removed(self):
        from competitor_watch import diff
        prev = {'https://x.com/a': '2026-10-01', 'https://x.com/b': '2026-10-01', 'https://x.com/gone': None}
        cur = {'https://x.com/a': '2026-10-01', 'https://x.com/b': '2026-11-05', 'https://x.com/blog/new': None}
        self.assertEqual(diff(prev, cur), (['https://x.com/blog/new'], ['https://x.com/b'], ['https://x.com/gone']))


class KeyTakeawaysTests(unittest.TestCase):
    def lint(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / 'content.md'
            p.write_text('---\ntitle: "T"\ncontent_type: guide\n---\n' + body, encoding='utf-8')
            rules = json.loads((REPO / 'infra/templates/rules.default.json').read_text(encoding='utf-8'))
            with mock.patch.object(content_lint, 'load_rules', lambda slug: rules):
                r = content_lint.lint(str(p), None)
        return [m for m in r['fails'] if m.startswith('key takeaways')]

    def test_missing_misplaced_and_weak_takeaways_fail(self):
        self.assertTrue(self.lint('# T\n\n> A short answer.\n\n## What is it?\n\nAnswer.\n'))
        late = '# T\n\n> A.\n\n## What is it?\n\nAnswer.\n\n## Key takeaways\n\n- One.\n- Two.\n- Three.\n- Four.\n'
        self.assertTrue(any('place the section' in m for m in self.lint(late)))
        weak = '# T\n\n> A.\n\n## Key takeaways\n\n- It is good.\n- Two.\n- Three.\n- Four.\n\n## What is it?\n\nAnswer.\n'
        self.assertTrue(any('stand alone' in m for m in self.lint(weak)))

    def test_good_takeaways_pass(self):
        good = ('# T\n\n> A.\n\n*By A, B.*\n\n## Key takeaways\n\n- Coins leave the economy.\n- Brands fund rewards.\n'
                '- Studios set coin value.\n- Players redeem earned coins.\n\n## What is it?\n\nAnswer.\n')
        self.assertEqual(self.lint(good), [])


class TraceDateTests(unittest.TestCase):
    def test_dates_are_not_traced_as_figures(self):
        import trace_figures
        text = 'Published 11 November 2026.\n\n- Coins leave the economy.\n\n11. MWM. "Game economy." Read 11 November 2026.'
        ctxs = trace_figures.occurrence_contexts(text, '11')
        self.assertEqual(len(ctxs), 1)  # only the list number, never the dates


class Round2LintTests(KeyTakeawaysTests):
    def fails(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / 'content.md'
            p.write_text('---\ntitle: "T"\ncontent_type: guide\n---\n' + body, encoding='utf-8')
            rules = json.loads((REPO / 'infra/templates/rules.default.json').read_text(encoding='utf-8'))
            with mock.patch.object(content_lint, 'load_rules', lambda slug: rules):
                return content_lint.lint(str(p), None)['fails']

    HEAD = '# T\n\n> A.\n\n*By A, B.*\n\n## Key takeaways\n\n'

    def test_takeaways_reject_figures_links_and_attributions(self):
        for bad in ('- Ads earn 29% of revenue.', '- Ads matter, per AppsFlyer.', '- Sinks matter, as [Unity](https://u.com) shows.'):
            body = self.HEAD + bad + '\n- Coins leave.\n- Brands fund.\n- Studios decide.\n\n## What?\n\nAnswer.\n'
            self.assertTrue(any('key pointers only' in m for m in self.fails(body)), bad)
        ok = self.HEAD + '- An offerwall pays the most per engaged player.\n- Coins leave.\n- Brands fund.\n- Studios decide.\n\n## What?\n\nAnswer.\n'
        self.assertFalse(any('key pointers only' in m for m in self.fails(ok)))

    def test_key_numbers_list_and_duplicate_table_image_fail(self):
        body = ('# T\n\n> A.\n\nKey numbers:\n\n- 5% of x.\n\n## What?\n\nAnswer.\n\n| a | b | c |\n|---|---|---|\n| 1 | 2 | 3 |\n\n'
                '![Comparison table of a, b and c side by side](images/table.png)\n*Table: Acme*\n')
        f = self.fails(body)
        self.assertTrue(any(m.startswith('key numbers') for m in f))
        self.assertTrue(any(m.startswith('duplicate table') for m in f))
