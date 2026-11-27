from __future__ import annotations
import json
import math
import re
import shlex
import shutil
import time
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QTimer, QSettings
from PySide6.QtGui import QAction, QImage, QKeySequence, QIcon
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QVideoSink
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSplitter, QListWidget, QListWidgetItem, QFileDialog, QComboBox,
    QSlider, QLineEdit, QProgressBar, QMessageBox, QInputDialog, QTreeWidget,
    QTreeWidgetItem, QAbstractItemView, QDialog, QTextEdit)
from reminica.models.preset import Preset, builtins
from reminica.core.storage import load_presets, save_presets, write_json, xdg
from reminica.core.media import Media, probe_args
from reminica.core.pipeline import command, dimensions, estimated_bytes, validate
from reminica.core.process import Process
from reminica.core.preview import Preview
from reminica.core.export_queue import ExportQueue
from reminica.core.analyzer import reference_preset
from reminica.ui.settings import Settings
from reminica.ui.canvas import Canvas
from reminica.ui.theme import apply_theme


def timestamp(seconds):
    seconds = max(0, seconds)
    return f'{int(seconds)//60:02d}:{int(seconds)%60:02d}.{int(seconds*100)%100:02d}'


def button(text, callback, primary=False):
    widget = QPushButton(text)
    widget.clicked.connect(callback)
    if primary:
        widget.setObjectName('primary')
    return widget


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Reminica · Digital camera studio')
        self.setWindowIcon(QIcon(str(Path(__file__).parents[1]/'resources/reminica.svg')))
        self.resize(1400, 880)
        self.setMinimumSize(1000, 680)
        self.setAcceptDrops(True)
        self.config = QSettings('Reminica', 'Reminica')
        self.media = None
        self.position = 0
        self.items = []
        self.loading = False
        self.closing = False
        self.imports = []
        self.probing = None
        self.encoders = None
        self.proxy = None
        self.proxy_start = 0
        self.custom = []
        try:
            self.custom = load_presets()
        except (ValueError, OSError) as error:
            QTimer.singleShot(0, lambda e=str(error): self.error('Could not load custom presets', e))
        self.probe = Process(self)
        self.probe.done.connect(self._probed)
        self.analysis = Process(self)
        self.analysis.done.connect(self._analyzed_audio)
        self.preview = Preview(self)
        self.preview.ready.connect(self._preview_ready)
        self.preview.status.connect(self._status)
        self.queue = ExportQueue(self)
        self.queue.changed.connect(self._queue_changed)
        self.queue.idle.connect(lambda: self._status('Export queue finished.'))
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._video_frame)
        self.player.positionChanged.connect(self._play_position)
        self.player.errorOccurred.connect(lambda _, message: self._status('Playback: ' + message))
        self._build()
        self._menus()
        self._presets()
        self.theme.setCurrentText(self.config.value('theme', 'System'))
        apply_theme(self.theme.currentText())
        QApplication.instance().styleHints().colorSchemeChanged.connect(lambda _: apply_theme(self.theme.currentText()))
        geometry = self.config.value('geometry')
        if geometry:
            self.restoreGeometry(geometry)
        QTimer.singleShot(0, self._startup)

    def _build(self):
        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(20, 16, 20, 14)
        outer.setSpacing(14)
        header = QHBoxLayout()
        brand = QLabel('reminica')
        brand.setObjectName('brand')
        header.addWidget(brand)
        tagline = QLabel('  SMALL CAMERAS. BIG FEELINGS.')
        tagline.setObjectName('eyebrow')
        header.addWidget(tagline)
        header.addStretch()
        header.addWidget(button('Analyze reference…', self.analyze))
        self.theme = QComboBox()
        self.theme.addItems(['System', 'Light', 'Dark'])
        self.theme.setAccessibleName('Application theme')
        self.theme.currentTextChanged.connect(self._theme)
        header.addWidget(self.theme)
        outer.addLayout(header)
        splitter = QSplitter()
        splitter.setChildrenCollapsible(False)
        left = QWidget()
        left.setMinimumWidth(215)
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 12, 0)
        ll.addWidget(button('＋  Import videos', self.import_dialog, True))
        label = QLabel('YOUR FOOTAGE')
        label.setObjectName('eyebrow')
        ll.addWidget(label)
        self.files = QListWidget()
        self.files.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.files.setMinimumHeight(90)
        self.files.currentRowChanged.connect(self._select_file)
        ll.addWidget(self.files, 2)
        ll.addWidget(button('Remove selected', self.remove_file))
        label = QLabel('CAMERA PROFILES')
        label.setObjectName('eyebrow')
        ll.addWidget(label)
        self.presets = QListWidget()
        self.presets.setMinimumHeight(180)
        self.presets.currentRowChanged.connect(self._select_preset)
        ll.addWidget(self.presets, 3)
        ll.addWidget(button('Save as custom preset…', self.save_preset))
        ll.addWidget(button('Apply current settings to all', self.apply_all))
        center = QWidget()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(4, 0, 4, 0)
        top = QHBoxLayout()
        self.clip_title = QLabel('THE WORKSPACE')
        self.clip_title.setObjectName('eyebrow')
        self.clip_title.setTextFormat(Qt.TextFormat.PlainText)
        self.clip_title.setMinimumWidth(0)
        top.addWidget(self.clip_title, 1)
        self.mode = QComboBox()
        self.mode.addItems(['Compare frame', 'Processed clip', 'Original'])
        self.mode.setAccessibleName('Preview mode')
        self.mode.currentTextChanged.connect(self._mode)
        top.addWidget(self.mode)
        top.addWidget(button('Fullscreen', self.fullscreen))
        cl.addLayout(top)
        self.canvas = Canvas()
        cl.addWidget(self.canvas, 5)
        compare = QHBoxLayout()
        compare.addWidget(QLabel('Original'))
        self.comparison = QSlider(Qt.Orientation.Horizontal)
        self.comparison.setRange(0, 100)
        self.comparison.setValue(50)
        self.comparison.setAccessibleName('Before and after split')
        self.comparison.valueChanged.connect(self._split)
        self.canvas.splitChanged.connect(lambda x: self.comparison.setValue(round(x*100)))
        compare.addWidget(self.comparison)
        compare.addWidget(QLabel('Processed'))
        cl.addLayout(compare)
        self.timeline = QSlider(Qt.Orientation.Horizontal)
        self.timeline.setRange(0, 0)
        self.timeline.setAccessibleName('Source timeline position')
        self.timeline.sliderReleased.connect(self._seek)
        self.timeline.actionTriggered.connect(lambda _: QTimer.singleShot(0, self._seek))
        self.timeline.valueChanged.connect(lambda v: self.clock.setText(timestamp(v/1000)))
        cl.addWidget(self.timeline)
        transport = QHBoxLayout()
        self.play = button('Play preview', self._play)
        self.play.setEnabled(False)
        transport.addWidget(self.play)
        self.clock = QLabel('00:00.00')
        self.clock.setMinimumWidth(75)
        transport.addWidget(self.clock)
        self.length = QLabel('/ 00:00.00')
        self.length.setObjectName('muted')
        transport.addWidget(self.length)
        transport.addStretch()
        transport.addWidget(button('Refresh preview', self._schedule))
        cl.addLayout(transport)
        self.info = QLabel('Offline by design. Import a video or drop files into this window.')
        self.info.setObjectName('muted')
        self.info.setWordWrap(True)
        cl.addWidget(self.info)
        label = QLabel('EXPORT QUEUE')
        label.setObjectName('eyebrow')
        cl.addWidget(label)
        self.jobs = QTreeWidget()
        self.jobs.setHeaderLabels(['Video / profile', 'Status', 'Progress'])
        self.jobs.setRootIsDecorated(False)
        self.jobs.setMinimumHeight(105)
        self.jobs.setMaximumHeight(190)
        self.jobs.setColumnWidth(0, 235)
        self.jobs.itemDoubleClicked.connect(self._job_details)
        cl.addWidget(self.jobs, 1)
        queue_controls = QHBoxLayout()
        queue_controls.addWidget(button('Queue current', self.queue_current))
        queue_controls.addWidget(button('Queue all', self.queue_all))
        queue_controls.addWidget(button('Retry failed', self.queue.retry))
        cl.addLayout(queue_controls)
        self.settings = Settings()
        self.settings.changed.connect(self._settings_changed)
        splitter.addWidget(left)
        splitter.addWidget(center)
        splitter.addWidget(self.settings)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([225, 700, 390])
        outer.addWidget(splitter, 1)
        footer = QHBoxLayout()
        output = QVBoxLayout()
        path_row = QHBoxLayout()
        path_row.addWidget(QLabel('Output folder'))
        self.output_dir = QLineEdit(self.config.value('output_dir', str(Path.home()/'Videos')))
        self.output_dir.setAccessibleName('Output folder')
        path_row.addWidget(self.output_dir)
        path_row.addWidget(button('Browse…', self.choose_folder))
        output.addLayout(path_row)
        naming = QHBoxLayout()
        naming.addWidget(QLabel('Filename pattern'))
        self.pattern = QLineEdit(self.config.value('pattern', '{stem}_reminica'))
        self.pattern.setToolTip('Available fields: {stem}, {preset}, {n}. The container extension is added automatically.')
        self.pattern.setAccessibleName('Output filename pattern')
        naming.addWidget(self.pattern)
        self.estimate = QLabel('Estimated size: —')
        naming.addWidget(self.estimate)
        output.addLayout(naming)
        footer.addLayout(output, 1)
        self.export = button('Export current', self.export_current, True)
        footer.addWidget(self.export)
        footer.addWidget(button('Start queue', lambda: self.queue.start()))
        self.cancel = button('Cancel queue', lambda: self.queue.cancel())
        footer.addWidget(self.cancel)
        outer.addLayout(footer)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        outer.addWidget(self.progress)
        self.status = QLabel('Checking media tools…')
        self.status.setObjectName('muted')
        self.status.setWordWrap(True)
        outer.addWidget(self.status)
        self.setCentralWidget(root)
        self.canvas_home = cl
        self.timeline.actionTriggered.connect(lambda action: QTimer.singleShot(0, self._seek))

    def _menus(self):
        file_menu = self.menuBar().addMenu('File')
        for label, shortcut, callback in [('Import videos…','Ctrl+O',self.import_dialog),
            ('Analyze reference…','Ctrl+R',self.analyze), ('Export current','Ctrl+E',self.export_current),
            ('Copy FFmpeg command','Ctrl+Shift+C',self.copy_command), ('Quit','Ctrl+Q',self.close)]:
            action = QAction(label, self)
            action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(callback)
            file_menu.addAction(action)
        presets = self.menuBar().addMenu('Presets')
        for label, callback in [('Import JSON…', self.import_preset), ('Export current as JSON…', self.export_preset), ('Delete selected custom preset', self.delete_preset)]:
            action = presets.addAction(label)
            action.triggered.connect(callback)
        space = QAction('Play / pause', self)
        space.setShortcut(QKeySequence('Space'))
        space.triggered.connect(self._play)
        self.addAction(space)
        esc = QAction('Leave fullscreen', self)
        esc.setShortcut(QKeySequence('Escape'))
        esc.triggered.connect(self._exit_fullscreen)
        self.addAction(esc)
        about = self.menuBar().addMenu('Help').addAction('About Reminica')
        about.triggered.connect(lambda: QMessageBox.about(self, 'Reminica', 'Reminica 0.1.0\nAn offline digital-camera video studio.\n\nCamera profiles are artistic approximations.\nBuilt with Python, Qt 6, and FFmpeg.'))

    def _startup(self):
        missing = [name for name in ('ffmpeg', 'ffprobe') if not shutil.which(name)]
        if missing:
            self.error('Missing media tools', 'Install with: sudo pacman -S ffmpeg\nMissing: ' + ', '.join(missing))
            self.export.setEnabled(False)
            return
        self.capabilities = Process(self)
        self.capabilities.done.connect(self._capabilities)
        self.capabilities.start('ffmpeg', ['-hide_banner', '-encoders'])

    def _capabilities(self, ok, output, error):
        if not ok:
            self._status('Could not inspect FFmpeg encoders: ' + error[-300:])
            return
        self.encoders = {line.split()[1] for line in output.decode(errors='replace').splitlines() if len(line.split()) > 1 and line.strip().startswith(('V', 'A'))}
        self.queue.encoders = self.encoders
        self._status('Ready · FFmpeg detected · CPU encoding · all processing stays on this computer')

    def _theme(self, value):
        apply_theme(value)
        self.config.setValue('theme', value)

    def _status(self, text):
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setText(text[:1600])

    def error(self, title, text):
        QMessageBox.warning(self, title, str(text)[-4000:])

    def import_dialog(self):
        paths, _ = QFileDialog.getOpenFileNames(self, 'Import videos', '', 'Video files (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.mpg *.mpeg *.3gp *.mts *.m2ts);;All files (*)')
        self.import_files(paths)

    def import_files(self, paths):
        self.imports.extend((str(Path(p).absolute()), False) for p in paths if Path(p).is_file())
        self._next_import()

    def _next_import(self):
        if self.probing or not self.imports or self.closing:
            return
        self.probing = self.imports.pop(0)
        path, reference = self.probing
        self._status('Reading ' + Path(path).name + '…')
        self.probe.start('ffprobe', probe_args(path))

    def _probed(self, ok, data, error):
        if self.closing:
            self.probing = None
            return
        path, reference = self.probing
        self.probing = None
        try:
            if not ok:
                raise ValueError(error or 'FFprobe could not read this file.')
            media = Media.parse(path, data)
            if reference:
                preset, report = reference_preset(media)
                self.reference_result = (preset, report)
                if media.audio:
                    self._status('Measuring reference loudness and spectral roll-off…')
                    self.analysis.start('ffmpeg', ['-hide_banner', '-nostdin', '-i', path, '-t', '20', '-vn', '-af',
                        'aformat=channel_layouts=mono,aspectralstats=measure=rolloff,ametadata=print:file=-,volumedetect', '-f', 'null', '-'])
                else:
                    self._finish_reference('')
            else:
                item = QListWidgetItem(Path(path).name)
                item.setToolTip(path)
                self.items.append({'media': media, 'preset': self.settings.preset.copy()})
                self.files.addItem(item)
                self.files.setCurrentRow(len(self.items)-1)
        except (ValueError, KeyError, TypeError) as exc:
            self.error('Cannot read video', str(exc))
        QTimer.singleShot(0, self._next_import)

    def _select_file(self, index):
        if self.loading or not 0 <= index < len(self.items):
            return
        self.loading = True
        entry = self.items[index]
        self.media = entry['media']
        self.settings.load(entry['preset'])
        self.position = 0
        self.timeline.setRange(0, round(self.media.duration*1000))
        self.timeline.setValue(0)
        self.length.setText('/ ' + timestamp(self.media.duration))
        self.clip_title.setText(Path(self.media.path).name)
        hdr = ' · HDR → SDR' if self.media.hdr else ''
        self.info.setText(f'{self.media.width} × {self.media.height} · {self.media.fps:.2f} FPS · {"Audio" if self.media.audio else "Silent video"}{hdr}')
        self.loading = False
        self._schedule()
        self._estimate()

    def remove_file(self):
        index = self.files.currentRow()
        if index < 0:
            return
        self.loading = True
        self.items.pop(index)
        self.files.takeItem(index)
        self.loading = False
        self.media = None
        self.preview.invalidate()
        self.player.stop()
        if self.items:
            index = min(index, len(self.items)-1)
            self.files.setCurrentRow(index)
            self._select_file(index)
        else:
            self.timeline.setRange(0, 0)
            self.canvas.original = self.canvas.processed = self.canvas.frame = QImage()
            self.canvas.update()
            self.play.setEnabled(False)
            self.proxy = None
            self.clip_title.setText('THE WORKSPACE')
            self._estimate()

    def _presets(self):
        self.presets.blockSignals(True)
        self.presets.clear()
        self.profiles = builtins()+self.custom
        for index, p in enumerate(self.profiles):
            item = QListWidgetItem(p.name)
            item.setToolTip(('Custom preset' if index >= 7 else 'Editable camera-inspired profile') + '\n' + f'{p.width} × {p.height} · {p.fps:g} FPS')
            self.presets.addItem(item)
        self.presets.setCurrentRow(0)
        self.presets.blockSignals(False)

    def _select_preset(self, index):
        if 0 <= index < len(self.profiles):
            self.settings.load(self.profiles[index])
            self._settings_changed()

    def _settings_changed(self):
        index = self.files.currentRow()
        if 0 <= index < len(self.items):
            self.items[index]['preset'] = self.settings.preset.copy()
        self._estimate()
        self._schedule()

    def apply_all(self):
        for item in self.items:
            item['preset'] = self.settings.preset.copy()
        self._status(f'Current settings applied to {len(self.items)} imported videos. Queued jobs keep their saved settings.')

    def _persist_custom(self):
        save_presets(self.custom)
        self._presets()

    def save_preset(self):
        name, ok = QInputDialog.getText(self, 'Save custom preset', 'Preset name', text=self.settings.preset.name+' copy')
        if ok:
            try:
                p = self.settings.preset.copy(name=name.strip())
                p.validate()
                self.custom.append(p)
                self._persist_custom()
                self.presets.setCurrentRow(len(self.profiles)-1)
            except (ValueError, OSError) as error:
                self.error('Cannot save preset', error)

    def delete_preset(self):
        index = self.presets.currentRow()-len(builtins())
        if index >= 0:
            self.custom.pop(index)
            try:
                self._persist_custom()
            except OSError as error:
                self.error('Cannot save presets', error)

    def import_preset(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Import preset', '', 'JSON (*.json)')
        if path:
            try:
                self.custom.append(Preset.from_dict(json.loads(Path(path).read_text())))
                self._persist_custom()
                self.presets.setCurrentRow(len(self.profiles)-1)
            except (ValueError, OSError, TypeError) as error:
                self.error('Invalid preset', error)

    def export_preset(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Export preset', self.settings.preset.name+'.json', 'JSON (*.json)')
        if path:
            try:
                self.settings.preset.validate()
                write_json(path, self.settings.preset.to_dict())
            except (ValueError, OSError) as error:
                self.error('Cannot export preset', error)

    def _schedule(self):
        if not self.media or self.closing:
            return
        self.player.stop()
        self.player.setSource(QUrl())
        self.proxy = None
        self.play.setEnabled(False)
        self.canvas.original = self.canvas.processed = self.canvas.frame = QImage()
        self.canvas.update()
        try:
            validate(self.settings.preset, self.media, self.encoders)
            self.preview.schedule(self.media, self.settings.preset, self.position)
        except (ValueError, OSError) as error:
            self.preview.invalidate()
            self._status(str(error))

    def _preview_ready(self, path, original, processed, start):
        self.proxy, self.proxy_start = path, start
        self.canvas.original = QImage.fromData(original)
        self.canvas.processed = QImage.fromData(processed)
        self.canvas.frame = self.canvas.original if self.mode.currentText() == 'Original' else self.canvas.processed
        self.canvas.update()
        self.play.setEnabled(True)
        self._mode(self.mode.currentText())

    def _split(self, value):
        self.canvas.split = value/100
        self.canvas.update()

    def _mode(self, mode):
        self.player.stop()
        self.canvas.mode = mode
        if mode == 'Original' and self.media:
            self.player.setSource(QUrl.fromLocalFile(self.media.path))
            self.player.setPosition(round(self.position*1000))
            self.canvas.frame = self.canvas.original
        elif mode == 'Processed clip' and self.proxy:
            if not self.proxy_start <= self.position < self.proxy_start + min(5, self.media.duration-self.proxy_start):
                self._schedule()
                return
            self.player.setSource(QUrl.fromLocalFile(self.proxy))
            self.player.setPosition(round(max(0,self.position-self.proxy_start)*1000))
            self.canvas.frame = self.canvas.processed
        elif mode == 'Compare frame' and self.proxy:
            self.position = self.proxy_start
            self.timeline.setValue(round(self.position*1000))
        self.play.setText('Play original' if mode == 'Original' else 'Play preview')
        self.comparison.setEnabled(mode == 'Compare frame')
        self.canvas.update()

    def _seek(self):
        self.position = self.timeline.value()/1000
        self._schedule()

    def _play(self):
        if not self.media or not self.play.isEnabled():
            return
        if self.mode.currentText() == 'Compare frame':
            self.mode.setCurrentText('Processed clip')
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.play.setText('Resume')
        else:
            self.player.play()
            self.play.setText('Pause')

    def _video_frame(self, frame):
        if self.canvas.mode != 'Compare frame':
            image = frame.toImage()
            if not image.isNull():
                self.canvas.frame = image
                self.canvas.update()

    def _play_position(self, milliseconds):
        if self.player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
            return
        seconds = milliseconds/1000 + (self.proxy_start if self.mode.currentText() == 'Processed clip' else 0)
        self.position = seconds
        self.clock.setText(timestamp(seconds))
        if not self.timeline.isSliderDown():
            self.timeline.blockSignals(True)
            self.timeline.setValue(round(seconds*1000))
            self.timeline.blockSignals(False)

    def fullscreen(self):
        if not hasattr(self, 'preview_dialog') or self.preview_dialog is None:
            dialog = QDialog(self)
            dialog.setWindowTitle('Reminica · Preview · Esc to close')
            layout = QVBoxLayout(dialog)
            layout.addWidget(self.canvas)
            dialog.finished.connect(self._restore_canvas)
            self.preview_dialog = dialog
            dialog.showFullScreen()

    def _restore_canvas(self):
        # The preview's original layout remains alive while the widget is detached.
        self.canvas_home.insertWidget(1, self.canvas, 5)
        self.preview_dialog.deleteLater()
        self.preview_dialog = None

    def _exit_fullscreen(self):
        if getattr(self, 'preview_dialog', None):
            self.preview_dialog.close()

    def _estimate(self):
        if not self.media:
            self.estimate.setText('Estimated size: —')
            return
        size = estimated_bytes(self.settings.preset, self.media)
        self.estimate.setText(f'≈ {size/1_000_000:.1f} MB' if size is not None else 'Size varies with quality')
        self.estimate.setToolTip('Approximate bitrate-based size including 3% overhead. Very short clips may differ.')

    def choose_folder(self):
        path = QFileDialog.getExistingDirectory(self, 'Output folder', self.output_dir.text())
        if path:
            self.output_dir.setText(path)

    def output_path(self, media, preset, index):
        safe = re.sub(r'[^\w .-]', '_', preset.name)
        try:
            name = self.pattern.text().format(stem=Path(media.path).stem, preset=safe, n=index+1)
        except (KeyError, ValueError, IndexError, AttributeError) as error:
            raise ValueError('Use only {stem}, {preset}, and {n} in the filename pattern.') from error
        if not name.strip() or name in ('.','..') or '/' in name or '\\' in name or '\0' in name:
            raise ValueError('The filename pattern must produce a simple filename, without folders.')
        folder = Path(self.output_dir.text()).expanduser()
        if not self.output_dir.text().strip():
            raise ValueError('Choose an output folder.')
        return folder / f'{name}.{preset.container}'

    def queue_current(self):
        if self.media:
            self._enqueue([(self.media, self.settings.preset)])
        else:
            self._status('Import a video first.')

    def queue_all(self):
        self._enqueue([(x['media'], x['preset']) for x in self.items])

    def _enqueue(self, entries):
        try:
            pending = []
            for index, (media, preset) in enumerate(entries):
                validate(preset, media, self.encoders)
                output = self.output_path(media, preset, len(self.queue.jobs)+index)
                if output.resolve() == Path(media.path).resolve() or output.exists() or output in [p[2] for p in pending] or any(j.output.resolve() == output.resolve() for j in self.queue.jobs if j.state != 'Cancelled'):
                    raise ValueError(f'Output name is already used or would replace the original: {output.name}. Change the naming pattern (for example, add {{n}}).')
                pending.append((media, preset, output))
            for media, preset, output in pending:
                self.queue.add(media, preset, output)
            self._status(f'Added {len(pending)} video(s) to the export queue.')
            return bool(pending)
        except (ValueError, OSError) as error:
            self.error('Cannot queue export', error)
            return False

    def export_current(self):
        if self.media and self._enqueue([(self.media, self.settings.preset)]):
            self.queue.start()

    def _queue_changed(self):
        self.jobs.clear()
        total = sum(j.media.duration for j in self.queue.jobs)
        done = sum(j.media.duration*j.fraction for j in self.queue.jobs)
        for j in self.queue.jobs:
            row = QTreeWidgetItem([Path(j.media.path).name+'\n'+j.preset.name, j.state, f'{j.fraction:.0%}'])
            row.setToolTip(0, str(j.output))
            row.setToolTip(1, j.error or j.state)
            self.jobs.addTopLevelItem(row)
        self.progress.setValue(round(1000*done/total) if total else 0)
        if self.queue.active:
            j = self.queue.active
            elapsed = time.monotonic()-j.started
            eta = elapsed*(1-j.fraction)/j.fraction if j.fraction > .01 else 0
            self._status(f'Exporting {j.output.name} · {j.fraction:.1%} · {j.speed or "measuring speed"} · ETA {timestamp(eta) if eta else "…"}')
        self.cancel.setEnabled(self.queue.active is not None or any(j.state == 'Waiting' for j in self.queue.jobs))

    def _job_details(self, item, column):
        index = self.jobs.indexOfTopLevelItem(item)
        if 0 <= index < len(self.queue.jobs):
            job = self.queue.jobs[index]
            QMessageBox.information(self, 'Export details', f'{job.output}\n\n{job.state}\n{job.error}')

    def copy_command(self):
        if self.media:
            try:
                path = self.output_path(self.media, self.settings.preset, 0)
                args = command(self.settings.preset, self.media, path, available=self.encoders)
                QApplication.clipboard().setText(shlex.join(['ffmpeg', *args]))
                self._status('FFmpeg command copied to the clipboard.')
            except (ValueError, OSError) as error:
                self.error('Invalid settings', error)

    def analyze(self):
        if not self.analysis.settled or any(ref for _, ref in self.imports) or (self.probing and self.probing[1]):
            self._status('Reference analysis is already running.')
            return
        path, _ = QFileDialog.getOpenFileName(self, 'Analyze reference video')
        if path:
            self.imports.append((path, True))
            self._next_import()

    def _analyzed_audio(self, ok, data, error):
        if self.closing:
            return
        values = [float(x) for x in re.findall(r'lavfi\.aspectralstats\.1\.rolloff=([\d.]+)', data.decode(errors='replace'))]
        mean = re.search(r'mean_volume:\s*([-\w.]+) dB', error)
        peak = re.search(r'max_volume:\s*([-\w.]+) dB', error)
        extra = '\n\nAudio measurement · first 20 seconds, mono analysis\n'
        extra += f'Mean loudness: {mean.group(1) if mean else "unavailable"} dBFS\n'
        extra += f'Peak level: {peak.group(1) if peak else "unavailable"} dBFS\n'
        if values:
            values.sort()
            extra += f'Approximate frequency bandwidth: {values[len(values)//2]:.0f} Hz (median 85% spectral energy roll-off).\nContent-dependent estimate; not a recovered microphone cutoff.'
        else:
            extra += 'Frequency bandwidth unavailable with this FFmpeg build or audio content.'
        if not ok:
            extra += '\nAudio analysis failed: ' + error[-350:]
        self._finish_reference(extra)

    def _finish_reference(self, extra):
        preset, report = self.reference_result
        self.custom.append(preset)
        try:
            self._persist_custom()
            self.presets.setCurrentRow(len(self.profiles)-1)
        except OSError as error:
            self.error('Could not save reference preset', error)
        dialog = QDialog(self)
        dialog.setWindowTitle('Reference analysis · technical measurements')
        dialog.resize(640, 620)
        layout = QVBoxLayout(dialog)
        text = QTextEdit()
        text.setReadOnly(True)
        text.setPlainText(report+extra+'\n\nAn editable custom preset has been created.')
        layout.addWidget(text)
        layout.addWidget(button('Close', dialog.accept))
        dialog.exec()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and any(url.isLocalFile() for url in event.mimeData().urls()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.import_files([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])
        event.acceptProposedAction()

    def closeEvent(self, event):
        if not self.closing:
            self.closing = True
            self.config.setValue('geometry', self.saveGeometry())
            self.config.setValue('output_dir', self.output_dir.text())
            self.config.setValue('pattern', self.pattern.text())
            self.player.stop()
            self.player.setSource(QUrl())
            self.preview.invalidate()
            self.queue.cancel()
            self.probe.cancel()
            self.analysis.cancel()
        processes = [self.preview.process, self.queue.process, self.probe, self.analysis]
        if hasattr(self, 'capabilities'):
            processes.append(self.capabilities)
        if any(not p.settled for p in processes):
            event.ignore()
            QTimer.singleShot(80, self.close)
        else:
            self.preview.directory.cleanup()
            event.accept()
