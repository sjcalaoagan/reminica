import { cp, mkdir, rm } from 'node:fs/promises';
await rm('dist', { recursive: true, force: true });
await mkdir('dist');
for (const name of ['index.html', 'styles.css', 'src', 'icon.svg', 'manifest.webmanifest', 'sw.js']) {
  await cp(name, `dist/${name}`, { recursive: true });
}
console.log('Built Reminica in dist/');
