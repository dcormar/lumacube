"""Best-effort film search via a separately installed Alfa Kodi add-on.

Uses Alfa's plugin directory interface; no Alfa code is copied or imported.
"""
import base64
import json
import os
import re
import time
from urllib.parse import quote, unquote, urlsplit

from .debrid_hosts import available_domains, supports_host
from .debrid_search import title_matches

ALFA_PREFIX = 'plugin://plugin.video.alfa/?'


def channels(addon_path):
    root = os.path.join(addon_path, 'channels')
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return []
    result = []
    for name in names:
        if not re.fullmatch(r'[A-Za-z0-9_]+\.json', name):
            continue
        try:
            with open(os.path.join(root, name), encoding='utf-8') as f:
                info = json.load(f)
            ident = name[:-5]
            if (info.get('active') is True and info.get('adult') is False
                    and 'movie' in info.get('categories', [])
                    and os.path.isfile(os.path.join(root, ident + '.py'))):
                result.append((ident, str(info.get('name') or ident)[:80]))
        except (OSError, ValueError, TypeError, AttributeError):
            continue
    return result


def plugin_url(item):
    raw = json.dumps(item, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return ALFA_PREFIX + quote(base64.b64encode(raw).decode('ascii'), safe='')


def decode_item(path):
    if not isinstance(path, str) or not path.startswith(ALFA_PREFIX) or len(path) > 32768:
        return None
    try:
        obj = json.loads(base64.b64decode(unquote(path[len(ALFA_PREFIX):]), validate=True).decode('utf-8'))
        return obj if isinstance(obj, dict) else None
    except (ValueError, UnicodeError, TypeError):
        return None


def directory(rpc, path):
    payload = {'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory',
               'params': {'directory': path, 'media': 'video'}}
    data = json.loads(rpc(json.dumps(payload)))
    if data.get('error') or not isinstance(data.get('result', {}).get('files'), list):
        raise RuntimeError('No se pudo consultar Alfa')
    return data['result']['files'][:100]


class HosterProvider:
    def __init__(self, service, secrets):
        self.id = 'hosts_' + service
        self.service = service
        self.secrets = secrets

    def search(self, query, deadline, cancelled):
        if cancelled.is_set() or time.monotonic() >= deadline:
            return []
        hosts = available_domains(self.service, self.secrets)
        return [{'provider': self.id, 'title': self.service, 'domains': sorted(hosts)}]


class AlfaMovieProvider:
    def __init__(self, ident, name, item, domains, rpc):
        self.id = 'alfa_' + ident
        self.ident, self.name, self.item, self.domains, self.rpc = ident, name, item, domains, rpc

    def search(self, query, deadline, cancelled):
        if cancelled.is_set() or time.monotonic() >= deadline:
            return []
        path = plugin_url({'channel': self.ident, 'action': 'search', 'texto': query})
        matches = directory(self.rpc, path)
        rows = []
        for entry in matches[:30]:
            if cancelled.is_set() or time.monotonic() >= deadline:
                break
            next_path = entry.get('file', '')
            item = decode_item(next_path)
            if not item or item.get('channel') != self.ident or item.get('action') != 'findvideos':
                continue
            label = str(entry.get('label') or item.get('title') or '')
            info = item.get('infoLabels') if isinstance(item.get('infoLabels'), dict) else {}
            candidate_title = str(info.get('title') or item.get('contentTitle') or label)
            if not title_matches(candidate_title, self.item):
                continue
            wanted_year, found_year = str(self.item.get('year') or ''), str(info.get('year') or '')
            if wanted_year.isdigit() and found_year.isdigit() and wanted_year != found_year:
                continue
            for link in directory(self.rpc, next_path):
                if cancelled.is_set() or time.monotonic() >= deadline:
                    break
                source = decode_item(link.get('file', ''))
                if not source or source.get('channel') != self.ident or source.get('action') != 'play':
                    continue
                url = source.get('url', '')
                if not isinstance(url, str) or len(url) > 8192:
                    continue
                label = str(link.get('label') or source.get('title') or self.item.get('title', ''))[:300]
                for service, domains in self.domains.items():
                    if supports_host(url, domains):
                        rows.append({'url': url, 'title': label, 'service': service, 'direct': False,
                                     'provider': self.name, 'external': True})
                if len(rows) >= 80:
                    return rows
        return rows
