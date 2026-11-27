import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from reminica.core.media import probe
from reminica.core.pipeline import command, dimensions, validate
from reminica.core.analyzer import reference_preset
from reminica.models.preset import Preset, builtins, AUDIO_PRESETS


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
class PipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='reminica-tests-')
        cls.root = Path(cls.tmp.name)
        cls.source = cls.root / 'source footage 日本.mp4'
        cls.run_ffmpeg(['-f','lavfi','-i','testsrc2=size=640x480:rate=30',
            '-f','lavfi','-i','sine=frequency=900:sample_rate=48000','-t','1.2',
            '-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-c:a','aac',str(cls.source)])
        cls.media = probe(cls.source)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @staticmethod
    def run_ffmpeg(args):
        result = subprocess.run(['ffmpeg','-hide_banner','-loglevel','error',*args], capture_output=True, timeout=45)
        if result.returncode:
            raise AssertionError(result.stderr.decode(errors='replace'))
        return result

    def encode(self, preset, stem, media=None):
        media = media or self.media
        output = self.root / (stem+'.'+preset.container)
        output.unlink(missing_ok=True)
        self.run_ffmpeg(command(preset, media, output))
        result = probe(output)
        self.assertEqual((result.width,result.height), dimensions(preset,media))
        self.assertAlmostEqual(result.fps,preset.fps,delta=.03)
        self.assertAlmostEqual(result.duration,media.duration,delta=max(.15,1/preset.fps))
        self.run_ffmpeg(['-i',str(output),'-f','null','-'])
        if media.audio and not preset.mute:
            self.assertEqual(int(result.audio['sample_rate']),preset.sample_rate)
            self.assertEqual(result.audio['channels'],1 if preset.channels=='Mono' else 2)
            self.assertEqual(result.audio['codec_name'],'aac')
        else:
            self.assertIsNone(result.audio)
        return output, result

    def test_all_camera_presets(self):
        for index,p in enumerate(builtins()):
            with self.subTest(preset=p.name):
                path,media = self.encode(p,f'camera-{index}')
                if index == 0:
                    self.assertEqual(media.video['profile'],'Main')
                    self.assertEqual(media.video['pix_fmt'],'yuv420p')
                    pcm = self.run_ffmpeg(['-i',str(path),'-vn','-f','s16le','-acodec','pcm_s16le','-'])
                    # Each stereo sample pair must be identical for duplicated mono.
                    import array
                    samples = array.array('h',pcm.stdout)
                    left,right=samples[::2],samples[1::2]
                    difference=sum((a-b)**2 for a,b in zip(left,right))
                    power=sum(a*a for a in left)
                    self.assertLess(difference/max(1,power),.001)

    def test_audio_profiles(self):
        for index,(name,values) in enumerate(AUDIO_PRESETS.items()):
            with self.subTest(profile=name):
                self.encode(Preset().copy(audio_preset=name,**values), f'audio-{index}')

    def test_optional_effects_and_seed(self):
        p=Preset().copy(blur=1.2,sharpen=.8,bloom=.4,noise_luma=10,noise_chroma=8,
            vignette=.3,aberration=.2,distortion=-.08,fluctuations=.05,white_balance_drift=.05,
            color_bleed=.7,color_bits=5,smear=.25,exposure=.4,blacks=.03,highlights=.1,
            compressor=True,crush_bits=10,clipping=.2,hiss=.002,volume=-6)
        first,_=self.encode(p,'effects-first')
        second,_=self.encode(p,'effects-second')
        for stream in ('v','a'):
            def checksum(path):
                return self.run_ffmpeg(['-i',str(path),'-map',f'0:{stream}:0','-f','md5','-']).stdout
            self.assertEqual(checksum(first),checksum(second))

    def test_framing_and_zero_intensity(self):
        for index,framing in enumerate(['Center crop','Fit with padding','Stretch']):
            with self.subTest(framing=framing):
                self.encode(Preset().copy(width=320,height=180,aspect='16:9',framing=framing,crop_x=.2,crop_y=.8,intensity=0),f'framing-{index}')

    def test_codecs_and_containers(self):
        combos=[('libx264','mp4'),('libx264','mov'),('libx264','avi'),('libx264','mkv'),
                ('mpeg4','avi'),('mpeg4','mp4'),('mjpeg','avi'),('mjpeg','mov'),
                ('h263','avi'),('libx265','mp4')]
        for index,(codec,container) in enumerate(combos):
            with self.subTest(codec=codec,container=container):
                p=Preset().copy(codec=codec,container=container)
                if codec=='h263':
                    p=p.copy(width=176,height=144,aspect='Resolution',bitrate=100,maxrate=150)
                self.encode(p,f'codec-{index}')
        self.encode(Preset().copy(rate_control='CRF'),'crf')

    def test_original_aspect_and_anamorphic_source(self):
        anamorphic=self.root/'anamorphic.mkv'
        self.run_ffmpeg(['-i',str(self.source),'-an','-vf','setsar=4/3','-c:v','libx264','-threads','2',str(anamorphic)])
        source=probe(anamorphic)
        p=Preset().copy(aspect='Original')
        self.assertEqual(dimensions(p,source),(480,270))
        self.encode(p,'anamorphic-output',source)
        portrait=self.media.__class__(self.media.path,480,640,self.media.fps,self.media.duration,self.media.video,self.media.audio,self.media.raw)
        self.assertEqual(dimensions(p,portrait),(480,640))

    def test_silent_input_and_muting(self):
        silent=self.root/'silent.mp4'
        self.run_ffmpeg(['-i',str(self.source),'-an','-c:v','copy',str(silent)])
        self.encode(Preset(),'silent-output',probe(silent))
        self.encode(Preset().copy(mute=True),'muted-output')

    def test_hdr_tone_mapping(self):
        hdr=self.root/'hdr.mkv'
        self.run_ffmpeg(['-f','lavfi','-i','testsrc2=size=320x240:rate=24','-t','1',
            '-vf','format=yuv420p10le,setparams=color_primaries=bt2020:color_trc=smpte2084:colorspace=bt2020nc','-c:v','libx265','-threads','2','-x265-params','pools=1:frame-threads=1',
            '-color_primaries','bt2020','-color_trc','smpte2084','-colorspace','bt2020nc',str(hdr)])
        source=probe(hdr)
        self.assertTrue(source.hdr)
        _,result=self.encode(Preset(),'hdr-output',source)
        self.assertEqual(result.video['color_transfer'],'bt709')

    def test_validation_and_no_overwrite(self):
        with self.assertRaises(ValueError):
            command(Preset(),self.media,self.source)
        with self.assertRaises(ValueError):
            validate(Preset().copy(codec='h263'),self.media)
        with self.assertRaises(ValueError):
            validate(Preset().copy(codec='mjpeg',container='mp4'),self.media)
        with self.assertRaises(ValueError):
            Preset.from_dict({'fps':float('nan')})
        with self.assertRaises(ValueError):
            Preset.from_dict({'width':481})
        before=self.source.read_bytes()
        args=command(Preset(),self.media,self.root/'occupied.mp4')
        (self.root/'occupied.mp4').write_bytes(b'preserve me')
        result=subprocess.run(['ffmpeg',*args],capture_output=True,timeout=20)
        self.assertEqual((self.root/'occupied.mp4').read_bytes(),b'preserve me')
        self.assertEqual(self.source.read_bytes(),before)

    def test_reference_and_preset_roundtrip(self):
        p,report=reference_preset(self.media)
        self.assertIn('Resolution',report)
        self.assertFalse(p.color_curve)
        self.assertEqual(p.blur,0)
        self.assertEqual(Preset.from_dict(json.loads(json.dumps(p.to_dict()))),p)
