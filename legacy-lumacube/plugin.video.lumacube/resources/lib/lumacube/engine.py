"""Bounded, deadline-aware provider orchestration; no Kodi dependencies."""
import logging
import queue
import threading
import time
from urllib.parse import urlsplit, urlunsplit

LOG = logging.getLogger('lumacube.search')


def identity(item):
    url = item.get('url', '')
    if url:
        parts = urlsplit(url)
        return ('url', str(item.get('service', '')), urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, parts.query, '')))
    if item.get('tmdb_id'):
        return ('tmdb', str(item.get('kind', '')), str(item['tmdb_id']))
    return ('title', item.get('title', '').casefold().strip(), str(item.get('year', '')), item.get('kind', ''))


class SearchEngine:
    def __init__(self, providers, store, workers=4, provider_timeout=4, global_timeout=8, poll=0.05):
        self.providers = providers
        self.store = store
        self.workers = max(1, min(int(workers), 12))
        self.provider_timeout = max(.05, float(provider_timeout))
        self.global_timeout = max(.05, float(global_timeout))
        self.poll = poll

    def search(self, query, cancel=None, on_result=None):
        cancel = cancel or (lambda: False)
        on_result = on_result or (lambda item: None)
        start = time.monotonic()
        deadline = start + self.global_timeout
        pending = sorted((p for p in self.providers if self.store.allowed(p.id)), key=lambda p: self.store.rank(p.id))
        events = queue.Queue()
        active, results, seen, metrics = {}, [], set(), {}
        stopped = threading.Event()
        first = None

        def run(provider):
            try:
                # Providers must honor deadline and stopped; results are immutable dictionaries.
                rows = provider.search(query, min(deadline, time.monotonic() + self.provider_timeout), stopped)
                events.put((provider.id, rows, None, time.monotonic()))
            except Exception as exc:
                events.put((provider.id, [], type(exc).__name__, time.monotonic()))

        cancelled = False
        while pending or active:
            now = time.monotonic()
            if cancel():
                cancelled = True
                break
            if now >= deadline:
                break
            # A timed-out thread remains active until it exits; never oversubscribe.
            while pending and len(active) < self.workers:
                provider = pending.pop(0)
                started = time.monotonic()
                t = threading.Thread(target=run, args=(provider,), daemon=True, name='provider-' + provider.id)
                active[provider.id] = (provider, started, t, False)
                t.start()
            try:
                pid, rows, error, completed = events.get(timeout=min(self.poll, max(.001, deadline-time.monotonic())))
                if pid not in active:
                    continue
                provider, begun, thread, timed_out = active.pop(pid)
                elapsed = completed - begun
                if timed_out or completed > min(deadline, begun + self.provider_timeout):
                    if not timed_out:
                        self.store.record(pid, False, elapsed)
                        metrics[pid] = {'status': 'timeout', 'seconds': round(elapsed, 4)}
                    continue
                ok = error is None
                self.store.record(pid, ok, elapsed)
                metrics[pid] = {'status': 'ok' if ok else 'error', 'seconds': round(elapsed, 4)}
                if error:
                    LOG.warning('provider=%s error=%s', pid, error)
                for item in rows:
                    key = identity(item)
                    if key not in seen:
                        seen.add(key)
                        results.append(item)
                        if first is None:
                            first = time.monotonic() - start
                        on_result(item)
            except queue.Empty:
                pass
            now = time.monotonic()
            for pid, (provider, begun, thread, timed_out) in list(active.items()):
                if not timed_out and now - begun >= self.provider_timeout:
                    self.store.record(pid, False, now-begun)
                    metrics[pid] = {'status': 'timeout', 'seconds': round(now-begun, 4)}
                    active[pid] = (provider, begun, thread, True)
            # No useful work can finish and hung threads occupy every slot.
            if active and all(x[3] for x in active.values()) and (not pending or len(active) >= self.workers):
                break
        stopped.set()
        if not cancelled:
            for pid, (_, begun, _, timed_out) in active.items():
                if not timed_out:
                    self.store.record(pid, False, time.monotonic()-begun)
                    metrics[pid] = {'status': 'global_timeout', 'seconds': round(time.monotonic()-begun, 4)}
        report = {'first_result_seconds': first, 'total_seconds': time.monotonic()-start,
                  'cancelled': cancelled, 'providers': metrics, 'unstarted': len(pending)}
        LOG.info('search metrics=%s', report)
        return results, report
