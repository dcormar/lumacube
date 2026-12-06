"""Build public add-on ZIP or an explicit private ZIP with a local TMDB key."""
import argparse
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
addon = root / 'plugin.video.lumacube'
parser = argparse.ArgumentParser()
parser.add_argument('--config', type=Path, help='Archivo JSON privado, nunca se incluye en el repositorio')
args = parser.parse_args()
version = ET.parse(addon/'addon.xml').getroot().get('version')
private_config = None
if args.config:
    try:
        private_config = json.loads(args.config.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise SystemExit('No se pudo leer el archivo de configuración privado')
    key = private_config.get('tmdb_api_key') if isinstance(private_config, dict) else None
    if not isinstance(key, str) or not re.fullmatch(r'[a-fA-F0-9]{32}', key):
        raise SystemExit('La configuración debe contener una clave API v3 de TMDB válida')
    private_config = {'tmdb_api_key': key}
name = 'plugin.video.lumacube-%s%s.zip' % (version, '-PRIVADO' if private_config else '')
target = root/'dist'/name
target.parent.mkdir(exist_ok=True)
fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600 if private_config else 0o644)
try:
    if private_config: os.fchmod(fd, 0o600)
    with os.fdopen(fd, 'wb') as out, ZipFile(out, 'w', ZIP_DEFLATED) as z:
        for path in sorted(addon.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc' and path.name != 'config.local.json':
                z.write(path, path.relative_to(root))
        if private_config:
            z.writestr('plugin.video.lumacube/resources/config.local.json', json.dumps(private_config))
except Exception:
    target.unlink(missing_ok=True)
    raise
print(target)
