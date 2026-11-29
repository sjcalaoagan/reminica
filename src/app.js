import { cameras, defaults, ranges, microphones, validatePreset, dimensions, timecode, exportName, recordingFormats } from './presets.js';
import { Renderer } from './renderer.js';
import { AudioEngine } from './audio.js';
import { recordVideo, waitFor } from './recording.js';
import { makeDemo } from './demo.js';
import { mediaKind, photoFormats, exportPhoto } from './media.js';

const $ = id => document.getElementById(id);
const video = $('source-video'), audio = new AudioEngine(), formats = recordingFormats();
const photo = new Image();
const clips = [], downloads = [];
let settings = { ...defaults }, selected = null, mode = 0, busy = false, loading = false, quiet = false;
let renderer, exportController, lastFrame = -1, noticeTimer;
let custom = [];
try { custom = JSON.parse(localStorage.getItem('reminica.presets.v2') || '[]').map(validatePreset).slice(0, 30); }
catch { custom = []; }

function notice(message, error = false) {
  clearTimeout(noticeTimer); $('notice-text').textContent = message;
  $('notice').classList.toggle('error', error); $('notice').hidden = false;
  if (!error) noticeTimer = setTimeout(() => { $('notice').hidden = true; }, 6500);
}
function run(action) { return (...args) => { try { return Promise.resolve(action(...args)).catch(error => notice(error.message || String(error), true)); } catch (error) { notice(error.message || String(error), true); } }; }
const icon = name => { const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); const use = document.createElementNS(svg.namespaceURI, 'use'); use.setAttribute('href', `#${name}`); svg.append(use); return svg; };
const text = (tag, content, className) => { const node = document.createElement(tag); node.textContent = content; if (className) node.className = className; return node; };
function saveCurrent() { if (selected) selected.settings = { ...settings }; }
function source() { return selected?.kind === 'photo' ? photo : selected && video.readyState >= 2 ? video : demo; }
function draw() {
  if (!renderer || busy) return;
  renderer.draw(source(), settings, { mode, split: Number($('split').value), time: selected?.kind === 'video' ? video.currentTime : 0 });
}
const demo = makeDemo();
try {
  renderer = new Renderer($('preview'), () => { exportController?.abort(new Error('The graphics context was lost. Reload Reminica to continue.')); $('gpu-state').textContent = 'Graphics interrupted'; notice('The graphics context was lost. Reload to restore GPU processing.', true); });
  const software = /swiftshader|llvmpipe|software|softpipe/i.test(renderer.device);
  $('gpu-state').textContent = software ? 'Software graphics detected' : 'GPU effects ready';
  $('gpu-state').title = renderer.device;
  $('gpu-detail').textContent = software ? 'Enable graphics acceleration for faster effects.' : 'Local processing';
} catch (error) { document.body.classList.add('gpu-failed'); $('gpu-state').textContent = 'Graphics unavailable'; $('gpu-detail').textContent = 'Enable graphics acceleration, then reload.'; $('rec-label').textContent = 'WEBGL2 REQUIRED'; notice(error.message, true); }

function renderCameras() {
  $('cameras').replaceChildren();
  const entries = [...cameras, ...custom.map(p => ({ name: p.name, colors: ['#58add1', '#a6d67e'], settings: p, description: 'Custom preset' }))];
  for (const entry of entries) {
    const button = document.createElement('button'); button.className = 'camera-card'; button.disabled = busy;
    button.setAttribute('aria-pressed', String(settings.name === entry.name)); button.dataset.preset = entry.name;
    const swatch = text('span', '', 'camera-swatch'); swatch.style.setProperty('--camera-a', entry.colors[0]); swatch.style.setProperty('--camera-b', entry.colors[1]); swatch.append(icon('camera'));
    const copy = text('span', '', 'camera-copy');
    copy.append(text('strong', entry.name), text('small', `${entry.settings.width} PX / ${entry.settings.fps} FPS`)); button.append(swatch, copy);
    button.addEventListener('click', () => { if (busy || loading) return; settings = { ...entry.settings }; refresh(); });
    $('cameras').append(button);
  }
  document.querySelector('.count').textContent = String(entries.length).padStart(2, '0');
}

