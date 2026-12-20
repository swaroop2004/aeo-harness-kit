"""Brand perspective (2026-11-16): config lens placeholders, placement lint (warnings only), client_spine rubric v2."""
import copy, json, pathlib, sys, tempfile, unittest
from unittest import mock

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'infra' / 'scripts'))
import content_lint, validate_config  # noqa: E402

RULES = json.loads((REPO / 'infra/templates/rules.default.json').read_text(encoding='utf-8'))
CFG = {"brand": {"aliases": ["Acme"]},
       "product": {"name": "the Acme scheduler", "category_terms": ["shift scheduling"], "lens": "x", "does_reader_job": "y"}}
FILLER = ' '.join(['Managers weigh cost, setup time and staff trust before adding any new scheduling tool.'] * 40)

# Late entry: the category and the brand arrive only at the end, no "How <product>" section.
LATE = ('# Spreadsheet alternatives\n\n> Spreadsheets cost nothing up front. There are several other options.\n\n'
        '## What are the options?\n\n' + FILLER + '\n\n## Which costs least?\n\n' + FILLER +
        '\n\n## Which keeps staff?\n\n' + FILLER + '\n\n## Where does scheduling software fit?\n\n'
        'Acme offers shift scheduling as one more option.\n')
# Control: category term in the short answer, a core "How Acme ..." section early naming Acme.
CONTROL = ('# Spreadsheet alternatives\n\n> Shift scheduling replaces spreadsheets: managers build rotas in minutes.\n\n'
           '## What are shift scheduling?\n\nAcme runs shift scheduling inside one app. ' + FILLER +
           '\n\n## How Acme builds rotas for managers\n\nAcme builds the rota when a manager adds shifts. ' + FILLER +
           '\n\n## Which keeps staff?\n\n' + FILLER + '\n\n## Where do spreadsheets still fit?\n\n' + FILLER + '\n')


class PlacementLintTests(unittest.TestCase):
    def lint(self, body, research=None, rules=RULES, cfg=CFG):
        with tempfile.TemporaryDirectory() as tmp:
            croot = pathlib.Path(tmp) / 'acme'
            (croot / 'knowledge').mkdir(parents=True)
            (croot / 'knowledge' / 'config.json').write_text(json.dumps(cfg), encoding='utf-8')
            page = pathlib.Path(tmp) / 'page'
            page.mkdir()
            p = page / 'content.md'
            p.write_text('---\ntitle: "T"\ncontent_type: comparison\n---\n' + body, encoding='utf-8')
            if research is not None:
                (page / 'research.json').write_text(json.dumps(research), encoding='utf-8')
            with mock.patch.object(content_lint, 'load_rules', lambda slug: rules), \
                 mock.patch.object(content_lint, 'client_dir', lambda slug: croot):
                return content_lint.lint(str(p), 'acme')

    @staticmethod
    def placement(r):
        return [w for w in r['warnings'] if w.startswith('client placement') or w.startswith('page angle')]

    def without_placement(self, body):
        off = copy.deepcopy(RULES)
        off['client_placement']['enabled'] = False
        return self.lint(body, rules=off)

    def test_late_brand_page_warns(self):
        r = self.lint(LATE)
        w = self.placement(r)
        self.assertTrue(any('no category term' in m for m in w), w)
        self.assertTrue(any('brand/product first named at word' in m for m in w), w)
        self.assertTrue(any("'## How Acme scheduler" in m or 'How the Acme scheduler' in m for m in w), w)
        self.assertGreater(r['client_placement']['brand_first_pct'], 25)

    def test_control_page_is_silent(self):
        r = self.lint(CONTROL)
        self.assertEqual(self.placement(r), [])
        self.assertLess(r['client_placement']['brand_first_pct'], 25)

    def test_placement_never_moves_pass_or_fails(self):
        for body in (LATE, CONTROL):
            on, off = self.lint(body), self.without_placement(body)
            self.assertEqual(on['pass'], off['pass'])
            self.assertEqual(on['fails'], off['fails'])
            self.assertEqual([w for w in on['warnings'] if w not in self.placement(on)], off['warnings'])

    def test_report_type_uses_what_this_means(self):
        rules = copy.deepcopy(RULES)
        body = LATE.replace('## Where does scheduling software fit?', '## What this means for managers')
        with mock.patch.dict(rules['client_placement']['by_type'], {'comparison': rules['client_placement']['by_type']['report']}):
            w = self.placement(self.lint(body, rules=rules))
        self.assertFalse(any('first named at word' in m or 'no category term' in m for m in w), w)
        self.assertFalse(any('shows' in m for m in w), w)

    def test_page_angle_only_asked_of_new_pages(self):
        self.assertFalse(any(m.startswith('page angle') for m in self.placement(self.lint(CONTROL, research={'jtbd_questions': []}))))
        w = self.placement(self.lint(CONTROL, research={'angle': 'FILL: the angle', 'product_job': 'builds rotas', 'entry': ''}))
        self.assertTrue(any('angle is still a placeholder' in m for m in w), w)
        self.assertTrue(any('entry is missing or empty' in m for m in w), w)

    def test_empty_config_fields_warn_not_fail(self):
        cfg = {"brand": {"aliases": []}, "product": {"name": "", "category_terms": []}}
        r = self.lint(CONTROL, cfg=cfg)
        w = self.placement(r)
        self.assertTrue(any('category_terms is empty' in m for m in w), w)
        self.assertTrue(any('aliases and product.name are empty' in m for m in w), w)
        self.assertEqual(r['pass'], self.without_placement(CONTROL)['pass'])


