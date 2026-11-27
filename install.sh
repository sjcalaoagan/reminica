#!/bin/sh
# Install from this checkout on Arch Linux / CachyOS. Run as your normal user.
set -eu

PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
VENV_PYTHON="$PROJECT_DIR/.venv/bin/python"
# Ignore any activated environment: pacman's Qt bindings use Arch's Python.
SYSTEM_PYTHON=/usr/bin/python

if [ "$(id -u)" -eq 0 ]; then
    printf '%s\n' 'Run this installer as your normal user, without sudo. It requests sudo only for system packages.' >&2
    exit 1
fi

if ! command -v pacman >/dev/null 2>&1; then
    printf '%s\n' 'This installer supports Arch Linux and CachyOS (pacman required).' >&2
    exit 1
fi
if ! command -v sudo >/dev/null 2>&1; then
    printf '%s\n' 'Install sudo first; it is needed for system dependencies.' >&2
    exit 1
fi

printf '%s\n' 'Installing system dependencies (sudo may ask for your password)…'
# Distro Qt bindings support the system Python, including newly released versions.
sudo pacman -S --needed python python-pip ffmpeg pyside6 \
    qt6-multimedia-ffmpeg qt6-svg qt6-wayland xcb-util-cursor

if [ ! -e "$PROJECT_DIR/.venv" ]; then
    "$SYSTEM_PYTHON" -m venv --system-site-packages "$PROJECT_DIR/.venv"
elif [ ! -x "$VENV_PYTHON" ]; then
    printf '%s\n' 'The existing .venv is unusable. Move it aside and run this installer again.' >&2
    exit 1
fi

if ! "$VENV_PYTHON" -c 'from PySide6.QtWidgets import QApplication; from PySide6.QtMultimedia import QMediaPlayer; from PySide6.QtSvg import QSvgRenderer'; then
    printf '%s\n' 'The existing .venv cannot load Qt. Move it aside and rerun to create one using the system Qt packages.' >&2
    exit 1
fi

printf '%s\n' 'Installing Reminica in the project virtual environment…'
# Run system pip against the venv, even if that venv was created without pip.
# Qt comes from pacman or the existing venv, so do not download another Qt build.
"$SYSTEM_PYTHON" -m pip --python "$VENV_PYTHON" install --no-deps --editable "$PROJECT_DIR"
"$VENV_PYTHON" "$PROJECT_DIR/packaging/install-desktop.py"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${XDG_DATA_HOME:-$HOME/.local/share}/applications" || true
fi

printf '\n%s\n' 'Reminica is installed. Open it from your application menu, or run:'
printf '  "%s/.venv/bin/reminica"\n' "$PROJECT_DIR"
printf '%s\n' 'Keep this project directory in place; the launcher uses its virtual environment.'
