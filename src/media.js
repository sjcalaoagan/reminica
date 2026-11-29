export function mediaKind(file) {
  if (file.type.startsWith('image/') || /\.(jpe?g|png|webp|avif|gif|bmp|tiff?|heic|heif|svg)$/i.test(file.name)) return 'photo';
  if (file.type.startsWith('video/') || /\.(mp4|m4v|mov|webm|mkv|avi)$/i.test(file.name)) return 'video';
  return null;
}

export const photoFormats = [
  { label: 'PNG · Lossless', mime: 'image/png', extension: 'png' },
  { label: 'JPEG', mime: 'image/jpeg', extension: 'jpg' },
];

export async function exportPhoto({ source, renderer, preset, format, signal }) {
  signal.throwIfAborted();
  if (renderer.lost) throw new Error('The graphics context was lost. Reload the studio.');
  renderer.draw(source, preset);
  const blob = await new Promise(resolve => renderer.canvas.toBlob(resolve, format.mime, .92));
  signal.throwIfAborted();
  if (renderer.lost) throw new Error('The graphics context was lost. Reload the studio.');
  if (!blob?.size) throw new Error('The browser could not encode this photo. Try another format.');
  if (blob.type !== format.mime) throw new Error('This browser does not support the selected photo format. Try PNG.');
  return blob;
}
