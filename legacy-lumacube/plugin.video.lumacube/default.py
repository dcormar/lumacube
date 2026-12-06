import json
import os
import sys
import urllib.parse
import queue
import threading
import time
import uuid

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'resources', 'lib'))
from lumacube.engine import SearchEngine
from lumacube.providers import KodiLibrary, LibraryBrowse, LibraryEpisodes, LibraryTitleMatch, TMDB
from lumacube.catalog import CATEGORIES, GROUPS, category, catalog_request
from lumacube.config import tmdb_key
from lumacube.media import Metadata, resolve_link, trakt_write
from lumacube.debrid_search import DebridAccountSearch, source_label
from lumacube.store import Store
from lumacube.accounts import Secrets, Transport, AccountError, Cancelled, authenticate, account_status, trakt_watchlist, trakt_playback

ADDON = xbmcaddon.Addon()
HANDLE = int(sys.argv[1])
BASE = sys.argv[0]
PARAM = dict(urllib.parse.parse_qsl(sys.argv[2].lstrip('?')))
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo('profile'))
os.makedirs(PROFILE, exist_ok=True)
STORE = Store(os.path.join(PROFILE, 'lumacube.sqlite'))
SECRETS = Secrets(PROFILE)
TM = TMDB(tmdb_key(os.path.dirname(__file__), ADDON.getSetting('tmdb_key')), ADDON.getSetting('language') or 'es-ES')

def number(key, default, low, high):
    try: return max(low, min(high, int(ADDON.getSetting(key))))
    except (ValueError, TypeError): return default

def url(action, **params): return BASE + '?' + urllib.parse.urlencode(dict(action=action, **params))
def menu(title, action, **params):
    xbmcplugin.addDirectoryItem(HANDLE, url(action, **params), xbmcgui.ListItem(label=title), True)

def add_item(item):
    title = item.get('title', '')
    label = title + (' (%s)' % item['year'] if item.get('year') else '')
    li = xbmcgui.ListItem(label=label)
    li.setInfo('video', {'title':title, 'plot':item.get('plot',''), 'year':int(item['year']) if str(item.get('year','')).isdigit() else 0})
    if item.get('poster'): li.setArt({'thumb':item['poster'], 'poster':item['poster']})
    encoded = json.dumps(item, ensure_ascii=False, separators=(',',':'))
    ident = ('tmdb:%s:%s' % (item.get('kind'),item['tmdb_id'])) if item.get('tmdb_id') else item.get('url',title)
    fav_url = url('save', id=ident, data=encoded)
    del_url = url('remove', id=ident)
    li.addContextMenuItems([('Añadir a favoritos', 'RunPlugin(%s)' % fav_url), ('Quitar de favoritos', 'RunPlugin(%s)' % del_url)])
    if item.get('url'):
        li.setProperty('IsPlayable','true')
        target = url('play', data=encoded)
        folder = False
    elif item.get('tvshowid') is not None:
        target = url('library_episodes', tvshowid=str(item['tvshowid']))
        folder = True
    elif item.get('tmdb_id') and item.get('kind') in ('movie','tv','episode'):
        target = url('details', data=encoded)
        folder = True
    else:
        target = url('sources', query=title)
        folder = True
    xbmcplugin.addDirectoryItem(HANDLE, target, li, folder)

def cached(key, loader):
    value = STORE.get(key)
    if value is not None: return value
    value = loader()
    STORE.put(key, value, number('cache_minutes',60,1,10080)*60)
    return value

def run_search(query, catalog=True):
    if not query: return
    cache_key = 'search:%s:%s:%s:%s' % (catalog, bool(TM.key), TM.language, query.casefold())
    existing = STORE.get(cache_key)
    if existing is not None:
        for item in existing: add_item(item)
        return
    providers = [KodiLibrary(xbmc.executeJSONRPC)]
    if catalog and TM.key: providers.append(TM)
    dialog = xbmcgui.DialogProgress()
    dialog.create('LumaCube', 'Buscando… Pulsa Atrás para cancelar')
    monitor = xbmc.Monitor()
    engine = SearchEngine(providers, STORE, number('workers',4,1,12), number('provider_timeout',4,1,60), number('global_timeout',8,1,120))
    def cancelled():
        return dialog.iscanceled() or monitor.abortRequested()
    def emit(item):
        add_item(item)
        dialog.update(0, 'Buscando: ' + query)
    try:
        rows, report = engine.search(query, cancel=cancelled, on_result=emit)
        if not report['cancelled'] and not report['unstarted'] and len(report['providers']) == len(providers) and all(x['status'] == 'ok' for x in report['providers'].values()):
            STORE.put(cache_key, rows, min(300, number('cache_minutes',60,1,10080)*60))
        xbmc.log('[LumaCube] ' + json.dumps(report), xbmc.LOGINFO)
        if not TM.key and catalog: xbmcgui.Dialog().notification('LumaCube', 'Sin TMDB: solo se ha buscado en tu biblioteca de Kodi')
    finally: dialog.close()

