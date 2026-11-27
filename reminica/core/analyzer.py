"""Technical reference matching, without claiming to recover camera color science."""
from fractions import Fraction
from reminica.models.preset import Preset


def reference_preset(media):
    video, audio = media.video, media.audio or {}
    codec = {'h264': 'libx264', 'hevc': 'libx265', 'mpeg4': 'mpeg4', 'mjpeg': 'mjpeg', 'h263': 'h263'}.get(video.get('codec_name'), 'libx264')
    bitrate = max(16, min(100000, round(int(video.get('bit_rate') or media.raw.get('format', {}).get('bit_rate') or 188000)/1000)))
    rate = int(audio.get('sample_rate', 32000))
    supported = [8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000]
    rate = min(supported, key=lambda n: abs(n-rate))
    p = Preset(name='Reference · ' + __import__('pathlib').Path(media.path).stem[:100], width=media.width//2*2, height=media.height//2*2,
               aspect='Resolution', fps=max(1, min(60, media.fps or 13)), codec=codec,
               container='avi' if codec in ('h263', 'mjpeg') else 'mp4', bitrate=bitrate,
               maxrate=min(100000, max(bitrate, round(bitrate*1.5))), buffer=min(200000, bitrate*2),
               color_curve=False, blur=0, bloom=0, sharpen=0, noise_luma=0, noise_chroma=0, saturation=1,
               audio_preset='Custom', effective_rate=max(4000, min(48000, int(audio.get('sample_rate', rate)))),
               sample_rate=rate, audio_bitrate=max(16, min(320, round(int(audio.get('bit_rate') or 48000)/1000))),
               channels='Mono' if audio.get('channels') == 1 else 'Stereo', lowpass=0, highpass=0)
    dar = video.get('display_aspect_ratio', 'unknown')
    lines = [f'Resolution: {media.width} × {media.height}', f'Display aspect: {dar}',
             f'Frame rate: {media.fps:.3f} FPS', f'Video codec: {video.get("codec_name", "unknown")}',
             f'Video bitrate: {video.get("bit_rate", "unavailable")} bits/s',
             f'Pixel format: {video.get("pix_fmt", "unknown")}']
    if audio:
        lines += [f'Audio codec: {audio.get("codec_name", "unknown")}', f'Audio bitrate: {audio.get("bit_rate", "unavailable")} bits/s',
                  f'Audio sample rate: {audio.get("sample_rate", "unknown")} Hz', f'Audio channels: {audio.get("channels", "unknown")}']
    else:
        lines += ['No audio track.']
    lines += ['', 'The preset matches supported technical settings. Missing stream bitrate may be estimated from total file bitrate. Unsupported codecs use H.264; odd dimensions and unsupported audio rates are normalized.',
              'Lens, sensor, white balance, color science, and original microphone sample rate cannot be recovered. Artistic effects start neutral.']
    return p, '\n'.join(lines)
