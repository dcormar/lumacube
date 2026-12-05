from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
root=Path(__file__).resolve().parents[1]
addon=root/'plugin.video.lumacube'
target=root/'dist'/'plugin.video.lumacube-0.2.0.zip'
target.parent.mkdir(exist_ok=True)
with ZipFile(target,'w',ZIP_DEFLATED) as z:
    for path in sorted(addon.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc': z.write(path,path.relative_to(root))
print(target)
