#!/usr/bin/env node
// Plans a soundtrack that moves through every mood (tools/reel.py), reads the
// demo's cues for that length, renders the music and its spectrum, records
// demo/index.html frame by frame with the spectrum driving the dithered
// visualiser, and muxes picture and sound into one video.
//
//   node tools/make-video.mjs [--fps 60] [--scale 2] [--out media/demo.mp4]
//
// Needs Node 22+, Python 3 with numpy, ffmpeg, and a Chrome or Chromium
// (set CHROME=/path/to/chrome if it is not found).
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const args = Object.fromEntries(
  process.argv.slice(2).reduce((out, a, i, all) => (a.startsWith('--') ? [...out, [a.slice(2), all[i + 1]]] : out), []),
);
const FPS = Number(args.fps || 60);
const SCALE = Number(args.scale || 2);
const OUT = path.resolve(args.out || path.join(root, 'media/demo.mp4'));
const [W, H] = [1080, 1440];

function findChrome() {
  if (process.env.CHROME) return process.env.CHROME;
  const cache = path.join(os.homedir(), 'Library/Caches/ms-playwright');
  const found = [];
  if (fs.existsSync(cache)) {
    for (const dir of fs.readdirSync(cache).filter((d) => /^chromium-\d+$/.test(d)).sort().reverse()) {
      found.push(path.join(cache, dir, 'chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'));
      found.push(path.join(cache, dir, 'chrome-mac/Chromium.app/Contents/MacOS/Chromium'));
      found.push(path.join(cache, dir, 'chrome-linux/chrome'));
    }
  }
  found.push(
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
  );
  const hit = found.find((p) => fs.existsSync(p));
  if (!hit) throw new Error('No Chrome found. Set CHROME=/path/to/chrome.');
  return hit;
}

async function launch() {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'demo-soundtrack-'));
  const chrome = spawn(findChrome(), [
    '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
    '--hide-scrollbars', '--force-color-profile=srgb', '--allow-file-access-from-files', 'about:blank',
  ], { stdio: ['ignore', 'ignore', 'pipe'] });
  const url = await new Promise((resolve, reject) => {
    let log = '';
    chrome.stderr.on('data', (d) => {
      log += d;
      const m = log.match(/DevTools listening on (ws:\/\/\S+)/);
      if (m) resolve(m[1]);
    });
    chrome.on('exit', () => reject(new Error(`Chrome exited:\n${log}`)));
  });
  // Wait for Chrome to exit before removing its profile: it keeps writing to
  // it for a moment after the signal, and an early delete fails.
  const exited = new Promise((resolve) => chrome.once('exit', resolve));
  const removeProfile = () => {
    try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 }); } catch { /* leave it to the OS */ }
  };
  process.on('exit', () => { chrome.kill('SIGKILL'); removeProfile(); });
  const kill = async () => { chrome.kill('SIGKILL'); await exited; removeProfile(); };
  return { url, kill };
}

function connect(url) {
  const ws = new WebSocket(url);
  let id = 0;
  const pending = new Map();
  ws.addEventListener('message', (event) => {
    const msg = JSON.parse(event.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? reject(new Error(msg.error.message)) : resolve(msg.result);
    }
  });
  const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    pending.set(++id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params, sessionId }));
  });
  return new Promise((resolve) => ws.addEventListener('open', () => resolve({ send, close: () => ws.close() })));
}

function run(cmd, argv) {
  const r = spawnSync(cmd, argv, { stdio: 'inherit' });
  if (r.status !== 0) throw new Error(`${cmd} failed`);
}

const { url, kill } = await launch();
const cdp = await connect(url);
const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
const { sessionId } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
const send = (method, params) => cdp.send(method, params, sessionId);
const evaluate = async (expression) => (await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })).result.value;

await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: SCALE, mobile: false });
await send('Page.navigate', { url: `${pathToFileURL(path.join(root, 'demo/index.html'))}?export` });
for (let i = 0; i < 100 && !(await evaluate('!!window.demoReady')); i++) await new Promise((r) => setTimeout(r, 50));
await evaluate('window.demoReady');

// The plan first: which moods play when. The page needs it to know its length and its cues.
const media = path.dirname(OUT);
fs.mkdirSync(media, { recursive: true });
const segmentsFile = path.join(media, 'segments.json');
run('python3', [path.join(root, 'tools/reel.py'), '--segments', segmentsFile]);
await evaluate(`setSegments(${fs.readFileSync(segmentsFile, 'utf8')})`);
const duration = await evaluate('window.DURATION');
const cues = await evaluate('window.CUES');

const work = fs.mkdtempSync(path.join(os.tmpdir(), 'demo-soundtrack-out-'));
const silent = path.join(work, 'video.mp4');
const cuesFile = path.join(media, 'cues.json');
fs.writeFileSync(cuesFile, `${JSON.stringify(cues, null, 2)}\n`);

// Then the music, so its spectrum can drive the visualiser frame by frame.
const music = path.join(work, 'music.wav');
const spectrumFile = path.join(media, 'spectrum.json');
run('python3', [path.join(root, 'tools/reel.py'), '--cues', cuesFile, '--out', music, '--spectrum', spectrumFile, '--fps', String(FPS)]);
await evaluate(`setSpectrum(${fs.readFileSync(spectrumFile, 'utf8')})`);

const frames = Math.round(duration * FPS);
console.log(`recording ${frames} frames at ${W * SCALE}×${H * SCALE}, ${FPS} fps`);
const ffmpeg = spawn('ffmpeg', [
  '-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
  '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', silent,
], { stdio: ['pipe', 'inherit', 'inherit'] });
const closed = new Promise((resolve) => ffmpeg.on('close', resolve));
for (let f = 0; f < frames; f++) {
  await evaluate(`render(${f / FPS})`);
  const { data } = await send('Page.captureScreenshot', { format: 'jpeg', quality: 95, clip: { x: 0, y: 0, width: W, height: H, scale: 1 } });
  if (!ffmpeg.stdin.write(Buffer.from(data, 'base64'))) await new Promise((r) => ffmpeg.stdin.once('drain', r));
  if (f % FPS === 0) process.stdout.write(`\r${Math.round((f / frames) * 100)}%`);
}
ffmpeg.stdin.end();
await closed;
cdp.close();
await kill();
process.stdout.write('\r100%\n');

run('ffmpeg', ['-v', 'error', '-y', '-i', silent, '-i', music, '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
  '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '48000', '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', OUT]);
fs.rmSync(work, { recursive: true, force: true });
console.log(`wrote ${OUT}, ${segmentsFile}, ${cuesFile} and ${spectrumFile}`);