const controls = new Map();
function slider(key, label, parent, percent = false) {
  const wrapper = text('div', '', 'slider-control');
  const labelNode = text('label', label); labelNode.htmlFor = `setting-${key}`;
  const output = document.createElement('output'); output.htmlFor = `setting-${key}`;
  const input = document.createElement('input'); input.type = 'range'; input.id = `setting-${key}`;
  const [min, max, step] = ranges[key]; Object.assign(input, { min, max, step });
  labelNode.append(output); wrapper.append(labelNode, input); parent.append(wrapper);
  controls.set(key, { input, output, percent });
  input.addEventListener('input', () => { if (busy || loading) return; settings[key] = Number(input.value); sync(); });
  return wrapper;
}
function select(key, label, values, parent) {
  const wrapper = text('label', label, 'field');
  const input = document.createElement('select'); input.id = `setting-${key}`;
  for (const [value, title] of values) { const option = text('option', title); option.value = value; input.append(option); }
  wrapper.append(input); parent.append(wrapper); controls.set(key, { input });
  input.addEventListener('change', () => { if (busy || loading) return; settings[key] = key === 'width' ? Number(input.value) : input.value; sync(); });
}
function group(title, open = false) {
  const details = document.createElement('details'); details.className = 'setting-group'; details.open = open;
  const content = text('div', '', 'group-content'); details.append(text('summary', title), content); $('settings-controls').append(details); return content;
}
slider('intensity', 'Look intensity', $('intensity-control'), true).classList.add('intensity');
const color = group('Color & light', true);
for (const [key, label] of [['exposure','Exposure'],['temperature','Warmth'],['saturation','Saturation'],['contrast','Contrast'],['tint','Tint'],['brightness','Brightness'],['blacks','Lifted blacks']]) slider(key, label, color);
const lens = group('Lens & texture');
for (const [key, label] of [['blur','Softness'],['bloom','Highlight bloom'],['noise','Sensor noise'],['vignette','Vignette'],['aberration','Color fringing'],['distortion','Lens distortion'],['colorBits','Color depth']]) slider(key, label, lens);
const framing = group('Frame & motion', true);
const row = text('div', '', 'field-row'); framing.append(row);
select('width', 'Resolution', [176,320,480,640,960,1280,1920].map(w => [w, `${w} px wide`]), row);
select('aspect', 'Aspect', [['4:3','4:3'],['16:9','16:9'],['1:1','Square'],['11:9','11:9'],['source','Original']], row);
select('framing', 'Framing', [['crop','Center crop'],['fit','Fit with padding'],['stretch','Stretch']], framing);
const frameRate = slider('fps', 'Frame rate', framing);
const sound = group('Microphone');
select('microphone', 'Microphone character', Object.keys(microphones).map(name => [name, name]), sound); slider('volume', 'Gain (dB)', sound);
const muteLabel = text('label', '', 'checkbox'), mute = document.createElement('input'); mute.type = 'checkbox'; mute.id = 'setting-mute'; muteLabel.append(mute, text('span','Export without audio')); sound.append(muteLabel); controls.set('mute',{input:mute});
mute.addEventListener('change', () => { if (busy || loading) return; settings.mute = mute.checked; sync(); });
const compression = group('Compression');
slider('bitrate', 'Video bitrate (kbps)', compression);

