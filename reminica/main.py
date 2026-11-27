import shutil
import sys
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox


def main():
    # Leave platform selection to Qt: Wayland on Wayland, XCB on X11.
    app = QApplication(sys.argv)
    app.setApplicationName('Reminica')
    app.setDesktopFileName('io.github.reminica.Reminica')
    app.setOrganizationName('Reminica')
    app.setStyle('Fusion')
    missing = [x for x in ('ffmpeg', 'ffprobe') if shutil.which(x) is None]
    if missing:
        QMessageBox.critical(None, 'Media tools missing', 'Install FFmpeg and FFprobe before starting Reminica.\n\nArch / CachyOS: sudo pacman -S ffmpeg\n\nMissing: '+', '.join(missing))
        return 1
    from reminica.ui.window import Window
    window = Window()
    window.show()
    inputs = [str(Path(p).absolute()) for p in sys.argv[1:] if not p.startswith('-') and Path(p).is_file()]
    if inputs:
        QTimer.singleShot(0, lambda: window.import_files(inputs))
    return app.exec()


if __name__ == '__main__':
    raise SystemExit(main())
