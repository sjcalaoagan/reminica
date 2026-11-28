export const ranges = {
  intensity: [0, 1, .01], brightness: [-.3, .3, .01], contrast: [.5, 1.8, .01],
  saturation: [0, 2, .01], temperature: [-1, 1, .01], tint: [-1, 1, .01],
  exposure: [-2, 2, .05], blacks: [0, .2, .005], blur: [0, 3, .05],
  bloom: [0, 1, .01], noise: [0, .2, .005], vignette: [0, 1, .01],
  aberration: [0, 1, .01], distortion: [-.3, .3, .01], colorBits: [3, 8, 1],
  fps: [5, 60, 1], bitrate: [64, 12000, 16], volume: [-24, 12, 1],
};
export const microphones = {
  'Old Digicam': { low: 3000, high: 80, rate: 8000, bits: 12, mono: true },
  'Original': { low: 0, high: 0, rate: 48000, bits: 16, mono: false },
  'Cheap Microphone': { low: 2600, high: 160, rate: 6000, bits: 10, mono: true },
  'Camcorder': { low: 7200, high: 60, rate: 16000, bits: 14, mono: false },
  'Telephone': { low: 3400, high: 300, rate: 8000, bits: 12, mono: true },
  'Early Mobile Phone': { low: 2500, high: 200, rate: 6000, bits: 8, mono: true },
};
export const defaults = Object.freeze({
  name: 'Nostalgic Digicam', width: 480, aspect: '4:3', framing: 'crop', fps: 13, bitrate: 384,
  intensity: 1, brightness: 0, contrast: 1.05, saturation: 1.06, temperature: .08, tint: .12,
  exposure: 0, blacks: .055, blur: .7, bloom: .22, noise: .035, vignette: .18,
  aberration: .15, distortion: 0, colorBits: 8, microphone: 'Old Digicam', volume: 0, mute: false,
});
const camera = (name, description, colors, settings = {}) => Object.freeze({
  name, description, colors, settings: Object.freeze({ ...defaults, ...settings, name }),
});
export const cameras = [
  camera('Nostalgic Digicam', 'A little imperfect. A little unforgettable.', ['#6f7972', '#f0aa87']),
  camera('Warm Summer', 'Sun-drenched afternoons, held a little longer.', ['#8c9c62', '#e8b76d'], { temperature: .48, saturation: 1.25, exposure: .15, blur: .9, bloom: .3 }),
  camera('Cyber-shot Inspired', 'Cool shadows and that unmistakable flash.', ['#729baf', '#c6ced0'], { temperature: -.3, contrast: 1.16, blur: .3, bitrate: 512 }),
  camera('PowerShot Inspired', 'Soft optics, warm skin, bright highlights.', ['#a08d75', '#e7c5aa'], { temperature: .18, tint: -.06, blur: .85, bloom: .28 }),
  camera('Nighttime Digicam', 'City lights, noisy shadows, late nights.', ['#524c71', '#d88c82'], { fps: 10, noise: .12, brightness: -.04, tint: .2, bitrate: 256 }),
  camera('Early Mobile Phone', 'Pocket-sized memories from another era.', ['#7d916c', '#bac8ad'], { width: 176, aspect: '11:9', fps: 10, bitrate: 128, blur: 1.3, saturation: .8, colorBits: 6, microphone: 'Early Mobile Phone' }),
  camera('Home Video 2008', 'Everyday moments, just as you remember.', ['#729f98', '#debc87'], { width: 640, fps: 30, bitrate: 1200, blur: .3, bloom: .1, noise: .015, microphone: 'Camcorder' }),
];

export function validatePreset(input) {
  if (!input || typeof input !== 'object' || Array.isArray(input)) throw new Error('Choose a Reminica preset JSON object.');
  const value = { ...defaults };
  for (const key of Object.keys(defaults)) if (Object.hasOwn(input, key)) value[key] = input[key];
  if (typeof value.name !== 'string' || !value.name.trim() || value.name.length > 80) throw new Error('Preset names must contain 1–80 characters.');
  for (const [key, [min, max]] of Object.entries(ranges)) {
    if (typeof value[key] !== 'number' || !Number.isFinite(value[key]) || value[key] < min || value[key] > max) throw new Error(`Invalid ${key}: expected ${min}–${max}.`);
  }
  if (![176, 320, 480, 640, 960, 1280, 1920].includes(value.width)) throw new Error('Unsupported output width.');
  if (!['4:3', '16:9', '1:1', '11:9', 'source'].includes(value.aspect)) throw new Error('Unsupported aspect ratio.');
  if (!['crop', 'fit', 'stretch'].includes(value.framing)) throw new Error('Unsupported framing.');
  if (!Object.hasOwn(microphones, value.microphone)) throw new Error('Unsupported microphone.');
  if (typeof value.mute !== 'boolean') throw new Error('Invalid mute setting.');
  if (![value.fps, value.bitrate, value.colorBits].every(Number.isInteger)) throw new Error('Frame rate, bitrate, and color depth must be whole numbers.');
  return value;
}

export function dimensions(p, sourceWidth = 4, sourceHeight = 3) {
  const ratio = p.aspect === 'source' ? sourceWidth / sourceHeight : p.aspect.split(':').map(Number).reduce((a, b) => a / b);
  return [p.width, Math.max(2, Math.round(p.width / ratio / 2) * 2)];
}
export function timecode(seconds) {
  const safe = Math.max(0, Math.floor(Number.isFinite(seconds) ? seconds : 0));
  return `${Math.floor(safe / 60).toString().padStart(2, '0')}:${(safe % 60).toString().padStart(2, '0')}`;
}
export function exportName(filename, preset, extension) {
  const stem = filename.replace(/\.[^.]+$/, '').replace(/[<>:"/\\|?*\x00-\x1f]/g, '_').slice(0, 100) || 'video';
  const look = preset.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '').toLowerCase() || 'custom';
  return `${stem}-${look}.${extension}`;
}

export function recordingFormats(Recorder = globalThis.MediaRecorder) {
  if (!Recorder) return [];
  return [
    { label: 'MP4 · H.264', mime: 'video/mp4;codecs=avc1.42E01E,mp4a.40.2', extension: 'mp4' },
    { label: 'MP4', mime: 'video/mp4', extension: 'mp4' },
    { label: 'WebM · VP9', mime: 'video/webm;codecs=vp9,opus', extension: 'webm' },
    { label: 'WebM · VP8', mime: 'video/webm;codecs=vp8,opus', extension: 'webm' },
  ].filter(f => Recorder.isTypeSupported(f.mime)).filter((f, i, list) => i === list.findIndex(a => a.extension === f.extension));
}
