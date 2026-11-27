from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import os
import time
import uuid
from PySide6.QtCore import QObject, Signal, QTimer
from reminica.core.process import Process
from reminica.core.pipeline import command
from reminica.models.preset import Preset
from reminica.core.media import Media


@dataclass
class Job:
    media: Media
    preset: Preset
    output: Path
    state: str = 'Waiting'
    fraction: float = 0
    speed: str = ''
    error: str = ''
    temp: Path | None = None
    started: float = 0


class ExportQueue(QObject):
    changed = Signal()
    idle = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.jobs = []
        self.active = None
        self.running = False
        self.encoders = None
        self.process = Process(self)
        self.process.progress.connect(self._progress)
        self.process.done.connect(self._done)

    def add(self, media, preset, output):
        output = Path(output).absolute()
        if output.resolve() == Path(media.path).resolve():
            raise ValueError('An export may not replace its source.')
        if output.exists() or any(j.output == output and j.state != 'Cancelled' for j in self.jobs):
            raise ValueError(f'Output already exists or is queued: {output.name}')
        self.jobs.append(Job(media, preset.copy(), output))
        self.changed.emit()

    def start(self):
        self.running = True
        self._next()

    def _next(self):
        if self.active or not self.running:
            return
        self.active = next((j for j in self.jobs if j.state == 'Waiting'), None)
        if not self.active:
            self.running = False
            self.idle.emit()
            return
        j = self.active
        self.process.cancelled = False
        try:
            j.output.parent.mkdir(parents=True, exist_ok=True)
            if j.output.exists():
                raise ValueError('The destination now exists. Choose another output name.')
            j.temp = j.output.with_name(f'.{j.output.stem}.{uuid.uuid4().hex}.partial.{j.preset.container}')
            args = command(j.preset, j.media, j.temp, available=self.encoders)
            j.state, j.started = 'Encoding', time.monotonic()
            self.process.start('ffmpeg', args, collect=False)
        except (ValueError, OSError) as error:
            self._done(False, b'', str(error))
        self.changed.emit()

    def _progress(self, seconds, speed):
        if self.active:
            if seconds >= 0:
                self.active.fraction = min(.999, seconds/self.active.media.duration)
            if speed:
                self.active.speed = speed
            self.changed.emit()

    def _done(self, ok, data, error):
        j = self.active
        if not j:
            return
        if ok:
            try:
                # Atomic exclusive publication: never clobber a file created mid-export.
                os.link(j.temp, j.output)
                j.state, j.fraction = 'Complete', 1
            except OSError as exc:
                ok, error = False, str(exc)
        if not ok:
            j.state = 'Cancelled' if self.process.cancelled else 'Failed'
            j.error = error or 'FFmpeg did not produce a valid output.'
        if j.temp:
            j.temp.unlink(missing_ok=True)
        self.active = None
        self.changed.emit()
        QTimer.singleShot(0, self._next)

    def cancel(self):
        self.running = False
        for j in self.jobs:
            if j.state == 'Waiting':
                j.state = 'Cancelled'
        if self.active:
            self.process.cancel()
        self.changed.emit()

    def retry(self):
        for j in self.jobs:
            if j.state in ('Failed', 'Cancelled') and not j.output.exists():
                j.state, j.fraction, j.error = 'Waiting', 0, ''
        self.start()
