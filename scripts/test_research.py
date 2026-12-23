import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
import research as r
from server import reply
def sample(i):
    return dict(id=str(i),channel='a',title='AI tools',position=i,duration=600,viewCount=100 if i==0 else 10)
class Test(unittest.TestCase):
    def test_baseline(self):
        rows=[sample(i) for i in range(6)]
        self.assertTrue(r.score(rows[0],rows,10)['outlier'])
        self.assertIsNone(r.score(rows[0],rows[:-1]+[rows[1],dict(sample(7),channel='b')],10)['multiple'])
        self.assertIsNone(r.score(rows[0],[dict(v,viewCount=0) for v in rows],10)['multiple'])
        self.assertEqual(len(r.eligible(rows+[dict(sample(99),duration=30)],5,30)),6)
    def test_jobs(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'HOME',Path(tmp)),patch.object(r,'fetch',return_value=[sample(i) for i in range(7)]):
            r.research('track','test')
            self.assertEqual(r.research('run-due',''),{'search:test':1})
            self.assertFalse(r.research('run-due',''))
            self.assertEqual(r.research('report','1')['videos'][0]['multiple'],10)
            self.assertEqual(r.research('genre-monitor','test')['videos'][0]['viewDelta'],0)
            self.assertTrue(r.research('untrack','test')['removed'])
            self.assertFalse(r.research('tracking',''))
    def test_subscribers(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r,'HOME',Path(tmp)),patch.object(r,'fetch',return_value=[dict(sample(1),subscribers=20000)]):
            self.assertFalse(r.research('video','x',max_subs=20000)['videos'])
            self.assertTrue(r.research('video','x',max_subs=20001)['videos'])
    def test_mcp(self):
        self.assertEqual(len(reply(dict(id=1,method='tools/list'))['result']['tools']),15)
        self.assertTrue(reply(dict(id=2,method='tools/call',params={'name':'bad'}))['result']['isError'])
    def test_api(self):
        import source
        with patch.object(source,'api',return_value=[dict(id='x',snippet=dict(title='T',channelId='a',channelTitle='A',publishedAt='2026-01-01',liveBroadcastContent='none',description=''),contentDetails=dict(duration='PT12M34S'),statistics=dict(viewCount='42'))]):
            self.assertEqual(source.official(['x'])[0]['duration'],754)
if __name__=='__main__':unittest.main()