def list_provider(provider, cache_key=None, add_next=None):
    cached_rows = STORE.get(cache_key) if cache_key else None
    if cached_rows is not None:
        for item in cached_rows: add_item(item)
        if add_next and len(cached_rows) >= 20: add_next()
        return
    dialog=xbmcgui.DialogProgress()
    dialog.create('LumaCube', 'Cargando catálogo… Pulsa Atrás para cancelar')
    monitor=xbmc.Monitor()
    engine=SearchEngine([provider], STORE, 1, number('provider_timeout',4,1,60), number('global_timeout',8,1,120))
    try:
        rows, report=engine.search('', cancel=lambda: dialog.iscanceled() or monitor.abortRequested(), on_result=add_item)
        if not report['cancelled'] and report['providers'].get(provider.id,{}).get('status') == 'ok':
            if cache_key: STORE.put(cache_key, rows, number('cache_minutes',60,1,10080)*60)
            if add_next and (getattr(provider, 'has_more', False) or (cache_key and len(rows) >= 20)): add_next()
            if not rows: xbmcgui.Dialog().notification('LumaCube', 'No se encontraron títulos')
        elif not report['cancelled']:
            xbmcgui.Dialog().notification('LumaCube', 'No se pudo cargar el catálogo')
    finally: dialog.close()

def list_category(id_, page, view="popular"):
    spec=category(id_)
    if not TM.key:
        if page == 1:
            xbmcgui.Dialog().notification('LumaCube', 'Mostrando tu biblioteca de Kodi')
        provider=LibraryBrowse(xbmc.executeJSONRPC,spec['kind'],page,id_)
        # Local genre classification uses Kodi's own labels, not TMDB.
        list_provider(provider, add_next=lambda: menu('Página siguiente', 'category', category=id_, page=str(page+1)))
        return
    class CategoryProvider:
        id='tmdb_catalog'
        def search(self, query, deadline, cancelled):
            if cancelled.is_set(): return []
            path,params=catalog_request(id_,page,view)
            return TM.fetch(path,params, deadline-time.monotonic())
    def next_page():
        if page < 500: menu('Página siguiente', 'category', category=id_, page=str(page+1),view=view)
    list_provider(CategoryProvider(), 'category:%s:%s:%s:%s' % (id_,view,page,TM.language), next_page)

def run_task(title, task):
    events=queue.Queue(maxsize=1); cancel=threading.Event()
    def work():
        try: events.put((True,task()))
        except Exception as exc: events.put((False,exc))
    threading.Thread(target=work,daemon=True).start()
    dlg=xbmcgui.DialogProgress();dlg.create('LumaCube',title)
    monitor=xbmc.Monitor();deadline=time.monotonic()+number('global_timeout',8,1,120)
    try:
        while not dlg.iscanceled() and not monitor.abortRequested() and time.monotonic()<deadline:
            try: ok, value=events.get(timeout=.1)
            except queue.Empty: continue
            if ok: return value
            xbmcgui.Dialog().notification('LumaCube', str(value) if isinstance(value,AccountError) else 'No se pudo completar la operación')
            return None
        if time.monotonic()>=deadline: xbmcgui.Dialog().notification('LumaCube','Tiempo de espera agotado')
        return None
    finally: cancel.set();dlg.close()

def item_param(item): return json.dumps(item,ensure_ascii=False,separators=(',',':'))
def add_action(label,action,item,**params): menu(label,action,data=item_param(item),**params)

