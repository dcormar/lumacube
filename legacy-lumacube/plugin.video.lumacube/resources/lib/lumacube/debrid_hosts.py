"""Conservative host candidates for future external-source integrations.

A matching domain is only a candidate, not proof that a URL can be unlocked.
"""
from urllib.parse import urlsplit

from .accounts import AccountError, Transport, access_token


def _domain(value):
    if not isinstance(value, str):
        return ''
    value = value.strip().lower().rstrip('.')
    if not value or any(c in value for c in '/:@?# '):
        return ''
    try:
        value = value.encode('idna').decode('ascii')
    except UnicodeError:
        return ''
    labels = value.split('.')
    if len(labels) < 2 or any(not part or part.startswith('-') or part.endswith('-') or not all(c.isascii() and (c.isalnum() or c == '-') for c in part) for part in labels):
        return ''
    return value


def _host(url):
    try:
        parsed = urlsplit(url)
        if parsed.scheme.lower() not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
            return ''
        return _domain(parsed.hostname)
    except (ValueError, TypeError):
        return ''


def supports_host(url, domains):
    """True means domain match only; it does not confirm URL or file availability."""
    host = _host(url)
    if not host:
        return False
    return any(host == domain or host.endswith('.' + domain) for domain in domains)


def available_domains(service, secrets, transport=None):
    """Fetch account-specific AllDebrid hosts or public Real-Debrid hosts.

    Real-Debrid's public list does not prove status or account availability.
    Caller must run network requests off the Kodi UI thread and enforce a deadline.
    """
    transport = transport or Transport()
    if service == 'alldebrid':
        token = access_token(service, transport, secrets)
        data = transport.request('GET', 'https://api.alldebrid.com/v4.1/user/hosts',
                                 headers={'Authorization': 'Bearer ' + token})
        if not isinstance(data, dict) or data.get('status') != 'success':
            raise AccountError('No se pudieron consultar los servidores de AllDebrid')
        hosts = data.get('data', {}).get('hosts', {})
        if not isinstance(hosts, dict):
            raise AccountError('Respuesta inesperada de AllDebrid')
        domains = []
        for info in hosts.values():
            if not isinstance(info, dict) or info.get('status') is False:
                continue
            values = info.get('domains', [])
            if isinstance(values, list):
                domains.extend(values)
    elif service == 'realdebrid':
        data = transport.request('GET', 'https://api.real-debrid.com/rest/1.0/hosts')
        if not isinstance(data, dict):
            raise AccountError('Respuesta inesperada de Real-Debrid')
        domains = data.keys()
    else:
        raise ValueError('Servicio no compatible')
    return frozenset(filter(None, (_domain(value) for value in domains)))
