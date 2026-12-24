// Deterministic frame renderer for film.html (single headless Chrome instance, CDP).
// Page contract: window.__ready, window.__renderFrame(i)->Promise, document.title READY|ERROR.
// env: FILM_URL (target page, e.g. http://127.0.0.1:8899/<proj>/film/film.html), CHROME (chrome.exe path)
// usage:
//   node film_shot.js still <out.png> <t> [w] [h]
//   node film_shot.js seq   <outDir> <startFrame> <endFrame> [quality] [w] [h]
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const os = require('os');

const MODE = process.argv[2];
const URL_BASE = process.env.FILM_URL || 'http://127.0.0.1:8899/f1_pu_video/film/film.html';
let W = 1080, H = 1920;
let out, t = 0, start = 0, end = 0, quality = 95;
if (MODE === 'still') {
  out = process.argv[3]; t = parseFloat(process.argv[4] || '1');
  if (process.argv[5]) W = parseInt(process.argv[5], 10);
  if (process.argv[6]) H = parseInt(process.argv[6], 10);
} else {
  out = process.argv[3]; start = parseInt(process.argv[4], 10); end = parseInt(process.argv[5], 10);
  if (process.argv[6]) quality = parseInt(process.argv[6], 10);
  if (process.argv[7]) W = parseInt(process.argv[7], 10);
  if (process.argv[8]) H = parseInt(process.argv[8], 10);
}
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const PORT = 9300 + Math.floor(Math.random() * 500);
const profile = path.join(os.tmpdir(), 'cdp-film-' + PORT);
const chrome = spawn(CHROME, [
  '--headless=new', '--no-proxy-server', '--disable-extensions', '--no-first-run',
  '--no-default-browser-check', '--hide-scrollbars', '--mute-audio',
  '--ignore-gpu-blocklist', '--enable-webgl', '--force-device-scale-factor=1',
  '--disable-background-timer-throttling', '--disable-renderer-backgrounding',
  '--disable-backgrounding-occluded-windows',
  `--window-size=${W},${H}`, `--user-data-dir=${profile}`,
  `--remote-debugging-port=${PORT}`, 'about:blank'
], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function getWs() {
  for (let i = 0; i < 60; i++) {
    try {
      const j = await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json();
      if (j.webSocketDebuggerUrl) return j.webSocketDebuggerUrl;
    } catch (e) { /* retry */ }
    await sleep(250);
  }
  throw new Error('devtools not reachable');
}

(async () => {
  let ws, id = 0; const pending = new Map();
  const send = (method, params = {}, sessionId) => new Promise((res, rej) => {
    const i = ++id; pending.set(i, { res, rej });
    ws.send(JSON.stringify({ id: i, method, params, sessionId }));
  });
  try {
    ws = new WebSocket(await getWs());
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
    ws.onmessage = ev => {
      const m = JSON.parse(ev.data);
      if (m.id && pending.has(m.id)) { const { res, rej } = pending.get(m.id); pending.delete(m.id); m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result); }
    };
    const { targetId } = await send('Target.createTarget', { url: 'about:blank' });
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
    await send('Page.enable', {}, sessionId);
    await send('Runtime.enable', {}, sessionId);
    await send('Log.enable', {}, sessionId);
    await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false }, sessionId);
    ws.addEventListener('message', ev => {
      const m = JSON.parse(ev.data);
      if (m.method === 'Runtime.consoleAPICalled' && (m.params.type === 'error' || m.params.type === 'warning')) {
        console.log('[console.' + m.params.type + ']', (m.params.args || []).map(a => a.value || a.description || '').join(' ').slice(0, 300));
      }
      if (m.method === 'Runtime.exceptionThrown') { const d = m.params.exceptionDetails || {}; console.log('[exception]', (d.exception && d.exception.description) || d.text || JSON.stringify(d).slice(0, 400), (d.url || '').slice(-60) + ':' + (d.lineNumber + 1)); }
    });
    const url = MODE === 'still' ? `${URL_BASE}?t=${t}` : URL_BASE;
    await send('Page.navigate', { url }, sessionId);

    const t0 = Date.now(); let ready = false;
    while (Date.now() - t0 < 240000) {
      await sleep(600);
      try {
        const r = await send('Runtime.evaluate', { expression: `JSON.stringify({ready:!!window.__ready,title:document.title,err:window.__error||null})`, returnByValue: true }, sessionId);
        const st = JSON.parse(r.result.value);
        if (st.ready) { ready = true; break; }
        if (/ERROR/.test(st.title)) { console.log('PAGE ERROR', st); break; }
      } catch (e) { /* navigating */ }
    }
    if (!ready) throw new Error('page not ready');
    console.log('ready in', ((Date.now() - t0) / 1000).toFixed(1) + 's');

    if (MODE === 'still') {
      await sleep(250);
      const shot = await send('Page.captureScreenshot', { format: 'png' }, sessionId);
      fs.writeFileSync(out, Buffer.from(shot.data, 'base64'));
      console.log('saved', out);
    } else {
      fs.mkdirSync(out, { recursive: true });
      const t1 = Date.now();
      for (let i = start; i < end; i++) {
        await send('Runtime.evaluate', { expression: `window.__renderFrame(${i})`, awaitPromise: true, returnByValue: true }, sessionId);
        const shot = await send('Page.captureScreenshot', { format: 'jpeg', quality, fromSurface: true }, sessionId);
        fs.writeFileSync(path.join(out, `f_${String(i).padStart(5, '0')}.jpg`), Buffer.from(shot.data, 'base64'));
        if ((i - start) % 30 === 0 || i === end - 1) {
          const el = (Date.now() - t1) / 1000, done = i - start + 1;
          console.log(`frame ${i} (${done}/${end - start})  ${(el / done).toFixed(2)}s/f  eta ${(((end - start) - done) * el / done / 60).toFixed(1)}min`);
        }
      }
      console.log('SEQ DONE', ((Date.now() - t1) / 1000).toFixed(1) + 's');
    }
    await send('Browser.close');
  } catch (e) {
    console.error('FAIL', e.message); process.exitCode = 1;
  } finally { try { chrome.kill(); } catch (e) { } }
})();
