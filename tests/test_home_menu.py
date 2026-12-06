import ast
import os
import unittest


class HomeMenuTests(unittest.TestCase):
    def test_home_routes_catalogue_and_avoids_network(self):
        path = os.path.join(os.path.dirname(__file__), '..', 'plugin.video.lumacube', 'channelselector.py')
        with open(path, encoding='utf-8') as source:
            module = ast.parse(source.read())
        function = next(node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == 'getmainlist')
        code = compile(ast.Module(body=[function], type_ignores=[]), path, 'exec')
        class Config:
            def get_localized_string(self, value): return str(value)
            def get_localized_category(self, value): return value
        class Logger:
            def info(self): pass
        namespace = {'config': Config(), 'logger': Logger(), 'Item': lambda **kw: kw,
                     'get_thumb': lambda name, view: name}
        exec(code, namespace)
        menu = namespace['getmainlist']()
        self.assertEqual([x.get('list_type') for x in menu[:2]], ['movie/popular', 'tv/popular'])
        self.assertEqual(menu[2]['channel_type'], 'anime')
        self.assertTrue(any(x.get('module') == 'search' and x.get('action') == 'mainlist' for x in menu))
        self.assertFalse(any(x.get('module') == 'videolibrary' for x in menu))

if __name__ == '__main__':
    unittest.main()
