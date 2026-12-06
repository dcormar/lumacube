import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'plugin.video.lumacube', 'resources', 'lib'))
from lumacube.accounts import AccountError
from lumacube.debrid_hosts import available_domains, supports_host


class Transport:
    def __init__(self, value):
        self.value = value
        self.calls = []

    def request(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return self.value


class Secrets:
    def get(self, name):
        return {'access_token': 'fake', 'obtained_at': time.time(), 'expires_in': 1000}


class DebridHostsTests(unittest.TestCase):
    def test_strict_domain_boundaries(self):
        domains = {'example.com'}
        self.assertTrue(supports_host('https://cdn.example.com/video', domains))
        self.assertFalse(supports_host('https://example.com.attacker.test/video', domains))
        self.assertFalse(supports_host('https://example.com@attacker.test/video', domains))
        self.assertFalse(supports_host('magnet:?xt=urn:btih:example.com', domains))

    def test_account_hosts_exclude_failed_and_invalid_domains(self):
        transport = Transport({'status': 'success', 'data': {'hosts': {
            'a': {'status': True, 'domains': ['Example.COM', 'cdn.example.com']},
            'b': {'status': False, 'domains': ['offline.test']},
            'c': {'domains': ['bad/path', 'other.test']},
        }}})
        domains = available_domains('alldebrid', Secrets(), transport)
        self.assertEqual(domains, {'example.com', 'cdn.example.com', 'other.test'})
        self.assertEqual(transport.calls[0][1]['headers']['Authorization'], 'Bearer fake')

    def test_realdebrid_list_is_only_a_candidate(self):
        transport = Transport({'example.test': {'id': 'e'}, 'bad/path': {}})
        self.assertEqual(available_domains('realdebrid', Secrets(), transport), {'example.test'})
        self.assertTrue(supports_host('https://example.test/file', {'example.test'}))

    def test_reject_error(self):
        with self.assertRaises(AccountError):
            available_domains('alldebrid', Secrets(), Transport({'status': 'error'}))
