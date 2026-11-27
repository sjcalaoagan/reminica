from __future__ import annotations

from dataclasses import asdict, dataclass, fields, replace
import json
import math


@dataclass
class Preset:
    name: str = "Nostalgic Digicam"
    width: int = 480
    height: int = 360
    aspect: str = "4:3"
    framing: str = "Center crop"
    crop_x: float = 0.5
    crop_y: float = 0.5
    fps: float = 13.0
    bitrate: int = 188
    maxrate: int = 250
    buffer: int = 376
    rate_control: str = "Bitrate"
    crf: int = 26
    gop: int = 26
    codec: str = "libx264"
    encoder_preset: str = "medium"
    container: str = "mp4"
    intensity: float = 1.0
    color_curve: bool = True
    brightness: float = 0.0
    contrast: float = 1.0
    saturation: float = 1.06
    gamma: float = 1.0
    exposure: float = 0.0
    blacks: float = 0.0
    highlights: float = 0.0
    temperature: float = 0.0
    tint: float = 0.0
    shadows: float = 0.0
    midtones: float = 0.0
    lights: float = 0.0
    blur: float = 0.7
    sharpen: float = 0.25
    bloom: float = 0.22
    bloom_radius: float = 5.0
    bloom_threshold: float = 0.65
    noise_luma: float = 4.0
    noise_chroma: float = 3.0
    temporal_noise: bool = True
    seed: int = 42
    vignette: float = 0.0
    aberration: float = 0.0
    distortion: float = 0.0
    fluctuations: float = 0.0
    white_balance_drift: float = 0.0
    color_bleed: float = 0.0
    color_bits: int = 8
    smear: float = 0.0
    audio_preset: str = "Old Digicam"
    effective_rate: int = 8000
    sample_rate: int = 32000
    audio_bitrate: int = 48
    channels: str = "Dual mono"
    volume: float = 0.0
    lowpass: float = 3000.0
    highpass: float = 80.0
    compressor: bool = False
    crush_bits: int = 16
    crush_mix: float = 0.25
    clipping: float = 0.0
    hiss: float = 0.0
    mute: bool = False
    remove_metadata: bool = True

    def copy(self, **changes):
        return replace(self, **changes)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("A preset must be a JSON object.")
        known = {f.name for f in fields(cls)}
        obj = cls(**{k: v for k, v in data.items() if k in known})
        obj.validate()
        return obj

    def validate(self):
        defaults = Preset()
        for f in fields(self):
            value, default = getattr(self, f.name), getattr(defaults, f.name)
            if isinstance(default, bool):
                valid = type(value) is bool
            elif f.type == 'float':
                valid = type(value) in (int, float) and math.isfinite(value)
            elif isinstance(default, int):
                valid = type(value) is int
            else:
                valid = isinstance(value, str)
            if not valid:
                raise ValueError(f"Invalid value for {f.name}.")
        for name, (lo, hi) in RANGES.items():
            if not lo <= getattr(self, name) <= hi:
                raise ValueError(f"{name} must be between {lo} and {hi}.")
        for name, values in CHOICES.items():
            if getattr(self, name) not in values:
                raise ValueError(f"Unsupported {name}: {getattr(self, name)}")
        if (self.width == 0) != (self.height == 0):
            raise ValueError("Use two dimensions, or zero for both to preserve source resolution.")
        if self.width % 2 or self.height % 2:
            raise ValueError("Output dimensions must be even.")
        if self.sample_rate not in (8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000):
            raise ValueError('AAC output sample rate must be 8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, or 48000 Hz.')
        if not self.name.strip() or len(self.name) > 120:
            raise ValueError("Preset name must contain 1–120 characters.")
        if self.rate_control == "Bitrate" and self.maxrate < self.bitrate:
            raise ValueError("Maximum bitrate must be at least the target bitrate.")


