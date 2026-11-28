import test from 'node:test';
import assert from 'node:assert/strict';
import { cameras, defaults, validatePreset, dimensions, exportName, recordingFormats, timecode } from '../src/presets.js';

test('every camera survives JSON round-trip with valid settings and even output dimensions', () => {
  for (const camera of cameras) {
    const preset=validatePreset(JSON.parse(JSON.stringify(camera.settings)));
    assert.deepEqual(preset,camera.settings);
    for (const aspect of ['4:3','16:9','1:1','11:9','source']) {
      const [w,h]=dimensions({...preset,aspect},1080,1920);
      assert.equal(w%2,0);assert.equal(h%2,0);assert.ok(w>0 && h>0);
    }
  }
  assert.deepEqual(dimensions({...defaults,aspect:'source'},1920,1080),[480,270]);
});
test('preset import rejects hostile, corrupt, and unsupported data', () => {
  for (const input of [null,[],{fps:NaN},{fps:Infinity},{fps:13.5},{width:100000},{microphone:'toString'},{aspect:'1:0'},{intensity:'1'},{name:''},{mute:'false'},{noise:-1}]) {
    assert.throws(()=>validatePreset(input));
  }
  const preset=validatePreset(JSON.parse('{"__proto__":{"polluted":true},"name":"<img src=x>"}'));
  assert.equal(preset.name,'<img src=x>');assert.equal({}.polluted,undefined);
});
test('filenames preserve Unicode and cannot insert a path', () => {
  assert.equal(exportName('夏の旅.mp4','Warm Summer','mp4'),'夏の旅-warm-summer.mp4');
  assert.equal(exportName('../../clip.mp4','../look','webm'),'.._.._clip-look.webm');
  assert.equal(exportName('clip.mp4','!!!','mp4'),'clip-custom.mp4');
});
test('format choices use runtime capabilities and include a WebM fallback', () => {
  assert.deepEqual(recordingFormats(null),[]);
  const supported=recordingFormats({isTypeSupported:mime=>mime.includes('webm')});
  assert.equal(supported.length,1);assert.equal(supported[0].extension,'webm');
  const all=recordingFormats({isTypeSupported:()=>true});
  assert.equal(all.length,2);assert.equal(all[0].extension,'mp4');
});
test('timeline handles invalid metadata and hour-long clips', () => {
  assert.equal(timecode(NaN),'00:00');assert.equal(timecode(-10),'00:00');assert.equal(timecode(3605),'60:05');
});
