#!/bin/sh
set -eu
adb get-state >/dev/null
adb logcat -v time | grep -i --line-buffered -E 'lumacube|kodi'
