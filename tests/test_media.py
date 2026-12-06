import json
import os
import sys
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','plugin.video.lumacube','resources','lib'))
from lumacube.media import Metadata,resolve_link,trakt_write,trakt_scrobble
from lumacube.accounts import AccountError, trakt_playback
from lumacube.providers import LibraryTitleMatch

class SecretStub:
    def get(self,name): return {'access_token':'token','client_id':'client','obtained_at':time.time(),'expires_in':1000}
class FakeTransport:
    def __init__(self,result): self.result=result;self.calls=[]
    def request(self,*args,**kwargs): self.calls.append((args,kwargs));return self.result

class MediaTests(unittest.TestCase):
    def test_details_and_seasons_from_tmdb(self):
        data={'name':'Show','overview':'Story','episode_run_time':[],'first_air_date':'2025-01-01','credits':{'cast':[{'name':'Actor'}]},'seasons':[{'season_number':0},{'season_number':2,'name':'Season 2'}]}
        with patch('lumacube.media.get_json',return_value=data): result=Metadata('key').details('tv',42,time.monotonic()+1)
        self.assertEqual(result['runtime'],0);self.assertEqual(result['cast'],['Actor']);self.assertEqual(result['seasons'][0]['number'],2)
    def test_episodes(self):
        data={'episodes':[{'id':9,'season_number':2,'episode_number':3,'name':'Episode','overview':'Story'}]}
        with patch('lumacube.media.get_json',return_value=data): rows=Metadata('key').episodes(5,2,time.monotonic()+1)
        self.assertEqual((rows[0]['show_tmdb_id'],rows[0]['season'],rows[0]['episode']),(5,2,3))
    def test_resolve_both_services_without_exposing_credentials_in_url(self):
        for service,result in [('realdebrid',{'download':'https://example.test/stream'}),('alldebrid',{'status':'success','data':{'link':'https://example.test/stream'}})]:
            transport=FakeTransport(result)
            self.assertEqual(resolve_link(service,'https://host.test/file',transport,SecretStub()),'https://example.test/stream')
            args,kw=transport.calls[0];self.assertEqual(args[2],{'link':'https://host.test/file'});self.assertNotIn('token',args[1]);self.assertEqual(kw['headers']['Authorization'],'Bearer token')
    def test_delayed_and_invalid_links_are_not_played(self):
        with self.assertRaises(AccountError): resolve_link('alldebrid','https://host.test/file',FakeTransport({'status':'success','data':{'delayed':123}}),SecretStub())
        with self.assertRaises(AccountError): resolve_link('realdebrid','file:///etc/passwd',FakeTransport({}),SecretStub())
    def test_trakt_actions_and_scrobble(self):
        transport=FakeTransport({'added':{'episodes':1}});item={'kind':'episode','tmdb_id':42}
        trakt_write('watched',item,transport,SecretStub())
        self.assertTrue(transport.calls[-1][0][1].endswith('/sync/history'))
        self.assertEqual(transport.calls[-1][0][2],{'episodes':[{'ids':{'tmdb':42}}]})
        trakt_scrobble('stop',item,108,transport,SecretStub())
        self.assertTrue(transport.calls[-1][0][1].endswith('/scrobble/stop'));self.assertEqual(transport.calls[-1][0][2]['progress'],100)
        with self.assertRaises(AccountError): trakt_write('watched',{'kind':'tv','tmdb_id':42},transport,SecretStub())
    def test_trakt_playback_maps_episode(self):
        rows=trakt_playback(FakeTransport([{'type':'episode','progress':28,'show':{'title':'Show','ids':{'tmdb':1}},'episode':{'title':'Pilot','season':1,'number':2,'ids':{'tmdb':4}}}]),SecretStub())
        self.assertEqual((rows[0]['tmdb_id'],rows[0]['show_tmdb_id'],rows[0]['resume_percent']),(4,1,28))
    def test_distinct_playable_files_with_same_title_are_not_deduplicated(self):
        from lumacube.engine import identity
        first={'kind':'movie','tmdb_id':1,'url':'smb://nas/a.mkv'}
        second={'kind':'movie','tmdb_id':1,'url':'smb://nas/b.mkv'}
        self.assertNotEqual(identity(first),identity(second))

    def test_local_episode_matching_season_and_number(self):
        def rpc(raw):
            req=json.loads(raw)
            if req['method']=='VideoLibrary.GetTVShows':return json.dumps({'result':{'tvshows':[{'tvshowid':5,'title':'Show'}]}})
            return json.dumps({'result':{'episodes':[{'episode':2,'file':'smb://nas/a.mkv'},{'episode':3,'file':'smb://nas/b.mkv'}]}})
        item={'kind':'episode','show_title':'Show','season':1,'episode':2,'tmdb_id':42,'title':'Pilot'}
        rows=LibraryTitleMatch(rpc,item).search('',time.monotonic()+1,threading.Event())
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['url'],'smb://nas/a.mkv');self.assertEqual(rows[0]['tmdb_id'],42)
