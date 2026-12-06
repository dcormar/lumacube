"""Provider contract: search(query, monotonic deadline, cancellation Event)."""
import json
import threading
import time
import urllib.parse
from .http import get_json

class TMDB:
    id = 'tmdb'
    def __init__(self, key, language='es-ES'):
        self.key, self.language = key, language
    def fetch(self, path, params, timeout):
        if not self.key: return []
        params = dict(params, api_key=self.key, language=self.language)
        data = get_json('api.themoviedb.org', '/3/' + path + '?' + urllib.parse.urlencode(params), timeout)
        return [self.convert(x) for x in data.get('results', []) if x.get('media_type', 'movie' if path.startswith('movie/') else 'tv') in ('movie','tv')]
    @staticmethod
    def convert(x):
        kind = x.get('media_type') or ('movie' if 'title' in x else 'tv')
        return {'title': x.get('title') or x.get('name') or '', 'kind': kind, 'tmdb_id': x['id'], 'year': (x.get('release_date') or x.get('first_air_date') or '')[:4], 'plot': x.get('overview', ''), 'poster': 'https://image.tmdb.org/t/p/w342' + x['poster_path'] if x.get('poster_path') else '', 'provider': 'tmdb'}
    def search(self, query, deadline, cancelled):
        if cancelled.is_set(): return []
        return self.fetch('search/multi', {'query':query, 'include_adult':'false'}, deadline-time.monotonic())
    def popular(self, kind, page=1):
        return self.fetch(kind + '/popular', {'page': page}, 6)

class KodiLibrary:
    id = 'kodi_library'
    def __init__(self, rpc): self.rpc = rpc
    def search(self, query, deadline, cancelled):
        rows = []
        for method, key, kind in [('VideoLibrary.GetMovies','movies','movie'), ('VideoLibrary.GetEpisodes','episodes','episode')]:
            if cancelled.is_set() or time.monotonic() >= deadline: break
            payload = {'jsonrpc':'2.0','id':1,'method':method,'params':{'filter':{'field':'title','operator':'contains','value':query},'properties':['file','title','year','plot','thumbnail'], 'limits':{'start':0,'end':100}}}
            data = json.loads(self.rpc(json.dumps(payload)))
            if data.get('error'): raise RuntimeError('Kodi JSON-RPC error')
            for x in data.get('result',{}).get(key,[]):
                if x.get('file'):
                    rows.append({'title':x.get('title') or x.get('label',''), 'year':x.get('year',''), 'kind':kind, 'plot':x.get('plot',''), 'poster':x.get('thumbnail',''), 'url':x['file'], 'provider':'Biblioteca Kodi'})
        return rows

class LibraryBrowse:
    id = 'kodi_library_browse'
    def __init__(self, rpc, kind, page=1, category=''):
        self.rpc, self.kind, self.page, self.category = rpc, kind, page, category
        self.has_more = False
    def search(self, query, deadline, cancelled):
        if cancelled.is_set(): return []
        is_movie = self.kind == 'movie'
        method = 'VideoLibrary.GetMovies' if is_movie else 'VideoLibrary.GetTVShows'
        key = 'movies' if is_movie else 'tvshows'
        params = {'properties':['title','year','plot','thumbnail','genre'] + (['file'] if is_movie else []),
                  'sort':{'method':'title','order':'ascending'},
                  'limits':{'start':(self.page-1)*100,'end':self.page*100}}
        result = json.loads(self.rpc(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params})))
        if result.get('error'): raise RuntimeError('Kodi JSON-RPC error')
        rows = []
        container = result.get('result',{})
        entries = container.get(key,[])
        limits = container.get('limits',{})
        self.has_more = limits.get('end', self.page*100) < limits.get('total', 0)
        for entry in entries:
            genres = ' '.join(entry.get('genre') or []).casefold()
            if self.category in ('cartoons','cartoon_movies') and not any(g in genres for g in ('animation','animación','animacion','anime')): continue
            if self.category in ('anime','anime_movies') and 'anime' not in genres: continue
            row={'title':entry.get('title') or entry.get('label',''), 'year':entry.get('year') or '',
                 'kind':self.kind, 'plot':entry.get('plot',''), 'poster':entry.get('thumbnail',''), 'provider':'Biblioteca Kodi'}
            if is_movie:
                if not entry.get('file'): continue
                row['url']=entry['file']
            else: row['tvshowid']=entry['tvshowid']
            rows.append(row)
        return rows

