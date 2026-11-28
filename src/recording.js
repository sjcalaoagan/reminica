export function waitFor(target, event, { signal, timeout = 20000 } = {}) {
  return new Promise((resolve, reject) => {
    const finish = (error) => {
      clearTimeout(timer); target.removeEventListener(event, done); target.removeEventListener('error', failed); signal?.removeEventListener('abort', aborted);
      error ? reject(error) : resolve();
    };
    const done = () => finish();
    const failed = () => finish(new Error('The browser could not decode or record this video. Try a different file or format.'));
    const aborted = () => finish(signal.reason || new DOMException('Cancelled', 'AbortError'));
    const timer = setTimeout(() => finish(new Error('The video took too long to respond. Try a shorter or browser-compatible clip.')), timeout);
    target.addEventListener(event, done, { once: true }); target.addEventListener('error', failed, { once: true });
    signal?.addEventListener('abort', aborted, { once: true });
    if (signal?.aborted) aborted();
  });
}
export async function seekTo(video, time, signal) {
  if (Math.abs(video.currentTime - time) < .005 && video.readyState >= 2) return;
  const ready = waitFor(video, 'seeked', { signal }); video.currentTime = time; await ready;
}

export async function recordVideo({ video, renderer, audio, preset, format, signal, onProgress }) {
  if (document.hidden) throw new Error('Keep this tab visible while exporting.');
  if (renderer.lost) throw new Error('The graphics context was lost. Reload the studio.');
  const savedTime = video.currentTime;
  video.pause();
  let stream, recorder, timer, animation, stopped, recordingError;
  const chunks = [];
  let bytes = 0, failure;
  const abort = () => { failure = signal.reason || new DOMException('Export cancelled.', 'AbortError'); stop(); };
  const stop = () => { video.pause(); if (recorder?.state !== 'inactive') recorder?.stop(); };
  const background = () => { if (document.hidden) { failure = new Error('Export stopped because the tab was hidden. Keep Reminica visible and try again.'); stop(); } };
  const mediaError = () => { failure = new Error('The source video could not be decoded through to the end.'); stop(); };
  try {
    signal.throwIfAborted();
    await audio.init(video); audio.update(preset, false, true);
    await seekTo(video, 0, signal);
    signal.throwIfAborted();
    renderer.draw(video, preset);
    stream = renderer.canvas.captureStream(preset.fps);
    if (!preset.mute) for (const track of audio.destination.stream.getAudioTracks()) stream.addTrack(track.clone());
    recorder = new MediaRecorder(stream, { mimeType: format.mime, videoBitsPerSecond: preset.bitrate * 1000, audioBitsPerSecond: 48000 });
    const mime = recorder.mimeType;
    recorder.ondataavailable = ({ data }) => {
      if (!data.size) return;
      bytes += data.size;
      // ponytail: retain completed media in memory; use streamed disk output if long-form editing becomes a requirement.
      if (bytes > 512 * 1024 * 1024) { failure = new Error('Export exceeded the 512 MB session limit. Use a shorter clip or lower bitrate.'); stop(); return; }
      chunks.push(data);
    };
    stopped = new Promise(resolve => { recorder.onstop = resolve; });
    recorder.onerror = ({ error }) => { recordingError = error || new Error('The encoder failed. Try the other export format.'); stop(); };
    video.addEventListener('ended', stop, { once: true }); video.addEventListener('error', mediaError);
    document.addEventListener('visibilitychange', background); signal.addEventListener('abort', abort, { once: true });
    const draw = () => {
      if (recorder.state === 'inactive') return;
      renderer.draw(video, preset, { time: video.currentTime });
      animation = requestAnimationFrame(draw);
    };
    recorder.start(500); draw();
    video.playbackRate = 1;
    await video.play();
    let lastTime = video.currentTime, stalledAt = performance.now();
    timer = setInterval(() => {
      if (video.currentTime !== lastTime) { lastTime = video.currentTime; stalledAt = performance.now(); }
      if (performance.now() - stalledAt > 20000) { failure = new Error('Playback stalled during export. Try a browser-compatible video.'); stop(); }
      onProgress(Math.min(1, video.currentTime / video.duration));
    }, 100);
    await stopped;
    if (failure || recordingError) throw failure || recordingError;
    if (!chunks.length) throw new Error('The browser produced an empty recording. Try another export format.');
    onProgress(1);
    return new Blob(chunks, { type: mime });
  } finally {
    clearInterval(timer); cancelAnimationFrame(animation);
    video.removeEventListener('ended', stop); video.removeEventListener('error', mediaError);
    document.removeEventListener('visibilitychange', background); signal.removeEventListener('abort', abort);
    if (recorder && recorder.state !== 'inactive') { stop(); await stopped; }
    stream?.getTracks().forEach(track => track.stop());
    video.pause();
    await seekTo(video, savedTime).catch(() => {});
  }
}
