import json
import os
import sys
import urllib.parse
import queue
import threading

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'resources', 'lib'))
from lumacube.engine import SearchEngine
from lumacube.providers import KodiLibrary, LibraryBrowse, LibraryEpisodes, TMDB
from lumacube.catalog import CATEGORIES, category, parameters
from lumacube.config import tmdb_key
from lumacube.store import Store
from lumacube.accounts import Secrets, Transport, AccountError, Cancelled, authenticate, account_status, trakt_watchlist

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
        if not TM.key and catalog: xbmcgui.Dialog().notification('LumaCube', 'Configura tu clave de TMDB para ampliar el catálogo')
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

def list_category(id_, page):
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
            return TM.fetch(spec['path'],parameters(id_,page), deadline-__import__('time').monotonic())
    def next_page():
        if page < 500: menu('Página siguiente', 'category', category=id_, page=str(page+1))
    list_provider(CategoryProvider(), 'category:%s:%s:%s' % (id_,page,TM.language), next_page)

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
            elif operation == 'watchlist':
                items = trakt_watchlist(Transport(), SECRETS)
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
        for id_, spec in CATEGORIES.items():
            menu(spec['label'], 'category', category=id_, page='1')
        menu('Favoritos', 'saved', kind='favorite')
        menu('Historial', 'saved', kind='history')
        menu('Lista pendiente de Trakt', 'trakt_watchlist')
        menu('Cuentas y servicios', 'accounts')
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
    elif action == 'category':
        id_ = PARAM.get('category','')
        if id_ not in CATEGORIES: raise ValueError('Categoría desconocida')
        try: page = max(1,min(500,int(PARAM.get('page','1'))))
        except ValueError: page = 1
        list_category(id_, page)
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
