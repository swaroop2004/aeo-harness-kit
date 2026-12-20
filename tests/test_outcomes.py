import pathlib,sys,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'infra/scripts'))
import common
import outcomes


class OutcomeTests(unittest.TestCase):
    def test_boundary_queue_and_client_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            clients=pathlib.Path(tmp); root=clients/'demo'; (root/'knowledge').mkdir(parents=True); (root/'input').mkdir()
            common.write_json(root/'knowledge/config.json',{'client':{'website':'https://example.com'}})
            change={'content_id':'one','url':'https://example.com/one','published_at':'2026-01-01','change_type':'refresh',
                    'hypothesis':'Clearer comparison improves conversion','success_metric':{'metric':'sessions','source':'ga4'},
                    'baseline_period':{'from':'2025-12-01','to':'2025-12-31','timezone':'UTC'},
                    'sources':[{'url':'https://evidence.com','review_due':'2026-01-28'}]}
            common.write_json(root/'input/changes.json',[change])
            with patch.object(common,'CLIENTS',clients),patch.object(outcomes.store,'save'),patch.object(outcomes.store,'records',return_value=[]):
                outcomes.annotate('demo',root/'input/changes.json')
                self.assertEqual(len(outcomes.review_queue('demo','2026-01-28')['reviews']),0)
                due=outcomes.review_queue('demo','2026-01-29')['reviews']
                self.assertEqual(len(due),1); self.assertEqual(due[0]['due_date'],'2026-01-29')
                self.assertEqual(due[0]['measurement_status'],'insufficient_data')
                self.assertEqual(due[0]['refresh_triggers'][0]['reason'],'source-review-due')
                self.assertEqual(len(outcomes.review_queue('demo','2026-03-31')['reviews']),2)
                self.assertEqual(len(outcomes.review_queue('demo','2026-04-01')['reviews']),3)
                with self.assertRaises(ValueError): outcomes.annotate('demo',clients/'other/input/changes.json')
                with self.assertRaises(ValueError): outcomes.validate({**change,'client':'other'},'demo')

    def test_observations_match_scope_and_never_double_count(self):
        change={'url':'https://example.com/one','success_metric':{'metric':'sessions','source':'ga4'},'baseline_period':{'timezone':'UTC'}}
        row={'date':'2026-01-01','metric':'sessions','source':'ga4','timezone':'UTC','value':3,'dimension':{'landing_page':'/one'}}
        snapshots=[{'collected_at':'1','observations':[row]},{'collected_at':'2','observations':[{**row,'value':5},{**row,'timezone':'Asia/Kolkata','value':50}]}]
        result=outcomes.observations(change,snapshots,'2026-01-01','2026-01-02','https://example.com')
        self.assertEqual(len(result),1); self.assertEqual(result[0]['value'],5)
        self.assertFalse(outcomes.matches_url(row,'https://other.com/one','https://example.com'))


if __name__=='__main__': unittest.main()
