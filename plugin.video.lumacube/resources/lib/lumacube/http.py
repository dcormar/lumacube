"""Small per-thread HTTPS connection pool; no secrets are logged."""
import http.client
import json
import threading
import urllib.parse

_state = threading.local()

def get_json(host, path, timeout):
    pool = getattr(_state, 'pool', None)
    if pool is None:
        pool = _state.pool = {}
    conn = pool.get(host)
    if conn is None:
        conn = pool[host] = http.client.HTTPSConnection(host, timeout=max(.1, timeout))
    else:
        conn.timeout = max(.1, timeout)
        if conn.sock: conn.sock.settimeout(conn.timeout)
    try:
        conn.request('GET', path, headers={'User-Agent':'LumaCube/0.1', 'Accept':'application/json'})
        response = conn.getresponse()
        body = response.read(2_000_001)
        if len(body)>2_000_000: raise ValueError('response too large')
        if response.status != 200: raise RuntimeError('HTTP %s' % response.status)
        return json.loads(body.decode('utf-8'))
    except Exception:
        conn.close()
        pool.pop(host, None)
        raise
