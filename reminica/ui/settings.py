from PySide6.QtCore import Qt, Signal, QSignalBlocker
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QFormLayout, QTabWidget, QScrollArea,
    QComboBox, QCheckBox, QDoubleSpinBox, QSpinBox, QPushButton, QLabel, QHBoxLayout, QSlider)
from reminica.models.preset import Preset, RANGES, CHOICES, AUDIO_PRESETS

GROUPS = {
    'Video': [('width','Width · 0 = source'),('height','Height · 0 = source'),('aspect','Aspect ratio'),('framing','Framing'),('crop_x','Crop position X'),('crop_y','Crop position Y'),('fps','Frame rate · FPS')],
    'Color': [('color_curve','Digicam color curve'),('brightness','Brightness'),('contrast','Contrast'),('saturation','Saturation'),('gamma','Gamma'),('exposure','Exposure · stops'),('blacks','Black level'),('highlights','Highlight clipping'),('temperature','Temperature'),('tint','Green / magenta'),('shadows','Shadow warmth'),('midtones','Midtone warmth'),('lights','Highlight warmth')],
    'Lens': [('blur','Lens softness'),('sharpen','Digital sharpening'),('bloom','Highlight bloom'),('bloom_radius','Bloom radius'),('bloom_threshold','Bloom threshold'),('noise_luma','Luminance noise'),('noise_chroma','Chroma noise'),('temporal_noise','Temporal noise'),('seed','Noise seed'),('vignette','Vignette'),('aberration','Chromatic shift'),('distortion','Barrel / pincushion'),('fluctuations','Exposure drift'),('white_balance_drift','White balance drift'),('color_bleed','Chroma softness'),('color_bits','Color precision · bits'),('smear','Vertical highlight smear')],
    'Audio': [('audio_preset','Microphone profile'),('mute','Mute output'),('effective_rate','Effective rate · Hz'),('sample_rate','Output rate · Hz'),('audio_bitrate','Bitrate · kbps'),('channels','Channels'),('volume','Volume · dB'),('lowpass','Low-pass · Hz · 0 = off'),('highpass','High-pass · Hz · 0 = off'),('compressor','Dynamic compression'),('crush_bits','Bit depth'),('crush_mix','Bit reduction mix'),('clipping','Microphone clipping'),('hiss','Microphone hiss')],
    'Encoding': [('codec','Video encoder'),('container','Container'),('rate_control','Rate control'),('bitrate','Video bitrate · kbps'),('maxrate','Maximum · kbps'),('buffer','Buffer · kbits'),('crf','CRF / MJPEG quality'),('gop','GOP · frames'),('encoder_preset','Encoder speed'),('remove_metadata','Remove source metadata')],
}


