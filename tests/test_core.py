import json
import os
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'plugin.video.lumacube', 'resources', 'lib'))
from lumacube.engine import SearchEngine
from lumacube.providers import KodiLibrary, Simulated, TMDB
from lumacube.store import Store

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(os.path.join(self.tmp.name, 'db.sqlite'))
    def tearDown(self):
        self.store.close(); self.tmp.cleanup()
    def test_slow_provider_cannot_block_fast_results(self):
        fast = Simulated('fast', .02, [{'title':'A','url':'/a'}])
        slow = Simulated('slow', .8, cooperative=False)
        seen = []
        results, report = SearchEngine([slow,fast],self.store,2,.12,1).search('A',on_result=lambda x:seen.append((x,time.monotonic())))
        self.assertEqual(len(results),1); self.assertEqual(len(seen),1)
        self.assertLess(report['first_result_seconds'],.1)
        self.assertLess(report['total_seconds'],.3)
        self.assertEqual(report['providers']['slow']['status'],'timeout')
    def test_cancel_does_not_wait_for_hung_provider(self):
        start=time.monotonic()
        _, report = SearchEngine([Simulated('hung',.8,cooperative=False)],self.store,1,1,2).search('x',cancel=lambda:time.monotonic()-start>.07)
        self.assertTrue(report['cancelled']); self.assertLess(time.monotonic()-start,.25)
    def test_global_deadline_and_no_oversubscription(self):
        ps=[Simulated(str(i),.5,cooperative=False) for i in range(5)]
        _, report=SearchEngine(ps,self.store,1,1,.12).search('x')
        self.assertEqual(report['unstarted'],4); self.assertLess(report['total_seconds'],.25)
    def test_dedup_and_errors(self):
        item={'title':'A','url':'https://example.org/a#one'}
        ps=[Simulated('a',.01,[item]),Simulated('b',.01,[dict(item,url='https://example.org/a#two')]),Simulated('error',.01,fail=True)]
        rows,report=SearchEngine(ps,self.store,3,.2,1).search('x')
        self.assertEqual(len(rows),1); self.assertEqual(report['providers']['error']['status'],'error')
    def test_circuit_cache_and_persistence(self):
        for i in range(3): self.store.record('bad',False,.1)
        self.assertFalse(self.store.allowed('bad'))
        self.store.put('k',{'x':1},10); self.store.save('favorite','1',{'title':'A'})
        self.store.close(); self.store=Store(os.path.join(self.tmp.name,'db.sqlite'))
        self.assertEqual(self.store.get('k'),{'x':1}); self.assertEqual(self.store.list('favorite')[0]['title'],'A')
        self.assertFalse(self.store.allowed('bad'))
    def test_library_rpc_integration(self):
        def rpc(raw):
            request=json.loads(raw)
            if request['method'].endswith('GetMovies'):
                return json.dumps({'result':{'movies':[{'title':'Test','file':'smb://nas/a.mkv'}]}})
            return json.dumps({'result':{'episodes':[]}})
        rows, report=SearchEngine([KodiLibrary(rpc)],self.store).search('Test')
        self.assertEqual(rows[0]['url'],'smb://nas/a.mkv')
        self.assertEqual(report['providers']['kodi_library']['status'],'ok')
    def test_tmdb_conversion(self):
        x=TMDB.convert({'id':123,'title':'Test','release_date':'2024-01-01','poster_path':'/a.jpg'})
        self.assertEqual((x['kind'],x['year']),('movie','2024'))
        self.assertTrue(x['poster'].endswith('/a.jpg'))

if __name__ == '__main__': unittest.main()

class MoreTests(unittest.TestCase):
    def test_tmdb_request_with_mock_http(self):
        from unittest.mock import patch
        data={'results':[{'id':7,'media_type':'movie','title':'Example','release_date':'2025-01-01'}]}
        with patch('lumacube.providers.get_json', return_value=data) as http:
            rows=TMDB('test-key').search('Example',time.monotonic()+1,threading.Event())
        self.assertEqual(rows[0]['tmdb_id'],7)
        self.assertIn('query=Example',http.call_args.args[1])
    def test_cache_expiration(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(os.path.join(d,'s.db'))
            store.put('expired', [1], -1)
            self.assertIsNone(store.get('expired'))
            store.close()
