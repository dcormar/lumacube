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
