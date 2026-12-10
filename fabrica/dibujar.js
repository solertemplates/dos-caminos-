// Fábrica diaria: dibuja UN vídeo con la app (fabrica/pagina.html) en Chromium sin pantalla.
// node fabrica/dibujar.js <guion_con_voz.txt> <segundos> <fuente 0-4> <carpeta_salida>
// Deja: video_app.mp4 (imagen de la app, sin sonido), audio_app.s16 (música + efectos de la app, PCM), portada.jpg, info.json
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const http = require('http'), fs = require('fs'), path = require('path');

const raiz = path.resolve(__dirname, '..');
const TIPOS = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.html': 'text/html; charset=utf-8', '.json': 'application/json', '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.mp3': 'audio/mpeg' };

(async () => {
  const [guion, D = '30', fuente = '0', salida = 'salida'] = process.argv.slice(2);
  fs.mkdirSync(salida, { recursive: true });
  const srv = http.createServer((q, r) => {
    const f = path.join(raiz, decodeURIComponent(q.url.split('?')[0]));
    if (!f.startsWith(raiz)) { r.writeHead(403); return r.end(); }
    fs.readFile(f, (e, d) => { if (e) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': TIPOS[path.extname(f)] || 'application/octet-stream' }); r.end(d); });
  }).listen(0);
  const port = srv.address().port;
  const nav = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
  const p = await nav.newPage();
  p.on('pageerror', (e) => console.log('ERROR en la página:', e.message));
  p.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') console.log('consola:', m.text()); });
  await p.goto(`http://localhost:${port}/fabrica/pagina.html`);
  await p.waitForFunction('window.listo', null, { timeout: 60000 });
  const t0 = Date.now();
  const r = await p.evaluate(([t, d, f]) => window.preparar(t, d, f), [fs.readFileSync(guion, 'utf8'), +D, +fuente]);
  if (r.errores) { console.log('El guion tiene errores:\n- ' + r.errores.join('\n- ')); await nav.close(); srv.close(); process.exit(2); }
  fs.writeFileSync(path.join(salida, 'audio_app.s16'), Buffer.from(r.audio, 'base64'));
  fs.writeFileSync(path.join(salida, 'portada.jpg'), Buffer.from(r.portada, 'base64'));
  // imagen: cada fotograma de la app → ffmpeg (H.264, 30 fps constantes, fotograma clave cada segundo)
  const total = Math.round(+D * r.fps);
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(r.fps), '-c:v', 'mjpeg', '-i', '-',
    '-frames:v', String(total), '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', String(r.fps),
    '-g', String(r.fps), '-keyint_min', String(r.fps), '-sc_threshold', '0', '-movflags', '+faststart', path.join(salida, 'video_app.mp4')], { stdio: ['pipe', 'inherit', 'inherit'] });
  const fin = new Promise((ok, mal) => ff.on('close', (c) => (c === 0 ? ok() : mal(new Error('ffmpeg terminó con ' + c)))));
  const escribir = (buf) => new Promise((ok) => (ff.stdin.write(buf) ? ok() : ff.stdin.once('drain', ok)));
  const LOTE = 15;
  for (let i = 0; i < total; i += LOTE) {
    const fs64 = await p.evaluate(([a, n]) => window.fotogramas(a, n), [i, Math.min(LOTE, total - i)]);
    for (const f of fs64) await escribir(Buffer.from(f, 'base64'));
    if (i % (r.fps * 5) === 0) console.log(`  fotograma ${i}/${total}`);
  }
  ff.stdin.end();
  await fin;
  await nav.close(); srv.close();
  delete r.audio; delete r.portada;
  r.fotogramas = total; r.segundos_dibujo = Math.round((Date.now() - t0) / 1000);
  fs.writeFileSync(path.join(salida, 'info.json'), JSON.stringify(r, null, 2));
  console.log(`Dibujado con la app ${r.version}: ${total} fotogramas a ${r.fps} fps en ${r.segundos_dibujo} s`);
})().catch((e) => { console.error(e); process.exit(1); });