function sync() {
  const isPhoto = selected?.kind === 'photo';
  for (const [key, { input, output, percent }] of controls) {
    if (input.type === 'checkbox') input.checked = settings[key]; else input.value = settings[key];
    if (output) output.textContent = percent ? `${Math.round(settings[key] * 100)}%` : Number(settings[key].toFixed(3)).toString();
    input.disabled = busy || loading;
  }
  const media = source();
  const [w, h] = dimensions(settings, media.videoWidth || media.naturalWidth || media.width, media.videoHeight || media.naturalHeight || media.height);
  $('output-meta').textContent = `${w} × ${h}${isPhoto ? '' : ` / ${settings.fps} FPS`}`;
  $('export-size').textContent = `${w} × ${h}`; $('export-fps').textContent = `${settings.fps} FPS`;
  $('export-fps').hidden = isPhoto; $('transport').hidden = isPhoto;
  frameRate.hidden = isPhoto; sound.parentElement.hidden = isPhoto; compression.parentElement.hidden = isPhoto;
  framing.parentElement.querySelector('summary').textContent = isPhoto ? 'Frame' : 'Frame & motion';
  $('video-format-field').hidden = isPhoto; $('photo-format-field').hidden = !isPhoto;
  $('export-label').textContent = isPhoto ? 'Export photo' : 'Export video';
  $('export-note').textContent = isPhoto ? 'Saves the processed photo at the selected resolution.' : formats.length ? 'Records at playback speed. Keep this tab visible.' : 'Video recording is unavailable in this browser. Photos can still be exported.';
  $('camera-label').textContent = settings.name.toUpperCase(); $('look-name').textContent = settings.name;
  $('look-description').textContent = cameras.find(c => c.name === settings.name)?.description || 'Custom preset';
  $('export').disabled = !selected || !renderer || renderer.lost || (!isPhoto && !formats.length) || busy || loading;
  $('playback').disabled = !selected || isPhoto || busy || loading; $('seek').disabled = !selected || isPhoto || busy || loading;
  $('format').disabled = busy || loading; $('photo-format').disabled = busy || loading;
  for (const id of ['import-top','import-preview','import-more','reset','save-preset','import-preset','export-preset']) $(id).disabled = busy || loading;
  for (const node of document.querySelectorAll('[data-mode]')) node.disabled = busy || loading;
  $('split').disabled = busy || loading;
  audio.update(settings, mode === 1, quiet || busy); saveCurrent(); draw();
}
function refresh() { renderCameras(); sync(); }

formats.forEach((format, index) => { const option = text('option', format.label); option.value = index; $('format').append(option); });
photoFormats.forEach((format, index) => { const option = text('option', format.label); option.value = index; $('photo-format').append(option); });
if (!formats.length) $('format').append(text('option','Recording unavailable'));