def search_debrid(item):
    scopes={'alldebrid':('saved','magnets'),'realdebrid':('downloads','torrents')}
    providers=[DebridAccountSearch(service,item,SECRETS,scope=scope) for service in ('alldebrid','realdebrid') if SECRETS.get(service) for scope in scopes[service]]
    if not providers: return
    window=xbmcgui.Window(10000)
    try: refs=json.loads(window.getProperty('LumaCube.source_refs') or '[]')
    except (ValueError,TypeError): refs=[]
    for old in refs:
        if isinstance(old,str) and len(old)==32: window.clearProperty('LumaCube.source.'+old)
    refs=[]
    dialog=xbmcgui.DialogProgress();dialog.create('LumaCube','Buscando en tus cuentas Debrid…')
    monitor=xbmc.Monitor()
    workers=number('workers',4,1,12)
    provider_timeout=number('provider_timeout',4,1,60)
    global_timeout=number('global_timeout',8,1,120)
    end=time.monotonic()+global_timeout
    def emit(source):
        ref=uuid.uuid4().hex;refs.append(ref)
        window.setProperty('LumaCube.source.'+ref,json.dumps(source))
        label=source_label(source['service'], source['title'])
        menu(label,'play_debrid',ref=ref,data=item_param(item))
    try:
        cancelled=lambda:dialog.iscanceled() or monitor.abortRequested()
        engine=SearchEngine(providers,STORE,workers,provider_timeout,max(.05,end-time.monotonic()))
        rows,report=engine.search(item.get('title',''),cancel=cancelled,on_result=emit)
        window.setProperty('LumaCube.source_refs',json.dumps(refs))
        statuses=[x['status'] for x in report['providers'].values()]
        if not report['cancelled']:
            if any(status!='ok' for status in statuses) or report['unstarted'] or len(statuses)<len(providers):
                xbmcgui.Dialog().notification('LumaCube','No se han podido consultar todas las cuentas Debrid')
            elif not rows: xbmcgui.Dialog().notification('LumaCube','Sin coincidencias en tus cuentas Debrid')
    finally: dialog.close()

def play_found_debrid(ref,item):
    if not isinstance(ref,str) or len(ref)!=32 or any(c not in '0123456789abcdef' for c in ref): return
    window=xbmcgui.Window(10000);key='LumaCube.source.'+ref
    try: source=json.loads(window.getProperty(key))
    except (ValueError,TypeError):
        xbmcgui.Dialog().notification('LumaCube','La búsqueda ha caducado; vuelve a abrir la ficha')
        return
    if source.get('service') not in ('alldebrid','realdebrid'): return
    if source.get('direct'):
        result=source.get('url','')
    else:
        result=run_task('Preparando reproducción',lambda:resolve_link(source['service'],source['url'],Transport(),SECRETS))
    if not result: return
    from urllib.parse import urlsplit
    parsed=urlsplit(result)
    if parsed.scheme not in ('http','https') or not parsed.netloc: return
    safe_item={k:v for k,v in item.items() if k not in ('url','link')}
    STORE.save('history','tmdb:%s:%s' % (item.get('kind'),item.get('tmdb_id')),safe_item)
    window.setProperty('LumaCube.pending',json.dumps({'created':time.time(),'item':safe_item}))
    li=xbmcgui.ListItem(label=item.get('title',''),path=result)
    li.setInfo('video',{'title':item.get('title',''),'plot':item.get('plot','')})
    xbmc.Player().play(result,li)

def show_details(item):
    kind=item.get('kind')
    if kind in ('movie','tv'):
        cache_key='detail:%s:%s:%s' % (kind,item['tmdb_id'],TM.language)
        detail=STORE.get(cache_key)
        if detail is None:
            detail=run_task('Cargando ficha',lambda: Metadata(TM.key,TM.language).details(kind,item['tmdb_id'],time.monotonic()+number('provider_timeout',4,1,60)))
            if detail is None: return
            STORE.put(cache_key,detail,number('cache_minutes',60,1,10080)*60)
        item.update({k:v for k,v in detail.items() if k != 'seasons' and v})
        plot=item.get('plot','')
        if detail.get('cast'): plot += '\nReparto: '+', '.join(detail['cast'])
        info=xbmcgui.ListItem(label='Información: '+item['title'])
        info.setInfo('video',{'title':item['title'],'plot':plot,'duration':int(detail.get('runtime',0) or 0)*60})
        if item.get('poster'): info.setArt({'thumb':item['poster'],'poster':item['poster']})
        xbmcplugin.addDirectoryItem(HANDLE,url('info',data=item_param(item)),info,False)
        if kind=='tv':
            for season in detail.get('seasons',[]):
                add_action(season['name'], 'season', item, season=str(season['number']))
    if kind in ('movie','episode'):
        add_action('Buscar en biblioteca Kodi', 'sources_item', item)
        add_action('Reproducir enlace autorizado con Debrid', 'manual_play', item)
        add_action('Marcar como visto en Trakt', 'trakt_action', item, operation='watched')
    add_action('Añadir a lista pendiente de Trakt', 'trakt_action', item, operation='watchlist_add')
    add_action('Quitar de lista pendiente de Trakt', 'trakt_action', item, operation='watchlist_remove')
    ident='tmdb:%s:%s' % (kind,item['tmdb_id'])
    menu('Añadir a favoritos', 'save', id=ident, data=item_param(item))
    if kind in ('movie','episode'): search_debrid(item)

