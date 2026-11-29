# Reminica

A local-first web studio for turning modern photos and video into digital-camera memories. No accounts, uploads, telemetry, processing server, Python, FFmpeg, or desktop installation. Camera profiles are artistic interpretations, not exact hardware emulation.

## Run

Install Node.js 22 or newer, then run:

```sh
npm run dev
```

Open http://127.0.0.1:5173. There are **no npm dependencies to install**. Use localhost or HTTPS: audio worklets, canvas recording, and offline installation require a secure browser context. Opening `index.html` directly is unsupported.

```sh
npm test
npm run build
node scripts/serve.mjs --dist
```

Deploy the contents of `dist/` to any static HTTPS host. No environment variables or backend services are needed. The included development server binds only to loopback and serves only application files; it does not expose the repository or local media. `PORT=8080 npm run dev` changes its port.

## Use

1. Import local photos or videos, or drop them onto the preview. The browser must be able to decode the input; a filename extension alone does not establish compatibility. JPEG, PNG, WebP, and AVIF work where supported by the browser; HEIC/HEIF and other image formats depend on browser decoding support.
2. Choose one of seven cameras. Adjust color, bloom, softness, noise, lens effects, framing, frame rate, bitrate, and microphone character. Each imported file retains its own settings for the session.
3. Switch between processed, original, and split comparison for photos and videos. Videos also support playback and seeking. Preview mute affects monitoring; **Export without audio** controls the exported file. Space plays/pauses; R resets the current look when focus is outside controls.
4. Export photos as lossless PNG or JPEG at the selected resolution. Photos share the camera color, lens, texture, and framing settings; motion, audio, and video bitrate controls are hidden for photos. Video exports record at playback speed; keep this tab visible. Finished files download automatically and appear under **Exports**; click a filename to download again if needed. Exporting never overwrites or modifies the source file.
5. Save a custom look in this browser, or download/import its JSON. Custom names can replace an existing custom look; built-in camera names are protected.

Custom looks persist in localStorage. Photos and videos are accessed through object URLs and never uploaded or persisted. Up to 30 media files and the five most recent completed exports are retained in memory for the session. If your browser blocks an automatic download, use its link in **Exports** before closing the tab. The service worker caches only the app's own files for offline reuse after the first successful load. A new service worker becomes active after older app tabs close.

## Processing

- **WebGL2:** the user's browser renders camera effects with GPU shaders. The same shader pipeline is used for preview and export. Some devices or browser policies use software graphics instead; the studio identifies common software renderers. Enable graphics acceleration for best performance.
- **Web Audio + AudioWorklet:** bandwidth limiting, mono downmix, sample-and-hold rate reduction, bit depth reduction, and gain emulate microphone character. Audio effects are deliberately CPU based and inexpensive. No microphone permission is requested: the source is the imported video.
- **Canvas image encoding:** photos export directly from the processed GPU canvas as PNG or JPEG, without audio or MediaRecorder. The export always uses the processed look, regardless of the comparison preview mode.
- **Canvas capture + MediaRecorder:** exports record the processed video and audio at playback speed. Runtime checks offer MP4 where supported, with WebM/VP9 or VP8 as alternatives. Explicit H.264/AAC is preferred when available; generic MP4 may use other browser-selected codecs such as VP9/Opus. The browser chooses hardware or software encoding; hardware encoding is not guaranteed.

This first browser release targets current desktop browsers with WebGL2, Web Audio worklets, canvas capture, and MediaRecorder. Capability checks gate video exports rather than assuming a browser brand. Mobile devices have tighter memory and background-execution constraints. Keep the tab visible during recording; hiding it cancels the export to prevent incomplete video. A screen wake lock is requested where available.

## Current limits

This is a new browser implementation, replacing the Python/Qt desktop version. The Windows installer branch was removed; the original Linux desktop implementation remains in `master` history. Desktop preset JSON is not a compatible format for this version.

Video exports run in real time, one clip at a time, and are held in memory with a 512 MB limit per export. Browser frame scheduling can drop or duplicate frames under load. Frame rate and bitrate are encoder targets, not the desktop version's exact FFmpeg controls. Output files may have different metadata/seeking behavior across browser encoders. Preview shows shader effects; export compression artifacts appear only in the downloaded recording. Browser color management controls HDR input rendering; explicit HDR tone mapping, older codecs/containers, reference analysis, batch export queues, and exact desktop filter matching are not implemented.

The app never invokes CUDA, NVENC, or native FFmpeg. WebGL2 provides GPU access through browser APIs; this avoids a WebGPU-only requirement while retaining hardware-accelerated effects on supported devices. The renderer and encoder are separate modules so a future WebCodecs export path can add timestamp-controlled, faster-than-playback export if needed.

## Source

- `src/app.js`: interface, imports, per-file settings, custom presets, export lifecycle.
- `src/renderer.js`: GPU effects shared by photo/video preview and export.
- `src/media.js`: photo/video classification and still-image export.
- `src/audio.js`, `src/microphone-worklet.js`: local microphone effects.
- `src/recording.js`: playback recording, cancellation, progress, cleanup.
- `src/presets.js`: camera profiles, validation, dimensions, export formats.
- `src/demo.js`: original, locally drawn landscape for the initial shader preview.
- `tests/`: validation, geometry, output naming, and browser-capability tests.

Browser API references: [WebGL](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API), [canvas capture](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCanvasElement/captureStream), [MediaRecorder](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder), [AudioWorklet](https://developer.mozilla.org/en-US/docs/Web/API/AudioWorklet).