function renderClips() {
  $('media-list').replaceChildren(); $('media-count').textContent = `${clips.length} ${clips.length === 1 ? 'file' : 'files'}`;
  if (!clips.length) { const empty = text('div','','media-empty'); const copy = text('span','No media yet'); copy.append(text('small','Open a photo or video to begin.')); empty.append(icon('folder'),copy); $('media-list').append(empty); return; }
  for (const clip of clips) {
    const row = text('div','','media-row'); row.setAttribute('aria-current',String(clip === selected));
    const button = document.createElement('button'); button.className='media-select'; button.disabled=busy || loading;
    const copy = text('span',''); copy.append(text('strong',clip.file.name),text('small', `${clip.kind === 'photo' ? 'Photo' : 'Video'} · ${(clip.file.size / 1024 / 1024).toFixed(1)} MB${clip.duration ? ` · ${timecode(clip.duration)}` : ''}`)); button.append(icon('camera'),copy); button.addEventListener('click',run(() => loadClip(clip)));
    const remove = document.createElement('button'); remove.className='icon-button'; remove.setAttribute('aria-label',`Remove ${clip.file.name}`); remove.append(icon('close')); remove.disabled=busy || loading;
    remove.addEventListener('click',run(async () => {
      if (busy || loading) return;
      if (selected === clip) { video.pause(); video.removeAttribute('src'); video.load(); photo.removeAttribute('src'); selected=null; }
      URL.revokeObjectURL(clip.url); clips.splice(clips.indexOf(clip),1);
      if (!selected && clips.length) await loadClip(clips[0]);
      else if (!selected) resetToDemo();
      renderClips(); refresh();
    })); row.append(button,remove); $('media-list').append(row);
  }
}
function resetToDemo() {
  $('demo-copy').hidden=false; $('clip-title').textContent='Photo & video preview'; $('clip-title').title=''; $('rec-label').textContent='DEMO'; $('source-meta').textContent='Demo landscape'; $('current-time').textContent='00:00'; $('duration').textContent='00:00'; $('seek').value=0; draw();
}
async function loadClip(clip) {
  if (busy || loading || selected === clip) return;
  saveCurrent(); video.pause(); loading=true; sync(); renderClips();
  try {
    if (clip.kind === 'photo') {
      video.removeAttribute('src'); video.load(); photo.src=clip.url;
      try { await photo.decode(); }
      catch { throw new Error('The browser could not decode this photo. Try JPEG, PNG, or WebP.'); }
      if (!photo.naturalWidth || !photo.naturalHeight) throw new Error('This photo has no readable dimensions.');
    } else {
      photo.removeAttribute('src');
      const ready = waitFor(video,'loadeddata'); video.src=clip.url; video.load(); await ready;
      if (!Number.isFinite(video.duration) || video.duration <= 0) throw new Error('This file has no readable video duration. Try MP4, MOV, or WebM.');
      if (!video.videoWidth) throw new Error('This file does not contain browser-playable video.');
      clip.duration=video.duration;
    }
    selected=clip; settings={...clip.settings};
    $('clip-title').textContent=clip.file.name; $('clip-title').title=clip.file.name;
    $('demo-copy').hidden=true; $('rec-label').textContent='PREVIEW';
    const media=source();
    $('source-meta').textContent=`${media.naturalWidth || media.videoWidth} × ${media.naturalHeight || media.videoHeight} SOURCE`;
    $('seek').max=clip.duration || 1; $('seek').value=0; $('current-time').textContent='00:00'; $('duration').textContent=timecode(clip.duration);
  } catch(error) { selected=null; video.removeAttribute('src'); video.load(); photo.removeAttribute('src'); resetToDemo(); throw error; }
  finally { loading=false; lastFrame=-1; renderClips(); refresh(); }
}
async function importFiles(files) {
  if (busy || loading) return;
  const valid=[...files].filter(file => mediaKind(file));
  if (!valid.length) throw new Error('Choose a photo or video. JPEG, PNG, MP4, MOV, and WebM are good starting points.');
  if (clips.length + valid.length > 30) throw new Error('Keep up to 30 media files in one session. Remove a file before adding more.');
  const newClips=valid.map(file => ({file,kind:mediaKind(file),url:URL.createObjectURL(file),settings:{...settings}}));
  clips.push(...newClips); renderClips(); await loadClip(newClips[0]);
  if (valid.length !== files.length) notice('Imported photos and videos; other file types were skipped.');
}
for (const id of ['import-top','import-preview','import-more']) $(id).addEventListener('click',() => { if (!busy && !loading) $('file-input').click(); });
$('file-input').addEventListener('change',run(async event => { const files=[...event.target.files]; event.target.value=''; if(files.length) await importFiles(files); }));
$('dropzone').addEventListener('dragover', event => { event.preventDefault(); if (!busy) $('dropzone').classList.add('dragover'); });
$('dropzone').addEventListener('dragleave',() => $('dropzone').classList.remove('dragover'));
$('dropzone').addEventListener('drop',run(async event => { event.preventDefault(); $('dropzone').classList.remove('dragover'); await importFiles(event.dataTransfer.files); }));
window.addEventListener('dragover',event => event.preventDefault()); window.addEventListener('drop',event => event.preventDefault());