class Settings(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.preset = Preset()
        self.baseline = self.preset.copy()
        self.loading = False
        self.controls = {}
        self.setMinimumWidth(295)
        layout = QVBoxLayout(self)
        label = QLabel('MAKE IT YOURS')
        label.setObjectName('eyebrow')
        layout.addWidget(label)
        self.name_label = QLabel(self.preset.name)
        self.name_label.setObjectName('panelTitle')
        layout.addWidget(self.name_label)
        intensity = QHBoxLayout()
        intensity.addWidget(QLabel('Effect intensity'))
        self.intensity = QSlider(Qt.Orientation.Horizontal)
        self.intensity.setRange(0, 100)
        self.intensity.setValue(100)
        self.intensity.setAccessibleName('Global effect intensity')
        self.intensity.valueChanged.connect(self._intensity)
        intensity.addWidget(self.intensity)
        self.intensity_label = QLabel('100%')
        intensity.addWidget(self.intensity_label)
        layout.addLayout(intensity)
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        layout.addWidget(tabs)
        for group, rows in GROUPS.items():
            content = QWidget()
            form = QFormLayout(content)
            form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            form.setVerticalSpacing(12)
            for key, label in rows:
                default = getattr(self.preset, key)
                if key in CHOICES:
                    control = QComboBox()
                    control.addItems(CHOICES[key])
                    control.currentTextChanged.connect(lambda value, k=key: self._set(k, value))
                elif isinstance(default, bool):
                    control = QCheckBox()
                    control.toggled.connect(lambda value, k=key: self._set(k, value))
                else:
                    control = QSpinBox() if isinstance(default, int) else QDoubleSpinBox()
                    control.setRange(*RANGES[key])
                    if isinstance(control, QDoubleSpinBox):
                        control.setDecimals(3 if key == 'hiss' else 2)
                        control.setSingleStep(.005 if key == 'hiss' else .05)
                    control.setKeyboardTracking(False)
                    control.valueChanged.connect(lambda value, k=key: self._set(k, value))
                control.setAccessibleName(label)
                control.setToolTip(label)
                self.controls[key] = control
                form.addRow(label, control)
            if group == 'Video':
                sizes = QComboBox()
                sizes.addItems(['Choose resolution…', 'Original', '176 × 144', '320 × 240', '480 × 360', '640 × 480', '720 × 480', '1280 × 720'])
                sizes.currentTextChanged.connect(self._resolution)
                form.insertRow(0, 'Quick resolution', sizes)
                note = QLabel('Aspect ratio can adjust output height.\nFPS drops frames; playback speed is preserved.')
                note.setWordWrap(True)
                form.addRow(note)
            if group == 'Audio':
                note = QLabel('AAC-LC output. Original keeps bandwidth and\nchannels; audio is re-encoded at high quality.')
                note.setWordWrap(True)
                form.addRow(note)
            if group == 'Lens':
                note = QLabel('Set an effect to zero to disable it.\nSmear and color shifts are artistic approximations.')
                note.setWordWrap(True)
                form.addRow(note)
            reset = QPushButton(f'Reset {group.lower()} to preset')
            reset.clicked.connect(lambda _, g=group: self._reset(g))
            form.addRow(reset)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.Shape.NoFrame)
            scroll.setWidget(content)
            tabs.addTab(scroll, group)
        self.load(self.preset)

    def _set(self, key, value):
        if self.loading:
            return
        setattr(self.preset, key, value)
        if key == 'audio_preset' and value in AUDIO_PRESETS:
            for k, v in AUDIO_PRESETS[value].items():
                setattr(self.preset, k, v)
            self._refresh()
        elif key in {k for k, _ in GROUPS['Audio']} - {'audio_preset', 'mute'}:
            self.preset.audio_preset = 'Custom'
            self._refresh()
        self.changed.emit()

    def _intensity(self, value):
        self.intensity_label.setText(f'{value}%')
        if not self.loading:
            self.preset.intensity = value/100
            self.changed.emit()

    def _resolution(self, value):
        if value == 'Original':
            self.preset.width = self.preset.height = 0
            self.preset.aspect = 'Original'
        elif ' × ' in value:
            self.preset.width, self.preset.height = map(int, value.split(' × '))
            self.preset.aspect = 'Resolution'
        else:
            return
        self._refresh()
        self.changed.emit()

    def _reset(self, group):
        for key, _ in GROUPS[group]:
            setattr(self.preset, key, getattr(self.baseline, key))
        self._refresh()
        self.changed.emit()

    def load(self, preset):
        self.preset = preset.copy()
        self.baseline = preset.copy()
        self._refresh()

    def _refresh(self):
        self.loading = True
        self.name_label.setText(self.preset.name)
        for key, control in self.controls.items():
            value = getattr(self.preset, key)
            if isinstance(control, QComboBox):
                control.setCurrentText(value)
            elif isinstance(control, QCheckBox):
                control.setChecked(value)
            else:
                control.setValue(value)
        self.intensity.setValue(round(self.preset.intensity*100))
        self.loading = False