def show_season(show,season):
    key='season:%s:%s:%s' % (show['tmdb_id'],season,TM.language)
    episodes=STORE.get(key)
    if episodes is None:
        episodes=run_task('Cargando episodios',lambda: Metadata(TM.key,TM.language).episodes(show['tmdb_id'],season,time.monotonic()+number('provider_timeout',4,1,60)))
        if episodes is None: return
        STORE.put(key,episodes,number('cache_minutes',60,1,10080)*60)
    for item in episodes:
        item['show_title']=show['title']
        item['show_original_title']=show.get('original_title','')
        add_item(item)

def play_authorized(item):
    choices=[(name,service) for name,service in [('Real-Debrid','realdebrid'),('AllDebrid','alldebrid')] if SECRETS.get(service)]
    if not choices: xbmcgui.Dialog().ok('LumaCube','Vincula primero una cuenta Debrid en Cuentas y servicios.'); return
    choice=xbmcgui.Dialog().select('Selecciona el servicio', [x[0] for x in choices])
    if choice<0: return
    link=xbmcgui.Dialog().input('Enlace autorizado HTTP/HTTPS')
    if not link: return
    result=run_task('Preparando reproducción',lambda: resolve_link(choices[choice][1],link,Transport(),SECRETS))
    if not result: return
    safe_item={k:v for k,v in item.items() if k not in ('url','link')}
    STORE.save('history','tmdb:%s:%s' % (item.get('kind'),item.get('tmdb_id')),safe_item)
    xbmcgui.Window(10000).setProperty('LumaCube.pending',json.dumps({'created':time.time(),'item':safe_item}))
    li=xbmcgui.ListItem(label=item.get('title',''),path=result)
    li.setInfo('video',{'title':item.get('title',''),'plot':item.get('plot','')})
    xbmc.Player().play(result,li)

def account_task(service, operation):
    if service not in ('alldebrid', 'realdebrid', 'trakt'): return
    events = queue.Queue()
    cancelled = threading.Event()
    dialog = xbmcgui.DialogProgress()
    dialog.create('LumaCube', 'Conectando con el servicio…')
    def work():
        try:
            if operation == 'connect':
                authenticate(service, Transport(), SECRETS, cancelled,
                             lambda link, code, expiry: events.put(('code', (link,code,expiry))),
                             ADDON.getSetting('trakt_client_id').strip())
                if not cancelled.is_set(): events.put(('success', 'Cuenta conectada'))
            elif operation in ('watchlist','playback'):
                items = (trakt_watchlist if operation == 'watchlist' else trakt_playback)(Transport(), SECRETS)
                if not cancelled.is_set(): events.put(('items', items))
            else:
                info = account_status(service, Transport(), SECRETS)
                if not cancelled.is_set(): events.put(('success', ', '.join('%s: %s' % (k,v) for k,v in info.items())))
        except Cancelled: pass
        except AccountError as error:
            if not cancelled.is_set(): events.put(('error', str(error)))
        except Exception:
            if not cancelled.is_set(): events.put(('error', 'Respuesta inesperada del servicio'))
    thread = threading.Thread(target=work, daemon=True, name='account-operation')
    thread.start()
    monitor = xbmc.Monitor()
    outcome = None
    try:
        while not monitor.abortRequested() and not dialog.iscanceled():
            try:
                kind, payload = events.get(timeout=.1)
            except queue.Empty: continue
            if kind == 'code':
                link, code, expiry = payload
                dialog.update(0, 'Abre %s\nIntroduce el código: %s\nPulsa Atrás para cancelar.' % (link,code))
            else:
                outcome = (kind,payload)
                break
    finally:
        cancelled.set()
        dialog.close()
    if outcome:
        if outcome[0] == 'items':
            for item in outcome[1]: add_item(item)
        else: xbmcgui.Dialog().ok('LumaCube — ' + service, outcome[1])

