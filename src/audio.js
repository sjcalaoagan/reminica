import { microphones } from './presets.js';
export class AudioEngine {
  async init(video) {
    if (this.context) { await this.context.resume(); return; }
    const context = new AudioContext();
    try {
      await context.audioWorklet.addModule(new URL('./microphone-worklet.js', import.meta.url));
      const high = context.createBiquadFilter(); high.type = 'highpass';
      const low = context.createBiquadFilter(); low.type = 'lowpass';
      const crush = new AudioWorkletNode(context, 'microphone', { outputChannelCount: [2] });
      const gain = context.createGain(), monitor = context.createGain();
      const destination = context.createMediaStreamDestination();
      const source = context.createMediaElementSource(video);
      source.connect(high).connect(low).connect(crush).connect(gain);
      gain.connect(destination); gain.connect(monitor).connect(context.destination);
      Object.assign(this, { context, source, high, low, crush, gain, monitor, destination });
      await context.resume();
    } catch (error) { await context.close(); throw error; }
  }
  update(p, original = false, quiet = false) {
    if (!this.context) return;
    const spec = microphones[original ? 'Original' : p.microphone];
    const now = this.context.currentTime;
    this.high.frequency.setValueAtTime(spec.high || 1, now);
    this.low.frequency.setValueAtTime(Math.min(spec.low || this.context.sampleRate / 2, this.context.sampleRate * .49), now);
    this.crush.port.postMessage(spec);
    this.gain.gain.setValueAtTime(p.mute ? 0 : 10 ** (p.volume / 20), now);
    this.monitor.gain.setValueAtTime(quiet ? 0 : 1, now);
  }
}
