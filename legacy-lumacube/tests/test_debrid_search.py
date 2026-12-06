import os,sys,threading,time,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','plugin.video.lumacube','resources','lib'))
from lumacube.debrid_search import DebridAccountSearch,title_matches,flatten_files,source_label
from lumacube.catalog import catalog_request

class Secrets:
 def get(self,name): return {'access_token':'test','client_id':'x','obtained_at':time.time(),'expires_in':1000}
class Transport:
 def __init__(self,results):self.results=list(results);self.calls=[]
 def request(self,*args,**kwargs):self.calls.append((args,kwargs));return self.results.pop(0)

class DebridTests(unittest.TestCase):
 def test_source_labels_use_only_explicit_filename_tags(self):
  self.assertEqual(source_label('alldebrid','Ejemplo.1080p.Castellano.mkv'), '[AllDebrid] [1080p] [Castellano] Ejemplo.1080p.Castellano.mkv')
  self.assertEqual(source_label('realdebrid','Ejemplo.4K.Latino.Dual.mkv'), '[Real-Debrid] [4K] [Latino] [Dual] Ejemplo.4K.Latino.Dual.mkv')
  self.assertEqual(source_label('realdebrid','1080Plus.mkv'), '[Real-Debrid] 1080Plus.mkv')
 def test_title_matching_accents_original_and_episode(self):
  item={'kind':'episode','show_title':'El último show','show_original_title':'The Last Show','season':1,'episode':2}
  self.assertTrue(title_matches('The.Last.Show.S01E02.1080p.mkv',item))
  self.assertTrue(title_matches('El Ultimo Show 1x02.mkv',item))
  self.assertFalse(title_matches('The.Last.Show.S01E03.mkv',item))
  self.assertFalse(title_matches('Other.Show.S01E02.mkv',item))
 def test_real_debrid_download_and_single_file_torrent(self):
  t=Transport([[{'filename':'Example.2020.mkv','download':'https://download.test/a'}],[{'filename':'Example.2020','id':'ABC','status':'downloaded'}],{'files':[{'selected':1,'path':'Example.mkv'}],'links':['https://host.test/b']}])
  rows=DebridAccountSearch('realdebrid',{'kind':'movie','title':'Example'},Secrets(),t).search('',time.monotonic()+3,threading.Event())
  self.assertEqual(len(rows),2);self.assertEqual([x['direct'] for x in rows],[True,False]);self.assertTrue(all('test' not in call[0][1] for call in t.calls))
 def test_real_debrid_multifile_ignored(self):
  t=Transport([[],[{'filename':'Example','id':'ABC','status':'downloaded'}],{'files':[{'selected':1,'path':'Example1.mkv'},{'selected':1,'path':'Example2.mkv'}],'links':['https://h.test/a','https://h.test/b']}])
  self.assertEqual(DebridAccountSearch('realdebrid',{'kind':'movie','title':'Example'},Secrets(),t).search('',time.monotonic()+3,threading.Event()),[])
 def test_alldebrid_saved_and_magnet_files(self):
  t=Transport([{'status':'success','data':{'links':[{'filename':'Example.mp4','link':'https://host.test/a'}]}},{'status':'success','data':{'magnets':[{'filename':'Example','statusCode':4,'id':123}]}},{'status':'success','data':{'magnets':{'files':[{'n':'Example.mkv','l':'https://alldebrid.com/f/xyz'}]}}}])
  rows=DebridAccountSearch('alldebrid',{'kind':'movie','title':'Example'},Secrets(),t).search('',time.monotonic()+3,threading.Event())
  self.assertEqual(len(rows),2);self.assertTrue(all(not x['direct'] for x in rows))
 def test_catalog_views(self):
  path,p=catalog_request('anime_movies',2,'top');self.assertEqual(path,'discover/movie');self.assertEqual(p['with_origin_country'],'JP');self.assertEqual(p['page'],2)
  path,p=catalog_request('series',1,'new');self.assertEqual(path,'discover/tv');self.assertIn('first_air_date.lte',p)

class DebridScopeTests(unittest.TestCase):
 def test_scopes_are_independent(self):
  t=Transport([[{'filename':'Example.mkv','download':'https://download.test/a'}]])
  p=DebridAccountSearch('realdebrid',{'kind':'movie','title':'Example'},Secrets(),t,scope='downloads')
  self.assertEqual(len(p.search('',time.monotonic()+3,threading.Event())),1)
  self.assertEqual(len(t.calls),1);self.assertEqual(p.id,'debrid_realdebrid_downloads')
 def test_no_result_after_cancellation(self):
  ev=threading.Event();ev.set()
  t=Transport([[{'filename':'Example.mkv','download':'https://download.test/a'}]])
  p=DebridAccountSearch('realdebrid',{'kind':'movie','title':'Example'},Secrets(),t,scope='downloads')
  self.assertEqual(p.search('',time.monotonic()+3,ev),[]);self.assertEqual(t.calls,[])
