import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'plugin.video.lumacube', 'resources', 'lib'))
from lumacube.alfa_bridge import AlfaMovieProvider, channels, decode_item, plugin_url


def response(files):
    return json.dumps({'jsonrpc': '2.0', 'id': 1, 'result': {'files': files}})


class AlfaBridgeTests(unittest.TestCase):
    def test_discovers_only_active_nonadult_movie_channels(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / 'channels'
            folder.mkdir()
            for name, info in [('movie', {'active': True, 'adult': False, 'categories': ['movie'], 'name': 'Movie'}),
                               ('adult', {'active': True, 'adult': True, 'categories': ['movie']}),
                               ('tv', {'active': True, 'adult': False, 'categories': ['tvshow']})]:
                (folder / (name + '.json')).write_text(json.dumps(info))
                (folder / (name + '.py')).touch()
            self.assertEqual(channels(temp), [('movie', 'Movie')])

    def test_movie_search_filters_other_domains_and_years(self):
        movie = {'channel': 'source', 'action': 'findvideos', 'infoLabels': {'title': 'Example', 'year': 2020}}
        wrong_year = dict(movie, infoLabels={'title': 'Example', 'year': 2021})
        search = response([{'file': plugin_url(wrong_year), 'label': 'Example'}, {'file': plugin_url(movie), 'label': 'Example'}])
        links = response([{'file': plugin_url({'channel': 'source', 'action': 'play', 'url': 'https://host.test/video', 'title': '1080p Latino'})},
                          {'file': plugin_url({'channel': 'source', 'action': 'play', 'url': 'https://unsupported.test/video'})},
                          {'file': plugin_url({'channel': 'other', 'action': 'play', 'url': 'https://host.test/video'})}])
        answers = iter([search, links]); requests = []
        def rpc(raw):
            requests.append(json.loads(raw))
            return next(answers)
        provider = AlfaMovieProvider('source', 'Example source', {'title': 'Example', 'year': '2020', 'kind': 'movie'},
                                     {'alldebrid': {'host.test'}, 'realdebrid': {'host.test'}}, rpc)
        rows = provider.search('Example', time.monotonic() + 3, threading.Event())
        self.assertEqual([x['service'] for x in rows], ['alldebrid', 'realdebrid'])
        self.assertEqual(decode_item(requests[0]['params']['directory'])['texto'], 'Example')
        self.assertNotIn('properties', requests[0]['params'])
        self.assertTrue(all(x['provider'] == 'Example source' for x in rows))

    def test_cancellation_and_untrusted_paths(self):
        cancel = threading.Event(); cancel.set()
        p = AlfaMovieProvider('source', 'Source', {'title': 'Example'}, {'realdebrid': {'host.test'}}, lambda _: self.fail('unexpected RPC'))
        self.assertEqual(p.search('Example', time.monotonic() + 1, cancel), [])
        self.assertIsNone(decode_item('plugin://other/?abcd'))
        self.assertIsNone(decode_item('plugin://plugin.video.alfa/?invalid'))

if __name__ == '__main__':
    unittest.main()
