import json
import os
from pathlib import Path
import tempfile
from reminica.models.preset import Preset


def xdg(kind):
    defaults = {'config': '.config', 'cache': '.cache', 'data': '.local/share'}
    root = Path(os.environ.get(f'XDG_{kind.upper()}_HOME', Path.home() / defaults[kind])) / 'reminica'
    root.mkdir(parents=True, exist_ok=True)
    return root


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w') as file:
            json.dump(data, file, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def load_presets():
    path = xdg('config') / 'presets.json'
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    if not isinstance(data, list):
        raise ValueError('Saved presets must be a JSON list.')
    return [Preset.from_dict(item) for item in data]


def save_presets(presets):
    write_json(xdg('config') / 'presets.json', [p.to_dict() for p in presets])
