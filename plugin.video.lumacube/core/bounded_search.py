# -*- coding: utf-8 -*-
"""Bound the time Alfa waits for channel searches.

A Python thread cannot be forcibly stopped. Timed-out work keeps its slot until
it ends, and late results are discarded. No Kodi APIs are called by workers.
"""
from __future__ import absolute_import
import threading
import time
try:
    import queue
except ImportError:
    import Queue as queue

_clock = getattr(time, 'monotonic', time.time)


def search_channels(channels, search, cancelled, progress=None, workers=4,
                    channel_timeout=5.0, global_timeout=12.0, poll=0.05):
    pending = list(channels)
    results = {}
    metrics = {}
    active = {}
    events = queue.Queue()
    started = _clock()
    deadline = started + max(0.05, float(global_timeout))
    workers = max(1, min(int(workers or 4), 12))
    channel_timeout = max(0.05, float(channel_timeout))
    cancelled_early = False
    first_result_seconds = None

    def run(channel):
        try:
            value = search(channel)
            events.put((channel, value, None, _clock()))
        except Exception as exc:
            events.put((channel, None, type(exc).__name__, _clock()))

    while pending or active:
        now = _clock()
        if cancelled():
            cancelled_early = True
            break
        if now >= deadline:
            break
        while pending and len(active) < workers:
            channel = pending.pop(0)
            task = threading.Thread(target=run, args=(channel,))
            task.daemon = True
            active[channel] = [_clock(), False]
            task.start()
        try:
            channel, value, error, finished = events.get(timeout=min(poll, max(0.001, deadline - _clock())))
            if channel in active:
                began, timed_out = active.pop(channel)
                elapsed = finished - began
                if not timed_out and finished <= min(deadline, began + channel_timeout):
                    metrics[channel] = 'error' if error else 'ok'
                    if error is None:
                        results[channel] = value
                        if first_result_seconds is None and value and (not isinstance(value, (tuple, list)) or len(value) < 2 or value[1]):
                            first_result_seconds = _clock() - started
                elif not timed_out:
                    metrics[channel] = 'timeout'
        except queue.Empty:
            pass
        now = _clock()
        for channel, state in list(active.items()):
            if not state[1] and now - state[0] >= channel_timeout:
                state[1] = True
                metrics[channel] = 'timeout'
        if progress:
            progress(len(metrics), len(channels))
        # Do not start new work beyond the worker limit while timed-out threads live.
        if active and all(state[1] for state in active.values()) and (not pending or len(active) >= workers):
            break
    for channel, state in active.items():
        if not state[1]:
            metrics[channel] = 'cancelled' if cancelled_early else 'global_timeout'
    return results, {'cancelled': cancelled_early, 'channels': metrics,
                     'unstarted': len(pending), 'elapsed': _clock() - started,
                     'unfinished': len(active), 'first_result_seconds': first_result_seconds}
