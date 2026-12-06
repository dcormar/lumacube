"""Device authorization for AllDebrid, Real-Debrid and Trakt.

No Kodi imports; tokens stay in the add-on profile, never in URLs or logs.
"""
import json
import os
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

RD_ID = 'X245A4XAIBGVM'  # Real-Debrid's documented open-source client ID.
RD_GRANT = 'http://oauth.net/grant_type/device/1.0'
_TOKEN_LOCKS = {name:threading.Lock() for name in ('realdebrid','alldebrid','trakt')}

class AccountError(Exception): pass
class Cancelled(AccountError): pass
class Expired(AccountError): pass
class HTTPError(AccountError):
    def __init__(self, status): self.status = status

class Secrets:
    def __init__(self, profile): self.path = os.path.join(profile, 'accounts.json')
    def read(self):
        try:
            with open(self.path, encoding='utf-8') as f: return json.load(f)
        except FileNotFoundError: return {}
    def get(self, service): return self.read().get(service)
    def put(self, service, value):
        data = self.read()
        if value is None: data.pop(service, None)
        else: data[service] = value
        fd, tmp = tempfile.mkstemp(prefix='.accounts-', dir=os.path.dirname(self.path))
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(data, f)
                f.flush(); os.fsync(f.fileno())
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)

class Transport:
    def request(self, method, url, data=None, headers=None, form=False):
        headers = dict(headers or {})
        headers['User-Agent'] = 'LumaCube/0.2'
        payload = None
        if data is not None:
            if form:
                payload = urllib.parse.urlencode(data).encode('utf-8')
                headers['Content-Type'] = 'application/x-www-form-urlencoded'
            else:
                payload = json.dumps(data).encode('utf-8')
                headers['Content-Type'] = 'application/json'
        req = urllib.request.Request(url, data=payload, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                raw = response.read(2_000_001)
                if len(raw) > 2_000_000: raise AccountError('Respuesta demasiado grande')
                return json.loads(raw.decode('utf-8')) if raw else {}
        except urllib.error.HTTPError as exc:
            raise HTTPError(exc.code) from None
        except (urllib.error.URLError, OSError, ValueError):
            raise AccountError('No se pudo contactar con el servicio') from None

def wait(cancel, seconds):
    if cancel.wait(seconds): raise Cancelled('Cancelado')

def check_alive(cancel, deadline):
    if cancel.is_set(): raise Cancelled('Cancelado')
    if time.monotonic() >= deadline: raise Expired('El código ha caducado')

def authenticate(service, transport, secrets, cancel, show_code, client_id='', redirect_uri='https://dcormar.github.io/lumacube/'):
    if service == 'alldebrid':
        obj = transport.request('GET', 'https://api.alldebrid.com/v4.1/pin/get')
        if obj.get('status') != 'success': raise AccountError('No se pudo obtener el PIN')
        data = obj['data']; code = data['pin']; device = data['check']
        expires = int(data['expires_in']); interval = 5
        verify = data.get('base_url', 'https://alldebrid.com/pin/')
    elif service == 'realdebrid':
        obj = transport.request('GET', 'https://api.real-debrid.com/oauth/v2/device/code?' + urllib.parse.urlencode({'client_id': RD_ID, 'new_credentials':'yes'}))
        code,device,verify,expires,interval = obj['user_code'],obj['device_code'],obj['verification_url'],int(obj['expires_in']),int(obj['interval'])
    elif service == 'trakt':
        if not client_id: raise AccountError('Configura primero el Client ID de tu aplicación Trakt en Ajustes')
        obj = transport.request('POST','https://auth.trakt.tv/oauth/device/code', {'client_id':client_id})
        code,device,verify,expires,interval = obj['user_code'],obj['device_code'],obj['verification_url'],int(obj['expires_in']),int(obj['interval'])
    else: raise AccountError('Servicio desconocido')
    # Never present a response after the user has left the screen.
    check_alive(cancel, time.monotonic()+1)
    deadline = time.monotonic() + min(max(expires,1),1800)
    interval = max(1, interval)
    show_code(verify,code,expires)
    while True:
        check_alive(cancel,deadline)
        wait(cancel, min(interval, max(0,deadline-time.monotonic())))
        check_alive(cancel,deadline)
        try:
            if service == 'alldebrid':
                obj = transport.request('POST','https://api.alldebrid.com/v4/pin/check', {'pin':code,'check':device},form=True)
                if obj.get('status') != 'success': raise AccountError('PIN rechazado o caducado')
                data = obj['data']
                if not data.get('activated'): continue
                token = {'access_token':data['apikey']}
            elif service == 'realdebrid':
                params = urllib.parse.urlencode({'client_id':RD_ID,'code':device})
                credentials = transport.request('GET','https://api.real-debrid.com/oauth/v2/device/credentials?'+params)
                if not credentials.get('client_secret') or not credentials.get('client_id'): continue
                token = transport.request('POST','https://api.real-debrid.com/oauth/v2/token', {'client_id':credentials['client_id'],'client_secret':credentials['client_secret'],'code':device,'grant_type':RD_GRANT},form=True)
                token.update(credentials)
            else:
                token = transport.request('POST','https://auth.trakt.tv/oauth/device/token', {'code':device,'client_id':client_id})
                token['client_id'] = client_id
                token['redirect_uri'] = redirect_uri
            if not token.get('access_token'): raise AccountError('Respuesta de autorización incompleta')
            token['obtained_at'] = time.time()
            check_alive(cancel,deadline)
            secrets.put(service,token)
            return
        except HTTPError as exc:
            if service == 'trakt' and exc.status == 400: continue
            if service == 'trakt' and exc.status == 429:
                interval += 5; continue
            if service == 'realdebrid' and exc.status in (400,403,404): continue
            if exc.status in (409,410,418): raise Expired('Código rechazado o caducado') from None
            raise AccountError('Error de autorización HTTP %s' % exc.status) from None

def access_token(service, transport, secrets):
    if service not in _TOKEN_LOCKS: raise AccountError('Servicio desconocido')
    with _TOKEN_LOCKS[service]:
        return _access_token(service,transport,secrets)

def _access_token(service, transport, secrets):
    token = secrets.get(service)
    if not token or not token.get('access_token'): raise AccountError('Conecta la cuenta primero')
    if service in ('trakt','realdebrid') and time.time() >= token.get('obtained_at',0) + int(token.get('expires_in',0)) - 60:
        if not token.get('refresh_token'): raise AccountError('Vuelve a conectar la cuenta')
        if service == 'realdebrid':
            new = transport.request('POST','https://api.real-debrid.com/oauth/v2/token', {'client_id':token['client_id'],'client_secret':token['client_secret'],'code':token['refresh_token'],'grant_type':RD_GRANT},form=True)
            new.update({'client_id':token['client_id'],'client_secret':token['client_secret']})
        else:
            new = transport.request('POST','https://auth.trakt.tv/oauth/token', {'refresh_token':token['refresh_token'],'client_id':token['client_id'],'redirect_uri':token.get('redirect_uri','https://dcormar.github.io/lumacube/'),'grant_type':'refresh_token'})
            new['client_id'] = token['client_id']
            new['redirect_uri'] = token.get('redirect_uri','https://dcormar.github.io/lumacube/')
        if not new.get('access_token') or not new.get('refresh_token'): raise AccountError('No se pudo renovar la sesión')
        new['obtained_at'] = time.time(); secrets.put(service,new); token=new
    return token['access_token']

def account_status(service, transport, secrets):
    token = access_token(service,transport,secrets)
    headers = {'Authorization':'Bearer '+token}
    if service == 'realdebrid':
        obj = transport.request('GET','https://api.real-debrid.com/rest/1.0/user',headers=headers)
        return {'usuario':obj.get('username',''), 'tipo':obj.get('type','')}
    if service == 'alldebrid':
        obj = transport.request('GET','https://api.alldebrid.com/v4/user',headers=headers)
        if obj.get('status') != 'success': raise AccountError('No se pudo leer la cuenta')
        user = obj['data']['user']
        return {'usuario':user.get('username',''), 'premium':bool(user.get('isPremium'))}
    if service == 'trakt':
        headers.update({'trakt-api-key':secrets.get(service)['client_id'],'trakt-api-version':'2'})
        obj = transport.request('GET','https://api.trakt.tv/users/me',headers=headers)
        return {'usuario':obj.get('username','')}
    raise AccountError('Servicio desconocido')

def trakt_watchlist(transport, secrets):
    token = access_token('trakt', transport, secrets)
    headers = {'Authorization':'Bearer '+token, 'trakt-api-key':secrets.get('trakt')['client_id'], 'trakt-api-version':'2'}
    response = transport.request('GET', 'https://api.trakt.tv/sync/watchlist', headers=headers)
    items = []
    for row in response:
        kind = row.get('type')
        if kind not in ('movie','show'): continue
        obj = row.get(kind) or {}
        ids = obj.get('ids') or {}
        items.append({'title':obj.get('title',''), 'year':obj.get('year') or '',
                      'kind':'tv' if kind == 'show' else 'movie',
                      'tmdb_id':ids.get('tmdb'), 'provider':'trakt'})
    return items

def trakt_playback(transport,secrets):
    token=access_token('trakt',transport,secrets)
    headers={'Authorization':'Bearer '+token,'trakt-api-key':secrets.get('trakt')['client_id'],'trakt-api-version':'2'}
    response=transport.request('GET','https://api.trakt.tv/sync/playback?limit=100',headers=headers)
    rows=[]
    for row in response:
        kind=row.get('type')
        if kind not in ('movie','episode'): continue
        obj=row.get(kind) or {}; tmdb=(obj.get('ids') or {}).get('tmdb')
        if not tmdb: continue
        show=row.get('show') or {}
        title=obj.get('title') or show.get('title') or ''
        if kind=='episode': title='%s — %sx%s %s' % (show.get('title',''),obj.get('season','?'),obj.get('number','?'),title)
        rows.append({'kind':kind,'tmdb_id':tmdb,'title':title,'resume_percent':float(row.get('progress',0) or 0),
                     'show_tmdb_id':(show.get('ids') or {}).get('tmdb'), 'show_title':show.get('title',''), 'season':obj.get('season'), 'episode':obj.get('number'), 'provider':'trakt'})
    return rows