class ConfigLensWarningTests(unittest.TestCase):
    def test_sample_client_placeholders_warn_and_check_is_unchanged(self):
        # 2026-11-25: sample clients left the repo; a fixture client (valid config, empty lens placeholders) stands in.
        fixture = REPO / 'tests' / 'fixtures' / 'lens-placeholder-client'
        with mock.patch.object(validate_config, 'client_dir', lambda slug: fixture):
            w = validate_config.warnings('lens-placeholder-client')
            self.assertTrue(w and all('empty placeholder: fill this' in m for m in w), w)
            self.assertEqual(validate_config.check('lens-placeholder-client'), [])


import quality  # noqa: E402


def v2(spine=8.5, **extra):
    dims = {k: 8.5 for k in quality.RUBRIC_V2_WEIGHTS}
    dims['client_spine'] = spine
    score = round(sum(dims[k] * w for k, w in quality.RUBRIC_V2_WEIGHTS.items()) / sum(quality.RUBRIC_V2_WEIGHTS.values()) * 10, 2)
    r = {'angle': 'Shift scheduling beats spreadsheets for retention', 'product_job': 'builds rotas from shift requests', 'entry': 'core section 2',
         'editor_pass': {'reviewer': 'Ada', 'decision': 'pass', 'spine': 'The spine: every section argues from shift scheduling.'},
         'quality_rubric': {'score': score, 'dimensions': dims}}
    r.update(extra)
    return r


class RubricV2Tests(unittest.TestCase):
    LEGACY = {'editor_pass': {'reviewer': 'Ada', 'decision': 'pass'},
              'quality_rubric': {'score': 85, 'dimensions': {k: 8.5 for k in quality.RUBRIC_WEIGHTS}}}

    def test_legacy_research_is_unchanged(self):
        r = quality.editorial_check(copy.deepcopy(self.LEGACY), {'brand_first_pct': 70})
        self.assertEqual(r, {'pass': True, 'message': 'Named editor, all 10 rubric dimensions (6–10), and matching weighted total (80–100) required'})

    def test_new_page_with_client_spine_passes(self):
        r = quality.editorial_check(v2(), {'brand_first_pct': 10})
        self.assertTrue(r['pass'], r)
        self.assertEqual(r['rubric_version'], 2)
        self.assertEqual(r['placement'], {'brand_first_pct': 10})

    def test_new_page_without_client_spine_fails_clearly(self):
        r = v2()
        r['quality_rubric'] = copy.deepcopy(self.LEGACY['quality_rubric'])
        out = quality.editorial_check(r)
        self.assertFalse(out['pass'])
        self.assertTrue(any(m.startswith('client_spine missing') for m in out['failures']), out)

    def test_spine_floor_fails_regardless_of_total(self):
        r = v2(spine=4)
        for k in r['quality_rubric']['dimensions']:
            if k != 'client_spine':
                r['quality_rubric']['dimensions'][k] = 10
        d = r['quality_rubric']['dimensions']
        r['quality_rubric']['score'] = round(sum(d[k] * w for k, w in quality.RUBRIC_V2_WEIGHTS.items()) / sum(quality.RUBRIC_V2_WEIGHTS.values()) * 10, 2)
        self.assertGreaterEqual(r['quality_rubric']['score'], 80)
        out = quality.editorial_check(r)
        self.assertFalse(out['pass'])
        self.assertIn('client_spine below 6: not shippable regardless of total', out['failures'])

    def test_spine_answer_and_score_match_required(self):
        r = v2()
        r['editor_pass']['spine'] = ' '
        self.assertFalse(quality.editorial_check(r)['pass'])
        r = v2()
        r['quality_rubric']['score'] += 1
        self.assertFalse(quality.editorial_check(r)['pass'])

    def test_rubric_scale_unchanged_for_equal_dimensions(self):
        self.assertAlmostEqual(v2()['quality_rubric']['score'], 85)


