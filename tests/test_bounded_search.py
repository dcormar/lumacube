import os
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'plugin.video.lumacube'))
from core.bounded_search import search_channels


class BoundedSearchTests(unittest.TestCase):
    def test_slow_provider_cannot_hold_back_fast_result(self):
        release = threading.Event()
        def search(name):
            if name == 'slow':
                release.wait(2)
            return [name]
        start = time.monotonic()
        try:
            rows, report = search_channels(['slow', 'fast'], search, lambda: False,
                                           workers=2, channel_timeout=.1, global_timeout=.5, poll=.01)
            self.assertLess(time.monotonic() - start, .4)
            self.assertEqual(rows, {'fast': ['fast']})
            self.assertEqual(report['channels']['slow'], 'timeout')
            self.assertEqual(report['unfinished'], 1)
        finally:
            release.set()

    def test_cancel_does_not_wait_and_does_not_start_remaining(self):
        release = threading.Event()
        start = time.monotonic()
        try:
            rows, report = search_channels(['slow', 'pending'], lambda _: release.wait(2),
                                           lambda: time.monotonic() - start > .05,
                                           workers=1, channel_timeout=1, global_timeout=2, poll=.01)
            self.assertLess(time.monotonic() - start, .3)
            self.assertTrue(report['cancelled'])
            self.assertEqual(report['unstarted'], 1)
            self.assertFalse(rows)
        finally:
            release.set()

    def test_late_threads_do_not_free_worker_capacity(self):
        release = threading.Event(); started = []
        def search(name):
            started.append(name)
            release.wait(2)
            return name
        try:
            rows, report = search_channels(['one', 'two'], search, lambda: False,
                                           workers=1, channel_timeout=.05, global_timeout=.4, poll=.01)
            self.assertEqual(started, ['one'])
            self.assertEqual(report['unstarted'], 1)
            self.assertFalse(rows)
        finally:
            release.set()

    def test_failure_does_not_stop_remaining_channels(self):
        def search(name):
            if name == 'bad':
                raise ValueError('do not log sensitive data')
            return [name]
        rows, report = search_channels(['bad', 'good'], search, lambda: False, workers=1,
                                       channel_timeout=.5, global_timeout=1, poll=.01)
        self.assertEqual(rows, {'good': ['good']})
        self.assertEqual(report['channels'], {'bad': 'error', 'good': 'ok'})

    def test_empty_input(self):
        rows, report = search_channels([], lambda _: None, lambda: False)
        self.assertEqual(rows, {})
        self.assertEqual(report['unstarted'], 0)


if __name__ == '__main__':
    unittest.main()
