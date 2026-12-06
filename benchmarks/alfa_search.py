"""Synthetic local benchmark; does not measure Kodi or actual providers."""
import json
import os
import sys
import threading
import time
import tracemalloc

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'plugin.video.lumacube'))
from core.bounded_search import search_channels


def run():
    release = threading.Event()
    latencies = {'fast': .02, 'normal': .08, 'slow': .4}
    def search(channel):
        start = time.monotonic()
        if channel == 'slow':
            release.wait(.4)
        else:
            time.sleep(latencies[channel])
        return channel, [{'elapsed_ms': round(1000 * (time.monotonic() - start), 2)}]
    tracemalloc.start()
    try:
        results, report = search_channels(list(latencies), search, lambda: False, workers=3,
                                          channel_timeout=.15, global_timeout=.3, poll=.005)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        release.set()
        tracemalloc.stop()
    start = time.monotonic()
    cancelled = threading.Event()
    timer = threading.Timer(.03, cancelled.set)
    timer.start()
    try:
        _, cancel_report = search_channels(['slow'], lambda _: time.sleep(.4), cancelled.is_set,
                                           workers=1, channel_timeout=.5, global_timeout=1, poll=.005)
    finally:
        timer.cancel()
    return {'scenario': 'synthetic local, no Kodi',
            'first_result_ms': round(report['first_result_seconds'] * 1000, 2),
            'total_ms': round(report['elapsed'] * 1000, 2),
            'provider_status': report['channels'],
            'returned_provider_latency_ms': {key: value[1][0]['elapsed_ms'] for key, value in results.items()},
            'cancel_total_ms': round((time.monotonic() - start) * 1000, 2),
            'cancelled': cancel_report['cancelled'],
            'peak_python_bytes': peak}

if __name__ == '__main__':
    print(json.dumps(run(), ensure_ascii=False, indent=2))
