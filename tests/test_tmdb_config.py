import ast
import json
import re
import tempfile
import unittest
from pathlib import Path


class TmdbConfigTests(unittest.TestCase):
    def test_explicit_setting_takes_priority_over_private_package(self):
        path = Path(__file__).resolve().parents[1] / 'plugin.video.lumacube/platformcode/config.py'
        tree = ast.parse(path.read_text())
        function = next(x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name == 'get_tmdb_key')
        code = compile(ast.Module(body=[function], type_ignores=[]), str(path), 'exec')
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / 'resources'; folder.mkdir()
            (folder / 'config.local.json').write_text(json.dumps({'tmdb_api_key': 'a' * 32}))
            value = {'key': 'b' * 32}
            ns = {'get_setting': lambda *args, **kwargs: value['key'], 'get_runtime_path': lambda: temp,
                  'os': __import__('os'), 'json': json, 're': re}
            exec(code, ns)
            self.assertEqual(ns['get_tmdb_key'](), 'b' * 32)
            value['key'] = ''
            self.assertEqual(ns['get_tmdb_key'](), 'a' * 32)
            value['key'] = 'b' * 32 + '\n'
            self.assertEqual(ns['get_tmdb_key'](), '')

if __name__ == '__main__':
    unittest.main()
