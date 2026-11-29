import test from 'node:test';
import assert from 'node:assert/strict';
import { mediaKind, photoFormats, exportPhoto } from '../src/media.js';
import { defaults, dimensions, exportName } from '../src/presets.js';

test('imports photos and videos by MIME or extension, skipping unrelated files', () => {
  for (const name of ['portrait.JPG', 'photo.png', 'photo.webp', 'photo.avif', 'photo.HEIC', 'photo.tiff']) {
    assert.equal(mediaKind({ name, type: '' }), 'photo');
  }
  assert.equal(mediaKind({ name: 'photo', type: 'image/jpeg' }), 'photo');
  assert.equal(mediaKind({ name: 'clip.MOV', type: '' }), 'video');
  assert.equal(mediaKind({ name: 'clip', type: 'video/mp4' }), 'video');
  assert.equal(mediaKind({ name: 'preset.json', type: 'application/json' }), null);
  assert.deepEqual(dimensions({ ...defaults, aspect: 'source' }, 1200, 1800), [480, 720]);
  assert.equal(exportName('夏の旅.JPG', defaults.name, 'jpg'), '夏の旅-nostalgic-digicam.jpg');
});

test('photo export draws the processed source and encodes PNG or JPEG without a recorder', async () => {
  const source = {}, preset = { ...defaults };
  for (const format of photoFormats) {
    let drawn = false;
    const renderer = {
      draw(...args) { assert.deepEqual(args, [source, preset]); drawn = true; },
      canvas: { toBlob(callback, mime, quality) {
        assert.ok(drawn); assert.equal(mime, format.mime); assert.equal(quality, .92);
        callback(new Blob(['photo'], { type: mime }));
      } },
    };
    const blob = await exportPhoto({ source, renderer, preset, format, signal: new AbortController().signal });
    assert.equal(blob.type, format.mime); assert.ok(blob.size);
  }
});

test('photo export rejects encoding failures, lost graphics, and cancellation', async () => {
  const controller = new AbortController();
  const args = { source: {}, preset: defaults, format: photoFormats[0], signal: controller.signal };
  for (const blob of [null, new Blob([], { type: 'image/png' }), new Blob(['photo'], { type: 'image/jpeg' })]) {
    await assert.rejects(exportPhoto({ ...args, renderer: { draw() {}, canvas: { toBlob: callback => callback(blob) } } }), /encode|format/);
  }
  await assert.rejects(exportPhoto({ ...args, renderer: { lost: true } }), /graphics/);
  controller.abort();
  await assert.rejects(exportPhoto({ ...args, renderer: {} }), { name: 'AbortError' });
  const during = new AbortController();
  await assert.rejects(exportPhoto({ ...args, signal: during.signal, renderer: {
    draw() {}, canvas: { toBlob(callback) { during.abort(); callback(new Blob(['photo'], { type: 'image/png' })); } },
  } }), { name: 'AbortError' });
});
