"""Standalone GUI integration check; run separately from the QCoreApplication tests.

QT_QPA_PLATFORM=offscreen QT_QPA_PLATFORMTHEME= .venv/bin/python tests/ui_smoke.py
Pass --screenshots /path/to/folder to retain visual QA images.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--screenshots', type=Path)
args = parser.parse_args()
tmp = tempfile.TemporaryDirectory(prefix='reminica-ui-test-')
root = Path(tmp.name)
os.environ['XDG_CONFIG_HOME'] = str(root/'config')
os.environ['XDG_CACHE_HOME'] = str(root/'cache')
source = root/'source footage 日本.mp4'
subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=640x480:rate=30',
    '-f','lavfi','-i','sine=frequency=900:sample_rate=48000','-t','2',
    '-c:v','libx264','-threads','2','-c:a','aac',str(source)],check=True,timeout=30)
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QFileDialog, QTextEdit
from reminica.ui.window import Window
from reminica.ui.theme import apply_theme
from reminica.core.media import probe

app = QApplication([])
app.setStyle('Fusion')
window = Window()
window.show()
errors = []
window.error = lambda title, text: errors.append((title,str(text)))
window.import_files([source])
state = {'stage': 0, 'beats': 0, 'frames': 0}
window.sink.videoFrameChanged.connect(lambda frame: state.update(frames=state['frames']+int(frame.isValid())))


def screenshot(name):
    if args.screenshots:
        args.screenshots.mkdir(parents=True,exist_ok=True)
        window.grab().save(str(args.screenshots/f'{name}.png'))


def check():
    state['beats'] += 1
    stage = state['stage']
    if stage == 0 and window.proxy:
        assert not window.canvas.processed.isNull()
        apply_theme('Dark')
        screenshot('dark')
        apply_theme('Light')
        screenshot('light')
        window.fullscreen()
        window._exit_fullscreen()
        window.settings.controls['fps'].setValue(15)
        state['stage'] = 1
    elif stage == 1 and window.proxy:
        assert probe(window.proxy).fps == 15
        window.output_dir.setText(str(root/'exports'))
        window.export_current()
        state['stage'] = 2
    elif stage == 2 and window.queue.jobs and window.queue.jobs[0].state in ('Complete','Failed'):
        job = window.queue.jobs[0]
        assert job.state == 'Complete', job.error
        assert probe(job.output).fps == 15
        window.mode.setCurrentText('Processed clip')
        window._play()
        state['stage'] = 3
    elif stage == 3 and state['frames'] >= 3:
        window.mode.setCurrentText('Original')
        window._play()
        state['original_start'] = state['frames']
        state['stage'] = 4
    elif stage == 4 and state['frames'] >= state['original_start']+3:
        window.player.stop()
        QFileDialog.getOpenFileName = lambda *a,**kw: (str(source),'')
        window.analyze()
        state['stage'] = 5
    elif stage == 5:
        modal = app.activeModalWidget()
        if modal and modal.findChild(QTextEdit):
            report = modal.findChild(QTextEdit).toPlainText()
            assert 'Mean loudness:' in report and 'Approximate frequency bandwidth:' in report
            assert 'unavailable' not in report.split('Audio measurement')[1]
            assert window.custom
            modal.accept()
            window.resize(1000,680)
            state['stage'] = 6
    elif stage == 6 and window.proxy:
        screenshot('compact')
        assert window.canvas.geometry().bottom() < window.timeline.geometry().top()
        assert not errors, errors
        print(f'GUI integration passed: import, settings, encoded preview, export, two playback modes, reference analysis, themes, fullscreen, compact layout. Event-loop ticks: {state["beats"]}')
        finish(0)


def finish(code):
    timer.stop()
    window.close()
    app.exit(code)


# Exceptions in Python Qt slots must fail the process rather than only print a traceback.
def exception_hook(kind, value, traceback):
    sys.__excepthook__(kind,value,traceback)
    finish(1)


sys.excepthook = exception_hook
timer = QTimer()
timer.timeout.connect(check)
timer.start(100)
QTimer.singleShot(35000,lambda: (print('GUI test timed out:',state,window.status.text(),errors),finish(1)))
code = app.exec()
tmp.cleanup()
raise SystemExit(code)
