import json
import os
import sys
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'plugin.video.lumacube','resources','lib'))
from lumacube.catalog import CATEGORIES, category, parameters
from lumacube.providers import LibraryBrowse, LibraryEpisodes, TMDB

class CatalogTests(unittest.TestCase):
    def test_categories_and_japanese_animation_filters(self):
        self.assertEqual(list(CATEGORIES),['movies','series','cartoons','anime','cartoon_movies','anime_movies'])
        self.assertEqual(parameters('anime',2)['with_genres'],'16')
        self.assertEqual(parameters('anime',2)['with_origin_country'],'JP')
        self.assertEqual(parameters('anime',501)['page'],500)
        with self.assertRaises(ValueError): category('unknown')
    def test_tmdb_discover_category_maps_movies_and_series(self):
        data={'results':[{'id':12,'name':'Título','first_air_date':'2025-01-02'}]}
        with patch('lumacube.providers.get_json', return_value=data) as http:
            items=TMDB('key').fetch('discover/tv',parameters('anime',2),1)
        self.assertEqual((items[0]['title'],items[0]['kind'],items[0]['year']),('Título','tv','2025'))
        self.assertIn('with_origin_country=JP',http.call_args.args[1])
    def test_local_show_list_and_episode_playback(self):
        requests=[]
        def rpc(raw):
            req=json.loads(raw); requests.append(req)
            if req['method']=='VideoLibrary.GetTVShows':
                return json.dumps({'result':{'tvshows':[{'tvshowid':3,'title':'Anime title','genre':['Anime']},{'tvshowid':4,'title':'Drama','genre':['Drama']}], 'limits':{'end':2,'total':2}}})
            return json.dumps({'result':{'episodes':[{'title':'Pilot','season':1,'episode':2,'file':'smb://nas/pilot.mkv'}]}})
        cancel=threading.Event()
        rows=LibraryBrowse(rpc,'tv',1,'anime').search('',time.monotonic()+1,cancel)
        self.assertEqual(len(rows),1); self.assertEqual(rows[0]['tvshowid'],3)
        episodes=LibraryEpisodes(rpc,3).search('',time.monotonic()+1,cancel)
        self.assertEqual(episodes[0]['title'],'01x02 — Pilot'); self.assertEqual(episodes[0]['url'],'smb://nas/pilot.mkv')
        self.assertEqual(requests[1]['params']['tvshowid'],3)
    def test_local_page_detection_uses_unfiltered_results(self):
        def rpc(raw): return json.dumps({'result':{'tvshows':[], 'limits':{'end':100,'total':101}}})
        p=LibraryBrowse(rpc,'tv',1,'anime')
        self.assertEqual(p.search('',time.monotonic()+1,threading.Event()),[])
        self.assertTrue(p.has_more)
