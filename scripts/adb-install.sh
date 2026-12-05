#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
python3 "$ROOT/scripts/build.py"
adb get-state >/dev/null
adb shell mkdir -p /sdcard/Download
adb push "$ROOT/dist/plugin.video.lumacube-0.2.0.zip" /sdcard/Download/
echo 'ZIP copiado a Download. En Kodi: Complementos > Instalar desde archivo ZIP > Download.'