class LibraryEpisodes:
    id = 'kodi_library_episodes'
    def __init__(self, rpc, tvshowid): self.rpc, self.tvshowid = rpc, int(tvshowid)
    def search(self, query, deadline, cancelled):
        if cancelled.is_set(): return []
        params={'tvshowid':self.tvshowid,'properties':['file','title','season','episode','plot','thumbnail'],
                'sort':{'method':'episode','order':'ascending'}, 'limits':{'start':0,'end':500}}
        result=json.loads(self.rpc(json.dumps({'jsonrpc':'2.0','id':1,'method':'VideoLibrary.GetEpisodes','params':params})))
        if result.get('error'): raise RuntimeError('Kodi JSON-RPC error')
        return [{'title':'%02dx%02d — %s' % (x.get('season',0),x.get('episode',0),x.get('title') or x.get('label','')),
                 'kind':'episode','plot':x.get('plot',''),'poster':x.get('thumbnail',''), 'url':x['file'],
                 'provider':'Biblioteca Kodi'} for x in result.get('result',{}).get('episodes',[]) if x.get('file')]

class Simulated:
    def __init__(self, id_, delay, rows=None, fail=False, cooperative=True):
        self.id,self.delay,self.rows,self.fail,self.cooperative=id_,delay,rows or [],fail,cooperative
    def search(self, query, deadline, cancelled):
        end = time.monotonic()+self.delay
        while time.monotonic()<end:
            if self.cooperative and (cancelled.is_set() or time.monotonic()>=deadline): return []
            time.sleep(min(.01, max(0,end-time.monotonic())))
        if self.fail: raise RuntimeError('simulated failure')
        return self.rows

class LibraryTitleMatch:
    id = 'kodi_title_match'
    def __init__(self,rpc,item): self.rpc,self.item=rpc,item
    def call(self,method,params):
        data=json.loads(self.rpc(json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params})))
        if data.get('error'): raise RuntimeError('Kodi JSON-RPC error')
        return data.get('result',{})
    def search(self,query,deadline,cancelled):
        item=self.item
        if cancelled.is_set(): return []
        if item.get('kind')=='movie':
            params={'filter':{'field':'title','operator':'contains','value':item['title']}, 'properties':['file','title','year','plot','thumbnail'], 'limits':{'start':0,'end':100}}
            entries=self.call('VideoLibrary.GetMovies',params).get('movies',[])
            title=item['title'].casefold().strip()
            entries=[x for x in entries if (x.get('title') or x.get('label','')).casefold().strip()==title and (not item.get('year') or not x.get('year') or str(x['year'])==str(item['year']))]
        else:
            show_title=item.get('show_title','')
            if not show_title or item.get('season') is None or item.get('episode') is None: return []
            params={'filter':{'field':'title','operator':'contains','value':show_title},'properties':['title'],'limits':{'start':0,'end':50}}
            shows=self.call('VideoLibrary.GetTVShows',params).get('tvshows',[])
            entries=[]
            for show in shows:
                if cancelled.is_set() or time.monotonic()>=deadline: break
                if (show.get('title') or show.get('label','')).casefold().strip()!=show_title.casefold().strip(): continue
                params={'tvshowid':show['tvshowid'],'season':int(item['season']),'properties':['file','title','episode','season','plot','thumbnail'],'limits':{'start':0,'end':500}}
                entries.extend(x for x in self.call('VideoLibrary.GetEpisodes',params).get('episodes',[]) if int(x.get('episode',-1))==int(item['episode']))
        rows=[]
        for entry in entries:
            if not entry.get('file'): continue
            row=dict(item,url=entry['file'],provider='Biblioteca Kodi',plot=entry.get('plot') or item.get('plot',''),poster=entry.get('thumbnail') or item.get('poster',''))
            rows.append(row)
        return rows
