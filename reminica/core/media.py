from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
import json
import subprocess


@dataclass
class Media:
    path: str
    width: int
    height: int
    fps: float
    duration: float
    video: dict
    audio: dict | None
    raw: dict

    @property
    def display_size(self):
        try:
            sar = float(Fraction(self.video.get('sample_aspect_ratio', '1:1').replace(':', '/')))
        except (ValueError, ZeroDivisionError):
            sar = 1
        width, height = self.width * (sar if sar > 0 else 1), self.height
        rotation = next((s.get('rotation', 0) for s in self.video.get('side_data_list', []) if 'rotation' in s), 0)
        if round(float(rotation)) % 180:
            width, height = height, width
        return width, height

    @property
    def hdr(self):
        return self.video.get('color_transfer') in ('smpte2084', 'arib-std-b67')

    @classmethod
    def parse(cls, path, raw):
        if isinstance(raw, (str, bytes)):
            raw = json.loads(raw)
        streams = raw.get('streams', [])
        video = next((s for s in streams if s.get('codec_type') == 'video' and not s.get('disposition', {}).get('attached_pic')), None)
        if not video:
            raise ValueError('This file has no usable video stream.')
        audio = next((s for s in streams if s.get('codec_type') == 'audio'), None)
        try:
            fps = float(Fraction(video.get('avg_frame_rate', '0/1')))
        except (ValueError, ZeroDivisionError):
            fps = 0
        duration = float(raw.get('format', {}).get('duration', video.get('duration', 0)))
        if duration <= 0:
            raise ValueError('A finite video duration is required.')
        return cls(str(path), int(video['width']), int(video['height']), fps, duration, video, audio, raw)


def probe_args(path):
    return ['-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path)]


def probe(path):
    """Synchronous helper for CLI/tests. The GUI uses QProcess."""
    result = subprocess.run(['ffprobe', *probe_args(path)], capture_output=True, check=True, timeout=30)
    return Media.parse(path, result.stdout)
