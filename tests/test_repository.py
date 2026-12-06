import hashlib
import re
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
class RepositoryTests(unittest.TestCase):
    def test_repository_has_valid_feed_and_zip(self):
        repo=ROOT/'kodi-repo'
        data=(repo/'addons.xml').read_bytes()
        self.assertEqual((repo/'addons.xml.md5').read_text(),hashlib.md5(data).hexdigest())
        addon=ET.fromstring(data).find('addon')
        self.assertEqual(addon.attrib['id'],'plugin.video.lumacube')
        archive=repo/'plugin.video.lumacube'/('plugin.video.lumacube-%s.zip' % addon.attrib['version'])
        with ZipFile(archive) as z:
            self.assertIsNone(z.testzip())
            self.assertIn('plugin.video.lumacube/resources/lib/lumacube/accounts.py',z.namelist())
            self.assertIn('plugin.video.lumacube/resources/media/tmdb-logo.svg',z.namelist())
    def test_kodi_http_directory_can_list_bootstrap_zip(self):
        html=(ROOT/'index.html').read_text(encoding='utf-8')
        # Kodi HTTPDirectory requires the decoded href and link label to match.
        entries=re.findall(r'<a href="([^"]*)"[^>]*>\s*(.*?)\s*</a>', html, re.I)
        zips=[href for href, label in entries if href == label and href.endswith('.zip')]
        repo_zips=[x for x in zips if x.startswith('repository.lumacube-')]
        addon_zips=[x for x in zips if x.startswith('plugin.video.lumacube-')]
        self.assertEqual(len(repo_zips),1);self.assertEqual(len(addon_zips),1)
        self.assertEqual((ROOT/repo_zips[0]).read_bytes(), (ROOT/'kodi-repo'/repo_zips[0]).read_bytes())
        self.assertEqual((ROOT/addon_zips[0]).read_bytes(), (ROOT/'kodi-repo'/'plugin.video.lumacube'/addon_zips[0]).read_bytes())

    def test_bootstrap_index_urls(self):
        xml=ET.parse(ROOT/'repository.lumacube'/'addon.xml')
        block=xml.find('.//extension[@point="xbmc.addon.repository"]/dir')
        self.assertIsNotNone(block)
        for name in ('info','checksum','datadir'):
            self.assertTrue(block.find(name).text.startswith('https://raw.githubusercontent.com/dcormar/lumacube/main/kodi-repo/'))
