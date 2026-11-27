#!/usr/bin/env python3
"""Install the source checkout's launcher and icon for the current user."""
import os
from pathlib import Path
import shutil

root = Path(__file__).resolve().parent.parent
launcher = root / '.venv/bin/reminica'
if not launcher.is_file():
    raise SystemExit('First install the application in .venv: .venv/bin/pip install -e .')
data = Path(os.environ.get('XDG_DATA_HOME', Path.home()/'.local/share'))
applications = data / 'applications'
icons = data / 'icons/hicolor/scalable/apps'
applications.mkdir(parents=True, exist_ok=True)
icons.mkdir(parents=True, exist_ok=True)
# Escape a quoted Desktop Entry Exec argument (including the desktop string layer).
quoted = str(launcher)
for old, new in [('\\', '\\\\'), ('"', '\\"'), ('`', '\\`'), ('$', '\\$')]:
    quoted = quoted.replace(old, new)
quoted = quoted.replace('\\', '\\\\').replace('%', '%%')
text = (root/'packaging/io.github.reminica.Reminica.desktop').read_text()
text = text.replace('Exec=reminica %F', f'Exec="{quoted}" %F')
(applications/'io.github.reminica.Reminica.desktop').write_text(text)
shutil.copyfile(root/'reminica/resources/reminica.svg', icons/'io.github.reminica.Reminica.svg')
print(f'Installed Reminica launcher in {applications}. Keep this checkout and .venv in place.')
