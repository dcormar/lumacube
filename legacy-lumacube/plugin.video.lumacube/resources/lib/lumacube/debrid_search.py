"""Search only the authenticated user's existing Debrid links and files."""
import re
import time
import unicodedata
from urllib.parse import quote, urlsplit
from .accounts import AccountError, Transport, access_token

VIDEO_EXTENSIONS=('.mkv','.mp4','.avi','.mov','.m4v','.webm','.ts','.m2ts','.wmv')

def normalize(text):
    text=unicodedata.normalize('NFKD',str(text or ''))
    return ' '.join(re.findall(r'[a-z0-9]+',''.join(c for c in text.casefold() if not unicodedata.combining(c))))

def source_label(service, filename):
    """Display only technical tags explicitly present in the filename."""
    text = str(filename or '')
    tokens = set(normalize(text).split())
    quality = next((q for q in ('2160p', '1080p', '720p', '576p', '480p') if q in tokens), None)
    if not quality and '4k' in tokens:
        quality = '4K'
    languages = []
    if tokens & {'castellano', 'castilian'}:
        languages.append('Castellano')
    if tokens & {'latino', 'latina', 'latam'}:
        languages.append('Latino')
    if tokens & {'english', 'ingles'}:
        languages.append('Inglés')
    if 'dual' in tokens:
        languages.append('Dual')
    if 'multi' in tokens or 'multiaudio' in tokens:
        languages.append('Multi')
    name = {'alldebrid': 'AllDebrid', 'realdebrid': 'Real-Debrid'}.get(service, str(service))
    tags = [name] + ([quality] if quality else []) + languages
    return ''.join('[%s] ' % tag for tag in tags) + text

def title_matches(filename,item):
    names=([item.get('show_title'),item.get('show_original_title')] if item.get('kind')=='episode' else [item.get('title'),item.get('original_title')])
    name=normalize(filename)
    def contains(title):
        words=normalize(title).split()
        return bool(words and re.search(r'(?<!\w)'+r'\s+'.join(map(re.escape,words))+r'(?!\w)',name))
    if not any(contains(title) for title in names): return False
    if item.get('kind') == 'episode':
        if item.get('season') is None or item.get('episode') is None: return False
        season=int(item['season']); episode=int(item['episode'])
        compact=normalize(filename).replace('s%02d e' % season, 's%02de' % season)
        patterns=(r's0*%de0*%d(?!\d)' % (season,episode),r'(?<!\d)0*%dx0*%d(?!\d)' % (season,episode))
        return any(re.search(p,compact) for p in patterns)
    return True

def valid_url(url):
    p=urlsplit(str(url or ''))
    return p.scheme in ('http','https') and bool(p.netloc)

def video_file(filename): return str(filename or '').lower().endswith(VIDEO_EXTENSIONS)

def flatten_files(tree,parents=''):
    if isinstance(tree,dict): tree=[tree]
    for node in tree or []:
        if not isinstance(node,dict): continue
        name=str(node.get('n') or '')
        path=(parents+'/'+name).strip('/')
        if node.get('e'): yield from flatten_files(node['e'],path)
        elif node.get('l'): yield {'name':path,'link':node['l']}