def credits():
    class CreditsWindow(xbmcgui.WindowDialog):
        def onAction(self, action):
            if action.getId() in (9,10,92,110): self.close()
    window = CreditsWindow()
    window.addControl(xbmcgui.ControlImage(100, 100, 220, 80, os.path.join(os.path.dirname(__file__), 'resources','media','tmdb-logo.svg'), aspectRatio=2))
    window.addControl(xbmcgui.ControlLabel(100, 210, 1050, 60, 'This product uses the TMDB API but is not endorsed or certified by TMDB.'))
    window.addControl(xbmcgui.ControlLabel(100, 280, 1000, 60, 'https://www.themoviedb.org'))
    window.doModal()
    del window

def run():
    action = PARAM.get('action','home')
    if action == 'home':
        menu('Buscar películas y series', 'search')
        for id_, label in GROUPS.items():
            menu(label, 'category_group', group=id_)
        menu('Favoritos', 'saved', kind='favorite')
        menu('Historial', 'saved', kind='history')
        menu('Lista pendiente de Trakt', 'trakt_watchlist')
        menu('Continuar viendo (Trakt)', 'trakt_playback')
        menu('Cuentas y servicios', 'accounts')
        if not TM.key: menu('Configurar clave TMDB', 'settings')
        menu('Ajustes', 'settings')
        menu('Acerca de y créditos', 'about')
    elif action == 'settings': ADDON.openSettings()
    elif action == 'about': credits()
    elif action == 'accounts':
        for name, service in [('AllDebrid','alldebrid'),('Real-Debrid','realdebrid'),('Trakt','trakt')]:
            menu(name + (' — conectada' if SECRETS.get(service) else ' — sin conectar'), 'account', service=service)
    elif action == 'account':
        service = PARAM.get('service','')
        if service in ('alldebrid','realdebrid','trakt'):
            menu('Vincular cuenta', 'account_connect', service=service)
            menu('Consultar estado de la cuenta', 'account_status', service=service)
            menu('Desconectar de este dispositivo', 'account_disconnect', service=service)
    elif action == 'trakt_watchlist': account_task('trakt','watchlist')
    elif action == 'trakt_playback': account_task('trakt','playback')
    elif action == 'account_connect': account_task(PARAM.get('service',''), 'connect')
    elif action == 'account_status': account_task(PARAM.get('service',''), 'status')
    elif action == 'account_disconnect':
        service=PARAM.get('service','')
        if service in ('alldebrid','realdebrid','trakt'):
            SECRETS.put(service,None)
            xbmcgui.Dialog().notification('LumaCube','Credenciales locales eliminadas')
    elif action == 'search':
        query = xbmcgui.Dialog().input('Buscar películas y series')
        if query: run_search(query)
    elif action == 'sources': run_search(PARAM.get('query',''), catalog=False)
    elif action == 'sources_item':
        item=json.loads(PARAM['data'])
        list_provider(LibraryTitleMatch(xbmc.executeJSONRPC,item))
    elif action == 'info':
        item=json.loads(PARAM['data']); xbmcgui.Dialog().textviewer(item.get('title','Información'),item.get('plot','Sin sinopsis disponible'))
    elif action == 'details': show_details(json.loads(PARAM['data']))
    elif action == 'season': show_season(json.loads(PARAM['data']), int(PARAM['season']))
    elif action == 'manual_play': play_authorized(json.loads(PARAM['data']))
    elif action == 'play_debrid': play_found_debrid(PARAM.get('ref',''),json.loads(PARAM['data']))
    elif action == 'trakt_action':
        item=json.loads(PARAM['data']); action_trakt=PARAM.get('operation','')
        result=run_task('Actualizando Trakt', lambda: trakt_write(action_trakt,item,Transport(),SECRETS))
        if result is not None: xbmcgui.Dialog().notification('LumaCube','Trakt actualizado')
    elif action == 'category_group':
        group=PARAM.get('group','')
        if group not in GROUPS: raise ValueError('Categoría desconocida')
        ids={'cartoons':['cartoons','cartoon_movies'],'anime':['anime','anime_movies']}.get(group,[group])
        for id_ in ids:
            prefix=(CATEGORIES[id_]['label']+' — ') if len(ids)>1 else ''
            if TM.key:
                for view,label in [('popular','Populares'),('top','Mejor valoradas'),('new','Novedades')]:
                    menu(prefix+label,'category',category=id_,page='1',view=view)
            else: menu(prefix+'Mi biblioteca','category',category=id_,page='1')
    elif action == 'category':
        id_ = PARAM.get('category','')
        if id_ not in CATEGORIES: raise ValueError('Categoría desconocida')
        try: page = max(1,min(500,int(PARAM.get('page','1'))))
        except ValueError: page = 1
        view=PARAM.get('view','popular')
        if view not in ('popular','top','new'): raise ValueError('Lista desconocida')
        list_category(id_, page, view)
    elif action == 'library_episodes':
        list_provider(LibraryEpisodes(xbmc.executeJSONRPC, PARAM.get('tvshowid','')))
    elif action == 'popular':
        if not TM.key:
            xbmcgui.Dialog().ok('LumaCube', 'Configura una clave API de TMDB en Ajustes.')
        else:
            kind = PARAM.get('kind','movie')
            if kind not in ('movie','tv'): return
            try: page = max(1,min(500,int(PARAM.get('page','1'))))
            except ValueError: page = 1
            key = 'popular:%s:%s:%s' % (kind, page, TM.language)
            rows = STORE.get(key)
            if rows is not None:
                for item in rows: add_item(item)
                menu('Página siguiente', 'popular', kind=kind, page=str(page+1))
            else:
                class PopularProvider:
                    id = 'tmdb_popular'
                    def search(self, query, deadline, cancelled):
                        return TM.fetch(kind + '/popular', {'page': page}, deadline - __import__('time').monotonic())
                dialog = xbmcgui.DialogProgress()
                dialog.create('LumaCube', 'Cargando catálogo…')
                try:
                    engine = SearchEngine([PopularProvider()], STORE, 1, number('provider_timeout',4,1,60), number('global_timeout',8,1,120))
                    rows, report = engine.search('', cancel=lambda: dialog.iscanceled() or xbmc.Monitor().abortRequested(), on_result=add_item)
                    if not report['cancelled'] and report['providers'].get('tmdb_popular',{}).get('status') == 'ok':
                        STORE.put(key, rows, number('cache_minutes',60,1,10080)*60)
                        menu('Página siguiente', 'popular', kind=kind, page=str(page+1))
                    elif not report['cancelled']:
                        xbmcgui.Dialog().notification('LumaCube', 'Catálogo no disponible')
                finally: dialog.close()
    elif action == 'saved':
        for item in STORE.list(PARAM.get('kind','favorite')): add_item(item)
    elif action == 'save':
        STORE.save('favorite', PARAM['id'], json.loads(PARAM['data']))
        xbmcgui.Dialog().notification('LumaCube','Añadido a favoritos')
    elif action == 'remove':
        STORE.remove('favorite', PARAM['id']); xbmc.executebuiltin('Container.Refresh')
    elif action == 'play':
        item = json.loads(PARAM['data'])
        STORE.save('history', item.get('url',item['title']), item)
        if item.get('tmdb_id') and item.get('kind') in ('movie','episode'):
            safe_item={k:v for k,v in item.items() if k not in ('url','link')}
            xbmcgui.Window(10000).setProperty('LumaCube.pending',json.dumps({'created':time.time(),'item':safe_item}))
        li = xbmcgui.ListItem(path=item['url'])
        xbmcplugin.setResolvedUrl(HANDLE, True, li)
        return
    xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)

try:
    run()
except Exception as exc:
    xbmc.log('[LumaCube] error: ' + type(exc).__name__, xbmc.LOGERROR)
    xbmcgui.Dialog().notification('LumaCube', 'No se pudo completar la operación')
    xbmcplugin.endOfDirectory(HANDLE, succeeded=False, cacheToDisc=False)
finally:
    STORE.close()
