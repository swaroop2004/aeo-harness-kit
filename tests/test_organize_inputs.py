import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'infra/scripts'))
import common
import organize_inputs


class OrganizeInputsTests(unittest.TestCase):
    def test_dry_run_apply_idempotence_and_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            clients = pathlib.Path(tmp)
            root = clients / 'demo'
            source = root / 'input/2026-11-05/meeting-transcript.txt'
            source.parent.mkdir(parents=True)
            source.write_text('Original private transcript', encoding='utf-8')
            (root / 'knowledge').mkdir()
            with patch.object(common, 'CLIENTS', clients):
                plan = organize_inputs.organize('demo')
                dest = root / plan['entries'][0]['working_copy']
                self.assertFalse(dest.exists())
                self.assertEqual(plan['entries'][0]['category'], 'meetings')
                organize_inputs.organize('demo', True)
                self.assertEqual(source.read_bytes(), dest.read_bytes())
                index = (root / 'knowledge/source-index.json').read_bytes()
                self.assertEqual(organize_inputs.organize('demo', True)['new_copies'], 0)
                self.assertEqual(index, (root / 'knowledge/source-index.json').read_bytes())
                dest.write_text('Edited copy', encoding='utf-8')
                with self.assertRaises(ValueError):
                    organize_inputs.organize('demo', True)
                self.assertEqual(source.read_text(), 'Original private transcript')

    def test_categories(self):
        for name, group in [('keywords-233.csv', 'keyword-research'), ('geo-projections.txt', 'strategy'),
                            ('26-week-plan.txt', 'content-plans'), ('client-answers.md', 'client-feedback'),
                            ('sample.txt', 'editorial')]:
            self.assertEqual(organize_inputs.category(pathlib.Path(name)), group)


if __name__ == '__main__':
    unittest.main()
