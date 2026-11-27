"""One validated FFmpeg pipeline for both compression previews and exports."""
from __future__ import annotations
import math
from pathlib import Path
from reminica.models.preset import Preset
from reminica.core.media import Media

CONTAINERS = {
    'libx264': {'mp4', 'mov', 'mkv', 'avi'},
    'libx265': {'mp4', 'mov', 'mkv'},
    'mpeg4': {'mp4', 'mov', 'mkv', 'avi'},
    'mjpeg': {'mov', 'mkv', 'avi'},
    'h263': {'avi', 'mkv'},
}


def dimensions(p: Preset, m: Media):
    sw, sh = m.display_size
    w, h = (p.width, p.height) if p.width else (sw, sh)
    if p.aspect == 'Original':
        h = round(w * sh / sw)
    elif p.aspect != 'Resolution':
        a, b = map(int, p.aspect.split(':'))
        h = round(w * b / a)
    return max(2, int(w) // 2 * 2), max(2, int(h) // 2 * 2)


def validate(p, m, available=None):
    p.validate()
    if p.container not in CONTAINERS[p.codec]:
        raise ValueError(f'{p.codec} cannot be exported as {p.container.upper()}; choose a compatible container.')
    if available is not None and p.codec not in available:
        raise ValueError(f'This FFmpeg build does not provide {p.codec}.')
    if p.codec == 'h263' and dimensions(p, m) not in {(128, 96), (176, 144), (352, 288), (704, 576), (1408, 1152)}:
        raise ValueError('H.263 requires 128×96, 176×144, 352×288, 704×576, or 1408×1152, with Resolution aspect.')
    if p.rate_control == 'CRF' and p.codec not in ('libx264', 'libx265'):
        raise ValueError('CRF is available for H.264 and H.265. Use Bitrate for older codecs.')


def framing_filters(p, m):
    w, h = dimensions(p, m)
    f = ['scale=iw*sar:ih', 'setsar=1']
    if p.framing == 'Center crop':
        f += [f'scale={w}:{h}:force_original_aspect_ratio=increase',
              f'crop={w}:{h}:(iw-ow)*{p.crop_x:g}:(ih-oh)*{p.crop_y:g}']
    elif p.framing == 'Fit with padding':
        f += [f'scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2', f'pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black']
    else:
        f += [f'scale={w}:{h}']
    return f + ['setsar=1']


def video_graph(p: Preset, m: Media):
    w, h = dimensions(p, m)
    f = []
    if m.hdr:
        f += ['zscale=t=linear:npl=100', 'format=gbrpf32le', 'zscale=p=bt709',
              'tonemap=tonemap=hable:desat=0', 'zscale=t=bt709:m=bt709:r=tv', 'format=yuv420p']
    f += [f'fps={p.fps:g}']
    f += framing_filters(p, m)
    f += ['format=gbrp']
    t = p.intensity
    if p.blur * t > 0:
        f += [f'gblur=sigma={p.blur*t:g}']
    if p.color_curve and t:
        points = [(0, .06), (.18, .17), (.5, .55), (.84, .98), (1, 1)]
        curve = ' '.join(f'{x:g}/{x+(y-x)*t:g}' for x, y in points)
        f += [f"curves=master='{curve}':r='0/{.015*t:g} 0.5/{.5+.03*t:g} 1/1':b='0/{.035*t:g} 0.5/{.5+.04*t:g} 1/1'"]
    f += [f'eq=brightness={(p.brightness+p.blacks)*t:g}:contrast={1+(p.contrast-1)*t:g}:saturation={1+(p.saturation-1)*t:g}:gamma={1+(p.gamma-1)*t:g}']
    if p.highlights and t:
        f += [f'colorlevels=rimax={1-p.highlights*t:g}:gimax={1-p.highlights*t:g}:bimax={1-p.highlights*t:g}']
    if p.exposure and t:
        f += [f'exposure=exposure={p.exposure*t:g}']
    if p.fluctuations and t:
        f += [f"eq=brightness='{p.fluctuations*t:g}*sin(t*0.7)':eval=frame"]
    f += [f'colorbalance=rs={(p.temperature*.08+p.shadows*.12)*t:g}:bs={(-p.temperature*.08-p.shadows*.12)*t:g}:rm={(p.temperature*.08+p.midtones*.12+p.tint*.04)*t:g}:gm={-p.tint*.08*t:g}:bm={(-p.temperature*.08-p.midtones*.12+p.tint*.04)*t:g}:rh={p.lights*.12*t:g}:bh={-p.lights*.12*t:g}']
    if p.white_balance_drift and t:
        drift = p.white_balance_drift*t
        f += [f"eq=gamma_r='1+{drift:g}*sin(t*0.4)':gamma_b='1-{drift:g}*sin(t*0.4)':eval=frame"]
    if p.aberration and t:
        f += [f'chromashift=crh={max(1, round(p.aberration*t*3))}:cbh={-max(1, round(p.aberration*t*3))}']
    if p.distortion and t:
        f += [f'lenscorrection=k1={p.distortion*t:g}']
    if p.vignette and t:
        f += [f'vignette=angle={p.vignette*t*math.pi/4:g}']
    graph = f'[0:{m.video["index"]}]' + ','.join(f)
    if p.bloom and t:
        threshold = p.bloom_threshold
        graph += f",split[base][glow];[glow]curves=all='0/0 {threshold:g}/0 {(threshold+1)/2:g}/0.55 1/1',gblur=sigma={p.bloom_radius:g}[halo];[base][halo]blend=all_mode=screen:all_opacity={p.bloom*t:g}"
    post = ['format=yuv444p']
    if p.color_bleed and t:
        post += [f'gblur=sigma={p.color_bleed*t:g}:planes=6']
    if p.smear and t:
        # Vertical highlight halo: an approximation, not CCD charge simulation.
        graph += f",split[sharp][smear];[smear]curves=all='0/0 0.85/0 1/1',gblur=sigma=0.1:sigmaV=12[streak];[sharp][streak]blend=all_mode=screen:all_opacity={p.smear*t:g}"
    if p.sharpen and t:
        post += [f'unsharp=5:5:{p.sharpen*t:g}:5:5:0']
    if (p.noise_luma or p.noise_chroma) and t:
        flag = 't' if p.temporal_noise else 'u'
        post += [f'noise=c0s={p.noise_luma*t:g}:c1s={p.noise_chroma*t:g}:c2s={p.noise_chroma*t:g}:allf={flag}:alls=0:all_seed={p.seed}']
    if p.color_bits < 8 and t:
        steps = 2 ** round(8-(8-p.color_bits)*t)-1
        post += [f"lut=y='round(val/255*{steps})/{steps}*255':u='round(val/255*{steps})/{steps}*255':v='round(val/255*{steps})/{steps}*255'"]
    post += ['format=yuvj420p' if p.codec == 'mjpeg' else 'format=yuv420p']
    return graph + ',' + ','.join(post) + '[v]'


def audio_graph(p, m):
    if not m.audio or p.mute:
        return ''
    f = []
    if p.channels != 'Stereo':
        f += ['aformat=channel_layouts=mono']
    if p.audio_preset != 'Original':
        f += [f'aresample={p.effective_rate}']
    if p.highpass:
        f += [f'highpass=f={p.highpass:g}']
    if p.lowpass:
        f += [f'lowpass=f={min(p.lowpass, p.effective_rate*.49):g}']
    f += [f'aresample={p.sample_rate}', f'volume={p.volume:g}dB']
    if p.compressor:
        f += ['acompressor=threshold=0.1:ratio=4']
    if p.crush_bits < 16:
        f += [f'acrusher=bits={p.crush_bits}:mix={p.crush_mix:g}']
    if p.clipping:
        f += [f'volume={1+p.clipping*5:g}', 'asoftclip=type=hard:threshold=0.8']
    if p.channels == 'Dual mono':
        f += ['pan=stereo|c0=c0|c1=c0']
    graph = f'[0:{m.audio["index"]}]' + ','.join(f)
    if p.hiss:
        graph += f'[clean];anoisesrc=color=white:amplitude={p.hiss:g}:r={p.sample_rate}:seed={p.seed}[hiss];[clean][hiss]amix=inputs=2:duration=first:normalize=0'
    return graph + '[a]'


def command(p: Preset, m: Media, output, *, start=0.0, duration=None, available=None):
    validate(p, m, available)
    if Path(output).exists():
        raise ValueError('The output already exists. Choose another filename.')
    if Path(output).resolve() == Path(m.path).resolve():
        raise ValueError('The output must never replace the original input.')
    args = ['-hide_banner', '-loglevel', 'warning', '-nostdin', '-n', '-filter_complex_threads', '1']
    if start:
        args += ['-ss', f'{start:.6f}']
    args += ['-threads', '2', '-i', m.path]
    if duration is not None:
        args += ['-t', f'{duration:.6f}']
    graph = video_graph(p, m)
    audio = audio_graph(p, m)
    if audio:
        graph += ';' + audio
    args += ['-filter_complex', graph, '-map', '[v]', '-c:v', p.codec, '-threads', '1', '-g', str(p.gop)]
    if p.container == 'avi':
        args += ['-bf', '0']
    if p.codec in ('libx264', 'libx265'):
        args += ['-preset', p.encoder_preset]
        if p.codec == 'libx264':
            args += ['-profile:v', 'main']
        else:
            args += ['-tag:v', 'hvc1', '-x265-params', 'pools=1:frame-threads=1']
    if p.rate_control == 'CRF':
        args += ['-crf', str(p.crf)]
    elif p.codec == 'mjpeg':
        args += ['-q:v', str(max(2, min(31, p.crf))) ]
    else:
        args += ['-b:v', f'{p.bitrate}k', '-maxrate', f'{p.maxrate}k', '-bufsize', f'{p.buffer}k']
    args += ['-pix_fmt', 'yuvj420p' if p.codec == 'mjpeg' else 'yuv420p']
    if audio:
        args += ['-map', '[a]', '-c:a', 'aac', '-profile:a', 'aac_low', '-b:a', f'{p.audio_bitrate}k', '-ar', str(p.sample_rate), '-ac', '1' if p.channels == 'Mono' else '2']
    else:
        args += ['-an']
    if p.remove_metadata:
        args += ['-map_metadata', '-1', '-map_chapters', '-1']
    if m.hdr:
        args += ['-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709']
    if p.container in ('mp4', 'mov'):
        args += ['-movflags', '+faststart']
    args += ['-progress', 'pipe:1', '-nostats', '-f', p.container if p.container != 'mkv' else 'matroska', str(output)]
    return args


def estimated_bytes(p, m):
    if p.rate_control == 'CRF' or p.codec == 'mjpeg':
        return None
    return int(m.duration * (p.bitrate + (p.audio_bitrate if m.audio and not p.mute else 0)) * 1000 / 8 * 1.03)
