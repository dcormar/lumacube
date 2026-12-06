"""Optional bundled private build configuration; an explicit Kodi setting wins."""
import json
import os

def tmdb_key(addon_dir, setting):
    if setting and setting.strip(): return setting.strip()
    try:
        with open(os.path.join(addon_dir, 'resources', 'config.local.json'), encoding='utf-8') as f:
            value = json.load(f).get('tmdb_api_key', '')
            return value.strip() if isinstance(value, str) else ''
    except (OSError, ValueError, AttributeError):
        return ''
