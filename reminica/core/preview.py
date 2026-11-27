from collections import OrderedDict
import hashlib
import json
from pathlib import Path
import tempfile
from PySide6.QtCore import QObject, Signal, QTimer
from reminica.core.process import Process
from reminica.core.pipeline import command, dimensions, framing_filters
from reminica.core.storage import xdg


class Preview(QObject):
    ready = Signal(str, bytes, bytes, float)
    status = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.directory = tempfile.TemporaryDirectory(prefix='session-', dir=xdg('cache'))
        self.cache = OrderedDict()
        self.process = Process(self)
        self.process.done.connect(self._done)
        self.request = None
        self.current = None
        self.phase = ''
        self.generation = 0
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(450)
        self.timer.timeout.connect(self._begin)

    def schedule(self, media, preset, position):
        self.generation += 1
        self.request = (media, preset.copy(), min(position, max(0, media.duration-.15)), self.generation)
        self.timer.start()
        if not self.process.settled:
            self.process.cancel()

    def invalidate(self):
        self.generation += 1
        self.request = None
        self.timer.stop()
        self.process.cancel()

    def _begin(self):
        if not self.process.settled or self.request is None:
            return
        m, p, pos, generation = self.request
        self.current = self.request
        self.request = None
        try:
            stat = Path(m.path).stat()
        except OSError as error:
            self.status.emit(str(error))
            return
        self.key = hashlib.sha256(json.dumps([m.path, stat.st_mtime_ns, stat.st_size, p.to_dict(), round(pos, 3)], sort_keys=True).encode()).hexdigest()
        if self.key in self.cache:
            self.cache.move_to_end(self.key)
            self.ready.emit(*self.cache[self.key])
            return
        self.path = Path(self.directory.name) / f'{self.key}.{p.container}'
        try:
            self.path.unlink(missing_ok=True)
            args = command(p, m, self.path, start=pos, duration=min(5, m.duration-pos))
        except (ValueError, OSError) as error:
            self.status.emit(str(error))
            return
        self.phase = 'clip'
        self.status.emit('Rendering a five-second compression preview…')
        self.process.start('ffmpeg', args, collect=False)

    def _frame(self, path, position, original=False):
        filters = ['scale=1280:720:force_original_aspect_ratio=decrease']
        if original:
            m,p,_,_=self.current
            w,h=dimensions(p,m)
            factor=min(1280/w,720/h)
            view=p.copy(width=max(2,int(w*factor)//2*2),height=max(2,int(h*factor)//2*2),aspect='Resolution')
            filters=framing_filters(view,m)
            if m.hdr:
                filters=['zscale=t=linear:npl=100','format=gbrpf32le','zscale=p=bt709','tonemap=tonemap=hable:desat=0','zscale=t=bt709:m=bt709:r=tv',*filters]
        stream = f'0:{self.current[0].video["index"]}' if original else '0:v:0'
        self.process.start('ffmpeg', ['-v', 'error', '-nostdin', '-ss', str(position), '-i', str(path), '-map', stream, '-frames:v', '1', '-vf', ','.join(filters), '-threads', '1', '-f', 'image2pipe', '-vcodec', 'png', 'pipe:1'])

    def _done(self, ok, data, error):
        if self.current is None:
            return
        m, p, pos, generation = self.current
        if generation != self.generation or not ok:
            if hasattr(self, 'path'):
                self.path.unlink(missing_ok=True)
            if generation == self.generation:
                self.status.emit(error[-1200:] or 'Could not generate preview.')
            if self.request:
                self.timer.start()
            return
        if self.phase == 'clip':
            self.phase = 'original'
            self._frame(m.path, pos, original=True)
        elif self.phase == 'original':
            self.original = data
            self.phase = 'processed'
            self._frame(self.path, 0)
        elif self.phase == 'processed':
            result = (str(self.path), self.original, data, pos)
            self.cache[self.key] = result
            while len(self.cache) > 8:
                _, old = self.cache.popitem(last=False)
                Path(old[0]).unlink(missing_ok=True)
            self.ready.emit(*result)
            self.status.emit('Preview ready · same encoding settings as export')
            if self.request:
                self.timer.start()

    def close(self):
        self.invalidate()
        # QProcess cancellation completes asynchronously; cleanup follows settlement.
        if self.process.settled:
            self.directory.cleanup()