class NewContentFieldsTests(unittest.TestCase):
    TPL = {'fields_for_new_content': ['client_section', 'cta']}

    def test_old_pages_are_grandfathered(self):
        self.assertEqual(quality.new_content_missing({'structure_fields': {}}, {}, {}, self.TPL), [])

    def test_new_pages_need_client_section_and_cta(self):
        r = {'angle': 'a', 'product_job': 'b', 'entry': 'c', 'structure_fields': {}}
        self.assertEqual(quality.new_content_missing(r, {}, {}, self.TPL), ['client_section', 'cta'])
        r['structure_fields'] = {'client_section': 'How Acme builds rotas'}
        self.assertEqual(quality.new_content_missing(r, {'cta': 'Book a demo'}, {}, self.TPL), [])
        self.assertEqual(quality.new_content_missing(r, {}, {'fields_for_new_content': []}, self.TPL), [])

    def test_house_templates_declare_the_fields(self):
        for t in ('guide', 'comparison', 'report', 'how-to', 'glossary', 'blog'):
            tpl = json.loads((REPO / f'infra/templates/content-structures/{t}.json').read_text(encoding='utf-8'))
            self.assertEqual(tpl.get('fields_for_new_content'), ['client_section', 'cta'], t)
            self.assertTrue(tpl.get('recommended_blocks'), t)


if __name__ == '__main__':
    unittest.main()


class ReportPlacementTests(unittest.TestCase):
    """Report pages: the 'what this means' section must name the product in its body and sit within the first 70% of H2s."""
    REPORT = copy.deepcopy(RULES)
    REPORT['client_placement']['by_type']['comparison'] = RULES['client_placement']['by_type']['report']
    lint = PlacementLintTests.lint
    placement = staticmethod(PlacementLintTests.placement)

    def test_closing_what_this_means_warns(self):
        body = LATE.replace('## Where does scheduling software fit?', '## What this means for managers')
        w = self.placement(self.lint(body, rules=self.REPORT))
        self.assertTrue(any("is H2 4 of 4; aim to start within the first 70%" in m for m in w), w)

    def test_core_what_this_means_is_silent(self):
        body = LATE.replace('## Which keeps staff?', '## What this means for managers\n\nAcme builds rotas from shift requests. ')
        w = self.placement(self.lint(body, rules=self.REPORT))
        self.assertFalse(any('aim within' in m or 'shows' in m for m in w), w)


class ProseSectionsTests(unittest.TestCase):
    def test_excludes_byline_caption_headings_keeps_tables(self):
        lines = ['> Short answer names Acme.', '', '*By Jo, CEO, Acme. Updated today.*', '## How Acme works', '',
                 '![alt Acme](x.png)', '*A flow drawn by Acme.*', '*Diagram: Acme internal data.*', '',
                 '| Option | Who |', '|---|---|', '| Acme | brands |', 'Plain prose.']
        out = content_lint.prose_sections(lines)
        self.assertEqual([' '.join(t.split()) for _, t in out], ['Short answer names Acme.', 'Option Who', 'Acme brands', 'Plain prose.'])
        self.assertEqual([h for h, _ in out], ['', 'how acme works', 'how acme works', 'how acme works'])