class DebridAccountSearch:
    def __init__(self,service,item,secrets,transport=None,scope='all'):
        if service not in ('realdebrid','alldebrid'): raise ValueError('Servicio no compatible')
        valid={'realdebrid':('all','downloads','torrents'),'alldebrid':('all','saved','magnets')}
        if scope not in valid[service]: raise ValueError('Origen no compatible')
        self.id='debrid_'+service+'_'+scope;self.scope=scope;self.service=service;self.item=item;self.secrets=secrets;self.transport=transport or Transport()
    def search(self,query,deadline,cancelled):
        if cancelled.is_set() or time.monotonic()>=deadline: return []
        token=access_token(self.service,self.transport,self.secrets)
        headers={'Authorization':'Bearer '+token}
        rows=[]
        def add(name,link,direct):
            if len(rows)>=80 or not video_file(name) or not valid_url(link) or not title_matches(name,self.item): return
            rows.append({'url':link,'title':name,'service':self.service,'direct':direct,'provider':self.service})
        if self.service=='realdebrid':
            if self.scope in ('all','downloads'):
                data=self.transport.request('GET','https://api.real-debrid.com/rest/1.0/downloads?limit=100',headers=headers)
                if not isinstance(data,list): raise AccountError('Respuesta inesperada de Real-Debrid')
                for entry in data:
                    if cancelled.is_set() or time.monotonic()>=deadline: break
                    add(entry.get('filename',''),entry.get('download',''),True)
            if self.scope=='downloads' or cancelled.is_set() or time.monotonic()>=deadline: return rows
            torrents=self.transport.request('GET','https://api.real-debrid.com/rest/1.0/torrents?limit=100',headers=headers)
            if not isinstance(torrents,list): raise AccountError('Respuesta inesperada de Real-Debrid')
            checked=0
            for torrent in torrents:
                if cancelled.is_set() or time.monotonic()>=deadline or checked>=5: break
                if torrent.get('status')!='downloaded': continue
                title=self.item.get('show_title') if self.item.get('kind')=='episode' else self.item.get('title')
                original=self.item.get('show_original_title') if self.item.get('kind')=='episode' else self.item.get('original_title')
                if not any(normalize(n) and normalize(n) in normalize(torrent.get('filename','')) for n in (title,original)): continue
                torrent_id=str(torrent.get('id',''))
                if not re.fullmatch(r'[A-Za-z0-9]+',torrent_id): continue
                checked+=1
                info=self.transport.request('GET','https://api.real-debrid.com/rest/1.0/torrents/info/'+quote(torrent_id),headers=headers)
                selected=[f for f in info.get('files',[]) if f.get('selected')==1]
                links=info.get('links',[])
                # Avoid assuming undocumented ordering for multi-file torrents.
                if len(selected)==len(links)==1:
                    add(str(torrent.get('filename',''))+'/'+str(selected[0].get('path','')),links[0],False)
        else:
            if self.scope in ('all','saved'):
                data=self.transport.request('GET','https://api.alldebrid.com/v4/user/links',headers=headers)
                if data.get('status')!='success': raise AccountError('No se pudieron leer los enlaces guardados de AllDebrid')
                for entry in data.get('data',{}).get('links',[]):
                    if cancelled.is_set() or time.monotonic()>=deadline: break
                    add(entry.get('filename',''),entry.get('link',''),False)
            if self.scope=='saved' or cancelled.is_set() or time.monotonic()>=deadline: return rows
            data=self.transport.request('GET','https://api.alldebrid.com/v4.1/magnet/status',headers=headers)
            if data.get('status')!='success': raise AccountError('No se pudieron leer los archivos de AllDebrid')
            magnets=data.get('data',{}).get('magnets',[])
            if isinstance(magnets,dict): magnets=[magnets]
            checked=0
            for magnet in magnets:
                if cancelled.is_set() or time.monotonic()>=deadline or checked>=5: break
                if magnet.get('statusCode')!=4: continue
                names=([self.item.get('show_title'),self.item.get('show_original_title')] if self.item.get('kind')=='episode' else [self.item.get('title'),self.item.get('original_title')])
                if not any(normalize(name) and normalize(name) in normalize(magnet.get('filename','')) for name in names): continue
                magnet_id=str(magnet.get('id',''))
                if not magnet_id.isdigit(): continue
                checked+=1
                info=self.transport.request('GET','https://api.alldebrid.com/v4.1/magnet/status?id='+quote(magnet_id),headers=headers)
                if info.get('status')!='success': continue
                objects=info.get('data',{}).get('magnets',[])
                if isinstance(objects,dict): objects=[objects]
                for obj in objects:
                    for entry in flatten_files(obj.get('files',[]),str(magnet.get('filename',''))):
                        add(entry['name'],entry['link'],False)
        return rows
