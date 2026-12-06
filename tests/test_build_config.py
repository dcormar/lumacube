import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
VERSION=ET.parse(ROOT/'plugin.video.lumacube'/'addon.xml').getroot().get('version')
sys.path.insert(0,str(ROOT/'plugin.video.lumacube'/'resources'/'lib'))
from lumacube.config import tmdb_key

class ConfigTests(unittest.TestCase):
    def test_explicit_setting_takes_priority(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d,'resources'))
            with open(os.path.join(d,'resources','config.local.json'),'w') as f: json.dump({'tmdb_api_key':'bundled'},f)
            self.assertEqual(tmdb_key(d,'personal'),'personal')
            self.assertEqual(tmdb_key(d,''),'bundled')
            self.assertEqual(tmdb_key('/nonexistent',''),'')
    def test_private_package_contains_key_but_public_package_does_not(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'input.json'
            path.write_text(json.dumps({'tmdb_api_key':'a'*32,'unrelated':'ignored'}))
            subprocess.run([sys.executable,str(ROOT/'scripts/build.py'),'--config',str(path)],check=True,stdout=subprocess.DEVNULL)
            subprocess.run([sys.executable,str(ROOT/'scripts/build.py')],check=True,stdout=subprocess.DEVNULL)
            private=ROOT/'dist'/('plugin.video.lumacube-%s-PRIVADO.zip' % VERSION)
            public=ROOT/'dist'/('plugin.video.lumacube-%s.zip' % VERSION)
            filename='plugin.video.lumacube/resources/config.local.json'
            with zipfile.ZipFile(private) as z: self.assertEqual(json.loads(z.read(filename)),{'tmdb_api_key':'a'*32})
            with zipfile.ZipFile(public) as z: self.assertNotIn(filename,z.namelist())
            self.assertEqual(private.stat().st_mode & 0o777, 0o600)
            private.unlink()
    def test_invalid_key_fails_without_exposing_input(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'input.json';path.write_text(json.dumps({'tmdb_api_key':'not-a-valid-key'}))
            r=subprocess.run([sys.executable,str(ROOT/'scripts/build.py'),'--config',str(path)],capture_output=True,text=True)
            self.assertNotEqual(r.returncode,0);self.assertNotIn('not-a-valid-key',r.stderr)
