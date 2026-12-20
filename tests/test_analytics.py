import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'infra/scripts'))
import analytics
import common


class AnalyticsTests(unittest.TestCase):
    def test_missing_not_zero_and_status(self):
        p = analytics.period('2026-11-01','2026-11-07','UTC')
        rows, _ = analytics.normalize([{'Date':'2026-11-01','Clicks':'','Impressions':'0','CTR':'6%'}], 'gsc', p, 'fixture')
        self.assertEqual(rows[0]['status'], 'unavailable')
        self.assertIsNone(rows[0]['value'])
        self.assertEqual(rows[1]['value'], 0)
        self.assertEqual(rows[1]['status'], 'observed')
        self.assertEqual(rows[2]['value'], .06)

    def test_ai_referrals_boundary_and_bing_exclusion(self):
        self.assertEqual(analytics.ai_referral('https://chatgpt.com/'), 'chatgpt.com')
        self.assertEqual(analytics.ai_referral('www.perplexity.ai'), 'perplexity.ai')
        for name in ('bing.com', 'evilchatgpt.com', 'chatgpt.com.attacker.org', '(direct)'):
            self.assertIsNone(analytics.ai_referral(name))

    def test_invalid_rows_and_periods(self):
        p = analytics.period('2026-11-01','2026-11-07','UTC')
        for rows in ([{'clicks':3}], [{'date':'2026-11-01','clicks':'NaN'}],
                     [{'date':'2026-11-01','clicks':3,'timezone':'Asia/Kolkata'}]):
            with self.assertRaises(ValueError): analytics.normalize(rows,'gsc',p,'fixture')
        with self.assertRaises(ValueError): analytics.period('2026-11-07','2026-11-01','UTC')

    def test_snapshot_integrity_idempotence_and_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            clients = pathlib.Path(tmp)
            root = clients / 'demo'; (root / 'input').mkdir(parents=True)
            f = root / 'input/test.csv'
            f.write_text('Date,Impressions\n2026-11-01,4\n',encoding='utf-8')
            with patch.object(common,'CLIENTS',clients), patch.object(analytics.store,'save') as save:
                a = analytics.import_export('demo','google-ai',f,'2026-11-01','2026-11-07','UTC')
                b = analytics.import_export('demo','google-ai',f,'2026-11-01','2026-11-07','UTC')
                self.assertEqual(a,b)
                self.assertEqual(save.call_count,1)
                self.assertEqual(a['coverage']['observed_days'],1)
                with self.assertRaises(ValueError):
                    analytics.import_export('demo','google-ai',clients/'outside.csv','2026-11-01','2026-11-07','UTC')
                raw = root/'knowledge/analytics/google-ai'/a['id']/'raw.csv'
                raw.write_bytes(b'changed')
                with self.assertRaises(ValueError):
                    analytics.import_export('demo','google-ai',f,'2026-11-01','2026-11-07','UTC')

    def test_native_api_export_parsing(self):
        native = {'dimensions':['date','query'], 'rows':[{'keys':['2026-11-01','test'], 'clicks':2}]}
        self.assertEqual(analytics.export_rows(json.dumps(native).encode(),'.json')[0]['date'],'2026-11-01')
        ga4 = {'dimensionHeaders':[{'name':'date'}], 'metricHeaders':[{'name':'sessions'}],
               'rows':[{'dimensionValues':[{'value':'20261101'}],'metricValues':[{'value':'4'}]}]}
        rows = analytics.export_rows(json.dumps(ga4).encode(),'.json')
        normalized,_ = analytics.normalize(rows,'ga4',analytics.period('2026-11-01','2026-11-07','UTC'),'fixture')
        self.assertEqual(normalized[0]['value'],4)
        self.assertEqual(normalized[0]['date'],'2026-11-01')


if __name__ == '__main__': unittest.main()