RANGES = {
    'width': (0, 8192), 'height': (0, 8192), 'fps': (1, 60),
    'bitrate': (16, 100000), 'maxrate': (16, 100000), 'buffer': (16, 200000),
    'crf': (0, 51), 'gop': (1, 600), 'crop_x': (0, 1), 'crop_y': (0, 1),
    'intensity': (0, 1), 'brightness': (-0.5, 0.5), 'contrast': (0.2, 2),
    'saturation': (0, 3), 'gamma': (0.2, 3), 'exposure': (-3, 3),
    'blacks': (-0.2, 0.2), 'highlights': (0, 0.4), 'temperature': (-1, 1),
    'tint': (-1, 1), 'shadows': (-1, 1), 'midtones': (-1, 1), 'lights': (-1, 1),
    'blur': (0, 4), 'sharpen': (0, 2), 'bloom': (0, 1), 'bloom_radius': (0.5, 30),
    'bloom_threshold': (0.1, 0.95), 'noise_luma': (0, 50), 'noise_chroma': (0, 50),
    'seed': (0, 2147483647), 'vignette': (0, 1), 'aberration': (0, 1),
    'distortion': (-0.3, 0.3), 'fluctuations': (0, 0.2), 'white_balance_drift': (0, 0.2),
    'color_bleed': (0, 4), 'color_bits': (3, 8), 'smear': (0, 1),
    'effective_rate': (4000, 48000), 'sample_rate': (8000, 48000),
    'audio_bitrate': (16, 320), 'volume': (-30, 18), 'lowpass': (0, 20000),
    'highpass': (0, 2000), 'crush_bits': (2, 16), 'crush_mix': (0, 1),
    'clipping': (0, 1), 'hiss': (0, 0.05),
}
CHOICES = {
    'aspect': ['Original', 'Resolution', '4:3', '3:2', '16:9', '1:1'],
    'framing': ['Center crop', 'Fit with padding', 'Stretch'],
    'rate_control': ['Bitrate', 'CRF'], 'codec': ['libx264', 'mpeg4', 'mjpeg', 'h263', 'libx265'],
    'encoder_preset': ['ultrafast', 'veryfast', 'fast', 'medium', 'slow'],
    'container': ['mp4', 'avi', 'mov', 'mkv'],
    'channels': ['Dual mono', 'Mono', 'Stereo'],
    'audio_preset': ['Original', 'Old Digicam', 'Cheap Microphone', 'Camcorder', 'Telephone', 'Early Mobile Phone', 'Custom'],
}
AUDIO_PRESETS = {
    'Original': dict(effective_rate=48000, sample_rate=48000, audio_bitrate=192, channels='Stereo', lowpass=0, highpass=0),
    'Old Digicam': dict(effective_rate=8000, sample_rate=32000, audio_bitrate=48, channels='Dual mono', lowpass=3000, highpass=80),
    'Cheap Microphone': dict(effective_rate=6000, sample_rate=32000, audio_bitrate=32, channels='Dual mono', lowpass=2600, highpass=160),
    'Camcorder': dict(effective_rate=16000, sample_rate=32000, audio_bitrate=96, channels='Stereo', lowpass=7200, highpass=60),
    'Telephone': dict(effective_rate=8000, sample_rate=32000, audio_bitrate=32, channels='Mono', lowpass=3400, highpass=300),
    'Early Mobile Phone': dict(effective_rate=6000, sample_rate=32000, audio_bitrate=24, channels='Mono', lowpass=2500, highpass=200),
}


def builtins():
    base = Preset()
    return [base,
        base.copy(name='Warm Summer', temperature=0.45, saturation=1.25, exposure=0.15, blur=0.9, bloom=0.3),
        base.copy(name='Cyber-shot Inspired', temperature=-0.3, shadows=-0.25, contrast=1.16, sharpen=0.8, bitrate=400, maxrate=550, buffer=800),
        base.copy(name='PowerShot Inspired', temperature=0.18, tint=-0.06, saturation=1.1, highlights=0.08, blur=0.85, bitrate=350, maxrate=500, buffer=700),
        base.copy(name='Nighttime Digicam', fps=10, noise_luma=15, noise_chroma=12, blacks=-0.06, gamma=0.85, tint=0.16, bitrate=120, maxrate=200, buffer=240),
        base.copy(name='Early Mobile Phone', width=176, height=144, aspect='Resolution', fps=10, bitrate=64, maxrate=96, buffer=128, blur=1.3, **dict(AUDIO_PRESETS['Early Mobile Phone'], audio_preset='Early Mobile Phone')),
        base.copy(name='Home Video 2008', width=640, height=480, fps=30, bitrate=1200, maxrate=1800, buffer=2400, blur=0.3, bloom=0.1, noise_luma=2, noise_chroma=1, saturation=1.02, **dict(AUDIO_PRESETS['Camcorder'], audio_preset='Camcorder')),
    ]
