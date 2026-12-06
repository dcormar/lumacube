import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / 'plugin.video.lumacube'


class ReleaseIdentityTests(unittest.TestCase):
    def test_identity_license_and_separate_profile(self):
        root = ET.parse(str(ADDON / 'addon.xml')).getroot()
        self.assertEqual(root.get('id'), 'plugin.video.lumacube')
        self.assertEqual(root.get('name'), 'LumaCube')
        self.assertEqual(root.get('version'), '0.6.0')
        self.assertIn('GENERAL PUBLIC LICENSE', (ADDON / 'LICENSE').read_text()[:100])
        config = (ADDON / 'platformcode/config.py').read_text()
        self.assertIn('PLUGIN_NAME = "lumacube"', config)
        self.assertNotIn('videolibrary_service.py', ET.tostring(root, encoding='unicode'))
        self.assertTrue(any(x.get('id') == 'tmdb_key' for x in ET.parse(str(ADDON / 'resources/settings.xml')).iter('setting')))

    def test_public_and_explicit_private_packages_are_separated(self):
        fake_key = 'd' * 32
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / 'config.json'
            config.write_text(json.dumps({'tmdb_api_key': fake_key}))
            subprocess.run([sys.executable, str(ROOT / 'scripts/build.py')], check=True, stdout=subprocess.DEVNULL)
            subprocess.run([sys.executable, str(ROOT / 'scripts/build.py'), '--config', str(config)], check=True, stdout=subprocess.DEVNULL)
            public = ROOT / 'dist/plugin.video.lumacube-0.6.0.zip'
            private = ROOT / 'dist/plugin.video.lumacube-0.6.0-PRIVADO.zip'
            with ZipFile(public) as z:
                self.assertNotIn('plugin.video.lumacube/resources/config.local.json', z.namelist())
                self.assertIn('plugin.video.lumacube/LICENSE', z.namelist())
            with ZipFile(private) as z:
                content = json.loads(z.read('plugin.video.lumacube/resources/config.local.json'))
                self.assertEqual(content['tmdb_api_key'], fake_key)
            self.assertEqual(os.stat(private).st_mode & 0o077, 0)

if __name__ == '__main__':
    unittest.main()