async function togglePlayback() {
  if (selected?.kind !== 'video' || busy || loading) return;
  if (!video.paused) video.pause();
  else { await audio.init(video); audio.update(settings,mode===1,quiet); if(video.ended) video.currentTime=0; await video.play(); }
}
$('playback').addEventListener('click',run(togglePlayback));
for (const event of ['play','pause','ended']) video.addEventListener(event,() => { const playing=!video.paused && !video.ended; $('playback').replaceChildren(icon(playing?'pause':'play')); $('playback').setAttribute('aria-label',playing?'Pause video':'Play video'); });
video.addEventListener('seeked',draw);
video.addEventListener('timeupdate',() => { $('current-time').textContent=timecode(video.currentTime); $('seek').value=video.currentTime; });
$('seek').addEventListener('input',() => { if (selected?.kind === 'video' && !busy && !loading) { video.currentTime=Number($('seek').value); $('current-time').textContent=timecode(video.currentTime); } });
for (const button of document.querySelectorAll('[data-mode]')) button.addEventListener('click',() => {
  if(busy || loading) return; mode=Number(button.dataset.mode);
  document.querySelectorAll('[data-mode]').forEach(node => node.setAttribute('aria-pressed',String(node===button)));
  $('compare-control').hidden=mode!==2; sync();
});
$('split').addEventListener('input',draw);
$('monitor').addEventListener('click',() => { quiet=!quiet; $('monitor').setAttribute('aria-pressed',String(quiet)); $('monitor').setAttribute('aria-label',quiet?'Unmute preview audio':'Mute preview audio'); $('monitor').style.color=quiet?'var(--accent)':''; audio.update(settings,mode===1,quiet || busy); });
$('fullscreen').addEventListener('click',run(async () => { if(document.fullscreenElement) await document.exitFullscreen(); else if($('screen').requestFullscreen) await $('screen').requestFullscreen(); else notice('Fullscreen is not available in this browser.'); }));
$('reset').addEventListener('click',() => { if(busy || loading) return; settings={...(cameras.find(c=>c.name===settings.name)?.settings || custom.find(p=>p.name===settings.name) || defaults)}; refresh(); notice('Camera settings reset.'); });

function persistPreset(preset) {
  const valid=validatePreset(preset);
  if (cameras.some(c=>c.name===valid.name)) throw new Error('Choose a different name from the built-in cameras.');
  const next=[...custom.filter(p=>p.name!==valid.name),valid].slice(-30);
  localStorage.setItem('reminica.presets.v2',JSON.stringify(next)); custom=next; settings={...valid}; refresh();
}
$('save-preset').addEventListener('click',() => { $('preset-name').value=cameras.some(c=>c.name===settings.name)?`${settings.name} custom`:settings.name; $('save-dialog').showModal(); $('preset-name').focus(); });
$('save-form').addEventListener('submit',run(event => { event.preventDefault(); persistPreset({...settings,name:$('preset-name').value.trim()}); $('save-dialog').close(); notice('Look saved in this browser.'); }));
$('close-save').addEventListener('click',()=> $('save-dialog').close());
$('import-preset').addEventListener('click',()=> $('preset-input').click());
$('preset-input').addEventListener('change',run(async event => { const file=event.target.files[0]; event.target.value=''; if(!file) return; if(file.size>65536) throw new Error('Preset JSON must be smaller than 64 KB.'); const value=JSON.parse(await file.text()); persistPreset(value); notice('Preset imported and applied.'); }));
function downloadBlob(blob,name) { const url=URL.createObjectURL(blob); const anchor=document.createElement('a'); anchor.href=url; anchor.download=name; anchor.click(); setTimeout(()=>URL.revokeObjectURL(url),60000); }
$('export-preset').addEventListener('click',()=>downloadBlob(new Blob([JSON.stringify(settings,null,2)],{type:'application/json'}),exportName('preset',settings.name,'json')));

