"""Asynchronous subprocesses; no shell and no blocking waits on the GUI thread."""
from PySide6.QtCore import QObject, QProcess, Signal, QTimer


class Process(QObject):
    done = Signal(bool, bytes, str)
    progress = Signal(float, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proc = QProcess(self)
        self.proc.readyReadStandardOutput.connect(self._read)
        self.proc.readyReadStandardError.connect(self._error)
        self.proc.finished.connect(self._finished)
        self.proc.errorOccurred.connect(self._failed)
        self.output = bytearray()
        self.errors = bytearray()
        self.pending = ''
        self.cancelled = False
        self.settled = True
        self.collect = True

    def start(self, program, args, collect=True):
        self.output.clear()
        self.errors.clear()
        self.pending = ''
        self.cancelled = False
        self.settled = False
        self.collect = collect
        self.proc.start(program, [str(a) for a in args])

    def _read(self):
        data = bytes(self.proc.readAllStandardOutput())
        if self.collect:
            self.output.extend(data)
        self.pending += data.decode(errors='replace')
        while '\n' in self.pending:
            line, self.pending = self.pending.split('\n', 1)
            key, _, value = line.partition('=')
            if key == 'out_time_us':
                try:
                    self.progress.emit(max(0, int(value)/1_000_000), '')
                except ValueError:
                    pass
            elif key == 'speed':
                self.progress.emit(-1, value.strip())
        # Binary output such as PNG has no progress lines.
        if len(self.pending) > 65536:
            self.pending = ''

    def _error(self):
        self.errors.extend(bytes(self.proc.readAllStandardError()))
        self.errors = self.errors[-65536:]

    def _failed(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._finish(False, self.proc.errorString())

    def _finished(self, code, status):
        self._read()
        self._error()
        ok = code == 0 and status == QProcess.ExitStatus.NormalExit and not self.cancelled
        self._finish(ok, 'Cancelled' if self.cancelled else self.errors.decode(errors='replace').strip())

    def _finish(self, ok, error):
        if not self.settled:
            self.settled = True
            self.done.emit(ok, bytes(self.output), error)

    def cancel(self):
        if self.settled:
            return
        self.cancelled = True
        self.proc.terminate()
        QTimer.singleShot(1500, self._kill_if_cancelled)

    def _kill_if_cancelled(self):
        if self.cancelled and not self.settled:
            self.proc.kill()
