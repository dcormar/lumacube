"""Metadata and authorized link handling independent of Kodi UI."""
import time
import urllib.parse
from .http import get_json
from .accounts import AccountError, access_token

class Metadata:
    def __init__(self, key, language='es-ES'):
        self.key, self.language = key, language
    def get(self, path, deadline, extra=None):
        if not self.key: raise AccountError('Configura primero la clave TMDB')
        params = dict(extra or {}, api_key=self.key, language=self.language)
        return get_json('api.themoviedb.org', '/3/'+path+'?'+urllib.parse.urlencode(params), max(.1,deadline-time.monotonic()))
    def details(self, kind, id_, deadline):
        if kind not in ('movie','tv'): raise ValueError('Tipo inválido')
        obj=self.get('%s/%s' % (kind,int(id_)),deadline,{'append_to_response':'credits'})
        return {'title':obj.get('title') or obj.get('name') or '', 'original_title':obj.get('original_title') or obj.get('original_name') or '', 'plot':obj.get('overview',''),
                'year':(obj.get('release_date') or obj.get('first_air_date') or '')[:4],
                'runtime':obj.get('runtime') or (obj.get('episode_run_time') or [0])[0],
                'cast':[x.get('name','') for x in obj.get('credits',{}).get('cast',[])[:8]],
                'seasons':[{'number':s['season_number'], 'name':s.get('name','Temporada %s' % s['season_number'])} for s in obj.get('seasons',[]) if s.get('season_number',-1)>0],
                'poster':'https://image.tmdb.org/t/p/w342'+obj['poster_path'] if obj.get('poster_path') else ''}
    def episodes(self, id_, season, deadline):
        data=self.get('tv/%s/season/%s' % (int(id_),int(season)),deadline)
        return [{'kind':'episode','tmdb_id':x['id'],'show_tmdb_id':int(id_), 'season':int(x.get('season_number',season)),
                 'episode':int(x.get('episode_number',0)), 'title':x.get('name') or 'Episodio %s' % x.get('episode_number',0),
                 'plot':x.get('overview',''), 'year':(x.get('air_date') or '')[:4],
                 'poster':'https://image.tmdb.org/t/p/w342'+x['still_path'] if x.get('still_path') else ''} for x in data.get('episodes',[]) if x.get('id')]

def resolve_link(service, link, transport, secrets):
    parsed=urllib.parse.urlsplit(link)
    if parsed.scheme not in ('http','https') or not parsed.netloc: raise AccountError('Introduce un enlace HTTP o HTTPS válido')
    if service not in ('alldebrid','realdebrid'): raise AccountError('Servicio no compatible')
    token=access_token(service,transport,secrets)
    headers={'Authorization':'Bearer '+token}
    url={'alldebrid':'https://api.alldebrid.com/v4/link/unlock', 'realdebrid':'https://api.real-debrid.com/rest/1.0/unrestrict/link'}[service]
    result=transport.request('POST',url,{'link':link},headers=headers,form=True)
    if service=='alldebrid':
        if result.get('status')!='success': raise AccountError('AllDebrid no ha podido resolver el enlace')
        result=result.get('data',{})
        if result.get('delayed'): raise AccountError('AllDebrid está preparando el enlace; vuelve a intentarlo más tarde')
        url=result.get('link','')
    else: url=result.get('download','')
    parsed=urllib.parse.urlsplit(url)
    if parsed.scheme not in ('http','https') or not parsed.netloc: raise AccountError('El servicio no devolvió un enlace reproducible')
    return url

def trakt_object(item):
    kind=item.get('kind')
    if kind not in ('movie','tv','episode') or not item.get('tmdb_id'): raise AccountError('El título no tiene identificador compatible con Trakt')
    key={'movie':'movies','tv':'shows','episode':'episodes'}[kind]
    return {key:[{'ids':{'tmdb':int(item['tmdb_id'])}}]}

def trakt_write(action,item,transport,secrets):
    paths={'watchlist_add':'sync/watchlist','watchlist_remove':'sync/watchlist/remove','watched':'sync/history'}
    if action not in paths: raise AccountError('Acción no compatible')
    if action=='watched' and item.get('kind')=='tv': raise AccountError('Selecciona un episodio para marcarlo como visto')
    headers={'Authorization':'Bearer '+access_token('trakt',transport,secrets), 'trakt-api-key':secrets.get('trakt')['client_id'], 'trakt-api-version':'2'}
    result=transport.request('POST','https://api.trakt.tv/'+paths[action],trakt_object(item),headers=headers)
    not_found=result.get('not_found',{})
    if any(not_found.values()): raise AccountError('Trakt no ha encontrado el título')
    return result

def trakt_scrobble(action,item,progress,transport,secrets):
    if action not in ('start','pause','stop') or item.get('kind') not in ('movie','episode'): return
    objects=trakt_object(item)
    key='movie' if item['kind']=='movie' else 'episode'
    data={key:objects[key+'s'][0], 'progress':max(0,min(100,float(progress)))}
    headers={'Authorization':'Bearer '+access_token('trakt',transport,secrets), 'trakt-api-key':secrets.get('trakt')['client_id'], 'trakt-api-version':'2'}
    transport.request('POST','https://api.trakt.tv/scrobble/'+action,data,headers=headers)
