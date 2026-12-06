import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'plugin.video.lumacube'/'resources'/'lib'))

class FakeListItem:
    def __init__(self,label='',path=''): self.label=label;self.path=path
    def setInfo(self,*args): pass
    def setArt(self,*args): pass
    def setProperty(self,*args): pass
    def addContextMenuItems(self,*args): pass

class UITests(unittest.TestCase):
    def test_details_show_has_seasons_and_watchlist_actions(self):
        calls=[]
        with tempfile.TemporaryDirectory() as profile:
            addon=types.SimpleNamespace(getAddonInfo=lambda _:profile,getSetting=lambda k:'a'*32 if k=='tmdb_key' else '')
            xbmc=types.ModuleType('xbmc');xbmc.Monitor=lambda:types.SimpleNamespace(abortRequested=lambda:False);xbmc.executeJSONRPC=lambda raw:'{}';xbmc.log=lambda *a:None;xbmc.LOGERROR=4;xbmc.LOGINFO=1
            gui=types.ModuleType('xbmcgui');gui.ListItem=FakeListItem
            gui.DialogProgress=lambda:types.SimpleNamespace(create=lambda *a:None,iscanceled=lambda:False,close=lambda:None)
            gui.Dialog=lambda:types.SimpleNamespace(notification=lambda *a:None)
            plugin=types.ModuleType('xbmcplugin');plugin.addDirectoryItem=lambda handle,url,item,folder: calls.append((item.label,url,folder));plugin.endOfDirectory=lambda *a,**kw:None
            addonmod=types.ModuleType('xbmcaddon');addonmod.Addon=lambda:addon
            vfs=types.ModuleType('xbmcvfs');vfs.translatePath=lambda p:p
            item={'title':'Show','kind':'tv','tmdb_id':5}
            data={'name':'Show','seasons':[{'season_number':1,'name':'Temporada 1'}]}
            modules={'xbmc':xbmc,'xbmcgui':gui,'xbmcplugin':plugin,'xbmcaddon':addonmod,'xbmcvfs':vfs}
            with patch.dict(sys.modules,modules),patch.object(sys,'argv',['plugin://test','1','?'+urlencode({'action':'details','data':json.dumps(item)})]),patch('lumacube.media.get_json',return_value=data):
                runpy.run_path(str(ROOT/'plugin.video.lumacube'/'default.py'))
            labels=[x[0] for x in calls]
            self.assertIn('Temporada 1',labels)
            self.assertIn('Añadir a lista pendiente de Trakt',labels)
            self.assertIn('Información: Show',labels)

class ServiceTests(unittest.TestCase):
    def test_service_waits_until_duration_known_before_resuming(self):
        import time
        with tempfile.TemporaryDirectory() as profile:
            class Player:
                def __init__(self): self.total=0;self.seeked=None
                def getTotalTime(self): return self.total
                def seekTime(self,x): self.seeked=x
            xbmc=types.ModuleType('xbmc');xbmc.Player=Player;xbmc.Monitor=lambda:types.SimpleNamespace(waitForAbort=lambda _:True);xbmc.log=lambda *a:None;xbmc.LOGWARNING=2
            props={'LumaCube.pending':json.dumps({'created':time.time(),'item':{'kind':'movie','tmdb_id':1,'resume_percent':50}})}
            window=types.SimpleNamespace(getProperty=lambda k:props.get(k,''),clearProperty=lambda k:props.pop(k,None))
            gui=types.ModuleType('xbmcgui');gui.Window=lambda _:window
            addonmod=types.ModuleType('xbmcaddon');addonmod.Addon=lambda:types.SimpleNamespace(getAddonInfo=lambda _:profile,getSetting=lambda _:'false')
            vfs=types.ModuleType('xbmcvfs');vfs.translatePath=lambda p:p
            with patch.dict(sys.modules,{'xbmc':xbmc,'xbmcgui':gui,'xbmcaddon':addonmod,'xbmcvfs':vfs}):
                ns=runpy.run_path(str(ROOT/'plugin.video.lumacube'/'service.py'))
                tracker=ns['player'];tracker.onAVStarted()
                self.assertEqual(tracker.pending_resume,50)
                tracker.total=200;tracker.resume_if_ready()
                self.assertEqual(tracker.seeked,100);self.assertEqual(tracker.pending_resume,0)

class DebridUITests(unittest.TestCase):
    def test_search_results_hide_links_from_kodi_plugin_urls(self):
        calls=[];props={}
        with tempfile.TemporaryDirectory() as profile:
            addon=types.SimpleNamespace(getAddonInfo=lambda _:profile,getSetting=lambda k:'a'*32 if k=='tmdb_key' else '')
            xbmc=types.ModuleType('xbmc');xbmc.Monitor=lambda:types.SimpleNamespace(abortRequested=lambda:False);xbmc.executeJSONRPC=lambda raw:'{}';xbmc.log=lambda *a:None;xbmc.LOGERROR=4;xbmc.LOGINFO=1
            gui=types.ModuleType('xbmcgui');gui.ListItem=FakeListItem
            gui.DialogProgress=lambda:types.SimpleNamespace(create=lambda *a:None,iscanceled=lambda:False,close=lambda:None)
            gui.Dialog=lambda:types.SimpleNamespace(notification=lambda *a:None)
            gui.Window=lambda _:types.SimpleNamespace(getProperty=lambda k:props.get(k,''),setProperty=lambda k,v:props.__setitem__(k,v),clearProperty=lambda k:props.pop(k,None))
            plugin=types.ModuleType('xbmcplugin');plugin.addDirectoryItem=lambda handle,url,item,folder: calls.append((item.label,url,folder));plugin.endOfDirectory=lambda *a,**kw:None
            addonmod=types.ModuleType('xbmcaddon');addonmod.Addon=lambda:addon
            vfs=types.ModuleType('xbmcvfs');vfs.translatePath=lambda p:p
            item={'title':'Film','kind':'movie','tmdb_id':5}
            data={'title':'Film','credits':{'cast':[]}}
            found={'title':'Film.mkv','url':'https://secret.test/private','service':'alldebrid','direct':False,'provider':'alldebrid'}
            modules={'xbmc':xbmc,'xbmcgui':gui,'xbmcplugin':plugin,'xbmcaddon':addonmod,'xbmcvfs':vfs}
            with patch.dict(sys.modules,modules),patch.object(sys,'argv',['plugin://test','1','?'+urlencode({'action':'details','data':json.dumps(item)})]),patch('lumacube.media.get_json',return_value=data),patch('lumacube.accounts.Secrets.get',return_value={'access_token':'x'}),patch('lumacube.debrid_search.DebridAccountSearch.search',return_value=[found]):
                runpy.run_path(str(ROOT/'plugin.video.lumacube'/'default.py'))
            results=[x for x in calls if x[0].startswith('[AllDebrid]')]
            self.assertEqual(len(results),1)
            self.assertNotIn('secret.test',results[0][1]);self.assertTrue(any('secret.test' in value for value in props.values()))