$('export').addEventListener('click',run(async () => {
  if (!selected || busy || loading || !renderer) return;
  const clip=selected, preset=validatePreset({...settings}), isPhoto=clip.kind === 'photo';
  const format=isPhoto ? photoFormats[Number($('photo-format').value)] : formats[Number($('format').value)];
  if(!format) throw new Error('Choose an available export format.');
  busy=true; document.body.classList.add('busy'); exportController=new AbortController();
  $('export-progress').hidden=false; $('progress').value=0; $('progress-label').textContent='Preparing export…';
  $('rec-label').textContent=isPhoto ? 'EXPORTING' : 'RECORDING'; $('rec-label').classList.add('recording'); sync(); renderClips();
  let wakeLock;
  try {
    if (!isPhoto) wakeLock=await navigator.wakeLock?.request('screen').catch(()=>null);
    const blob=isPhoto
      ? await exportPhoto({source:photo,renderer,preset,format,signal:exportController.signal})
      : await recordVideo({video,renderer,audio,preset,format,signal:exportController.signal,onProgress:value=>{$('progress').value=value;$('progress-label').textContent=`${Math.round(value*100)}% · ${timecode(video.currentTime)} / ${timecode(video.duration)}`;}});
    const name=exportName(clip.file.name,preset.name,format.extension), url=URL.createObjectURL(blob);
    const row=text('div','','export-item'), anchor=text('a',name); anchor.href=url; anchor.download=name;
    row.append(icon('download'),anchor,text('span',`${(blob.size/1024/1024).toFixed(1)} MB`));
    const remove=document.createElement('button'); remove.className='icon-button'; remove.setAttribute('aria-label',`Discard export ${name}`);remove.append(icon('close'));
    const item={url,row}; downloads.push(item); remove.addEventListener('click',()=>{URL.revokeObjectURL(url);row.remove();downloads.splice(downloads.indexOf(item),1);$('exports').hidden=!downloads.length;}); row.append(remove);
    $('export-list').prepend(row); $('exports').hidden=false;
    anchor.click();
    if(downloads.length>5){const oldest=downloads.shift();URL.revokeObjectURL(oldest.url);oldest.row.remove();}
    notice('Export complete. If your download doesn’t start, use the link in Exports.');
  } catch(error) { notice(error.name==='AbortError'?'Export cancelled. Your source is safe.':error.message,error.name!=='AbortError'); }
  finally { await wakeLock?.release().catch(()=>{}); busy=false;exportController=null;document.body.classList.remove('busy');$('export-progress').hidden=true;$('rec-label').textContent='PREVIEW';$('rec-label').classList.remove('recording');audio.update(settings,mode===1,quiet);sync();renderClips(); }
}));
$('cancel-export').addEventListener('click',()=>exportController?.abort());
$('about').addEventListener('click',()=> $('about-dialog').showModal());
for(const id of ['close-about','about-done']) $(id).addEventListener('click',()=> $('about-dialog').close());
$('help').addEventListener('click',()=> $('help-dialog').showModal());
for(const id of ['close-help','help-done']) $(id).addEventListener('click',()=> $('help-dialog').close());
$('dismiss-notice').addEventListener('click',()=>{$('notice').hidden=true;});
window.addEventListener('keydown',run(async event=> {
  if (event.target.matches('input,select,textarea,button') || document.querySelector('dialog[open]') || event.ctrlKey || event.altKey || event.metaKey) return;
  if(event.code==='Space'){event.preventDefault();await togglePlayback();}
  if(event.key.toLowerCase()==='r') $('reset').click();
}));
window.addEventListener('beforeunload',event=>{if(busy || downloads.length){event.preventDefault();event.returnValue='';}});
window.addEventListener('pagehide',event=>{if(!event.persisted){clips.forEach(clip=>URL.revokeObjectURL(clip.url));downloads.forEach(item=>URL.revokeObjectURL(item.url));}});
function animate() {
  if(selected?.kind === 'video' && !video.paused && !busy && !loading && video.readyState>=2){const frame=Math.floor(video.currentTime*settings.fps);if(frame!==lastFrame){lastFrame=frame;draw();}}
  requestAnimationFrame(animate);
}
refresh(); animate();
if('serviceWorker' in navigator && location.protocol!=='file:') navigator.serviceWorker.register('./sw.js').catch(()=>{});
