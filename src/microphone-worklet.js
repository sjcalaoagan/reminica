class MicrophoneProcessor extends AudioWorkletProcessor {
  constructor() {
    super(); this.settings = { rate: 48000, bits: 16, mono: false };
    this.phase = 1; this.held = [0, 0];
    this.port.onmessage = ({ data }) => { this.settings = data; };
  }
  process(inputs, outputs) {
    const input = inputs[0], output = outputs[0];
    if (!input?.length) return true;
    const { rate, bits, mono } = this.settings;
    const steps = 2 ** (bits - 1);
    for (let i = 0; i < output[0].length; i++) {
      this.phase += Math.min(1, rate / sampleRate);
      if (this.phase >= 1) {
        this.phase -= Math.floor(this.phase);
        const left = input[0][i], right = (input[1] || input[0])[i];
        this.held[0] = Math.round((mono ? (left + right) / 2 : left) * steps) / steps;
        this.held[1] = mono ? this.held[0] : Math.round(right * steps) / steps;
      }
      for (let channel = 0; channel < output.length; channel++) output[channel][i] = this.held[channel % 2];
    }
    return true;
  }
}
registerProcessor('microphone', MicrophoneProcessor);
