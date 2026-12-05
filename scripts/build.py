from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import xml.etree.ElementTree as ET
root=Path(__file__).resolve().parents[1]
addon=root/'plugin.video.lumacube'
version=ET.parse(addon/'addon.xml').getroot().get('version')
target=root/'dist'/('plugin.video.lumacube-%s.zip' % version)
target.parent.mkdir(exist_ok=True)
with ZipFile(target,'w',ZIP_DEFLATED) as z:
    for path in sorted(addon.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc': z.write(path,path.relative_to(root))
print(target)
