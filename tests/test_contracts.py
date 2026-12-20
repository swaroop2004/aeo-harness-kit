import pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'infra/scripts'))
from contracts import validate
from opportunities import rank
from validate_config import check
from unittest.mock import patch


class ContractTests(unittest.TestCase):
    def test_priority_evidence_and_weights(self):
        item = {'id':'one','title':'Fix indexing','action':'technical','evidence':['saved audit'],
                'success_metric':'Indexed target page', 'components':{'business_value':5,'demand':3,'traction':4,'confidence':5,'effort':1,'time_to_impact':1}}
        fast = rank(item)
        slow = rank({**item,'components':{**item['components'],'effort':5}})
        self.assertGreater(fast['priority_score'], slow['priority_score'])
        self.assertEqual(sum(fast['weights'].values()), 1)
        with self.assertRaises(ValueError): rank({**item,'evidence':[]})

    def test_metrics_missing_is_not_zero(self):
        row={'source':'google-ai','date':'2026-11-01','metric':'impressions','value':None,
             'dimension':{},'timezone':'America/Los_Angeles','provenance':'export','status':'unavailable'}
        self.assertEqual(validate('metric',row), [])
        self.assertTrue(validate('metric',{**row,'source':'invented'}))

    def test_client_path_traversal(self):
        from common import client_dir, within, ROOT
        with self.assertRaises(ValueError): client_dir('../other-client')
        with self.assertRaises(ValueError): within(ROOT, ROOT.parent / 'outside')


if __name__ == '__main__': unittest.main()
