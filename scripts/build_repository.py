"""Build Kodi's repository index, checksum, add-on ZIP and bootstrap ZIP."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
addon = root/'plugin.video.lumacube'
repo = root/'repository.lumacube'
index = root/'kodi-repo'
release = index/'plugin.video.lumacube'
release.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable,str(root/'scripts/build.py')],check=True)
version = ET.parse(addon/'addon.xml').getroot().get('version')
source = root/'dist'/('plugin.video.lumacube-%s.zip' % version)
shutil.copy2(source,release/source.name)
contents = b'<?xml version="1.0" encoding="UTF-8"?>\n<addons>\n' + (addon/'addon.xml').read_bytes().split(b'?>',1)[-1].strip() + b'\n</addons>\n'
ET.fromstring(contents)
(index/'addons.xml').write_bytes(contents)
(index/'addons.xml.md5').write_text(hashlib.md5(contents).hexdigest(),encoding='ascii')
repo_version = ET.parse(repo/'addon.xml').getroot().get('version')
bootstrap = root/'dist'/('repository.lumacube-%s.zip' % repo_version)
with ZipFile(bootstrap,'w',ZIP_DEFLATED) as z:
    for path in sorted(repo.rglob('*')):
        if path.is_file(): z.write(path,path.relative_to(root))
shutil.copy2(bootstrap,index/bootstrap.name)
shutil.copy2(bootstrap,root/bootstrap.name)
shutil.copy2(source,root/source.name)
(root/'index.html').write_text('<!doctype html>\n<html lang="es"><head><meta charset="utf-8"><title>LumaCube — repositorio Kodi</title></head>\n<body><h1>LumaCube — repositorio Kodi</h1><p>Instala este archivo ZIP desde Kodi:</p>\n<a href="%s">%s</a>\n<a href="%s">%s</a>\n</body></html>\n' % (bootstrap.name, bootstrap.name, source.name, source.name), encoding='utf-8')
print(bootstrap)
