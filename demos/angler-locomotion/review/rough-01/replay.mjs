import { createServer } from 'vite';
import puppeteer from 'puppeteer-core';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const demo = '/demos/angler-locomotion';
const library = `${demo}/review/rough-01/probes.js`;
const review = '/assets/characters/angler-locomotion/review/rough-01';
const accepted = '/assets/characters/angler-locomotion/export/angler-locomotion.glb';
const fishing = '/assets/characters/angler-minnow-fishing/export/runtime-v2/angler-minnow-fishing.glb';
const variant = process.argv[2] ?? 'baseline';
if (!['baseline', 'candidate'].includes(variant)) throw Error('Use baseline or candidate');
const candidate = variant === 'candidate';
const asset = candidate ? `${review}/candidate/angler-locomotion-rough.glb` : accepted;
if (!existsSync(`.${asset}`)) throw Error(`Missing input: ${asset}`);

function replace(source, anchor, text) {
  if (source.split(anchor).length !== 2) throw Error(`Replay anchor changed: ${anchor}`);
  return source.replace(anchor, () => text);
}

// Serve-only taps on the live game modules. Production files and build are untouched.
const hooks = {
  name: 'isolated-riverside-replay',
  enforce: 'pre',
  apply: 'serve',
  transform(source, id) {
    if (id.endsWith(`${demo}/fishing.js`)) {
      source = replace(source, '    planted, near, act, abort, action, cancel,', `    planted, near, act, abort, action, cancel,
    review: () => ({ model, state, clip: runningClip?.name, clipTime, sampledTime }),`);
      source = replace(source, '        effects.release(tip);', `        effects.release(tip);
        window.__release = { clipTime, sampledTime, tip: tip.toArray() };`);
      return source;
    }
    if (!id.endsWith(`${demo}/movement.js`)) return;
    source = `import { makeProbes } from '${library}';\nlet tick = 0;\nconst reviewNow = () => tick * 1000 / 60;\n` + source;
    source = source.replaceAll('performance.now()', 'reviewNow()');
    // Sprint expiry is polled by the unchanged update/input code every fixed tick.
    source = replace(source, 'if (deadline) {', 'if (deadline && !window.__fixedReplay) {');
    source = replace(source, "new URL('../../assets/characters/angler-locomotion/export/angler-locomotion.glb', import.meta.url)", `new URL('${asset}', location.origin)`);
    // Candidate's ONLY pose change: separate Idle clock; unchanged locomotion phase/restPhase.
    if (candidate) {
      source = replace(source, '  rest.time = restPhase * rest.getClip().duration;', '  rest.time = (tick / 60) % rest.getClip().duration;');
      source = replace(source, '  rest = sample(clips[0].clone());', `  const idle = animations.find((clip) => clip.name === 'Idle' && clip.duration > 0);
  if (!idle) throw Error('Candidate GLB must have a nonempty Idle clip');
  rest = sample(idle);`);
    }
    const start = source.indexOf('  let previous = reviewNow();');
    const end = source.indexOf('\n}\n\nstart().catch', start);
    if (start < 0 || end < 0) throw Error('Replay animation-loop anchors changed');
    return source.slice(0, start) + `  const sampleFrame = makeProbes({ model, motionRoot, camera, view, fishing });
  const read = (contacts = true) => sampleFrame({
    contacts, tick, phase, movingWeight, weights, desiredWeights, rest, cycles, keys,
  });
  const draw = () => {
    fishing.positionBeacon(camera);
    renderer.render(scene, camera);
  };
  window.__replay = {
    read,
    advance(n, render) {
      if (n !== tick + 1) throw Error('Nonsequential replay tick');
      tick = n;
      update(1 / 60);
      if (render) draw();
      return read();
    },
    draw,
  };` + source.slice(end);
  },
};

// Keys go through Chromium's browser input queue and the real handlers (no game-state setters).
// Event at tick n happens AFTER sampling n, BEFORE the n→n+1 simulation step.
const schedule = [
  [192, '+d', 'Idle → Walk (side-on course)'],
  [312, '+Shift', 'Walk → Run'],
  [432, '-Shift', 'Run → Walk'],
  [522, '-d', 'Walk → rest'],
  [570, '+r -r', 'Reset at landing before burst course (avoid field edge)'],
  [582, '+Shift +d', 'Rest → Run'],
  [672, '+Space -Space', 'Run → Sprint; timed expiry at 747'],
  [837, '-d -Shift', 'Recovered Run → rest'],
  [900, '+r -r', 'Reset at landing'],
  [936, '+f -f', 'Idle → Cast'],
  [1032, '+Escape -Escape', 'Cancel → Idle'],
  [1050, '+r -r', 'Reset at landing'],
  [1080, '+d', 'Short sideways Walk at landing'],
  [1092, '+f -f', 'Walk → Cast while D is held'],
  [1098, '-d', 'Release D while planted'],
  [1188, '+Escape -Escape', 'Cancel → Idle'],
];
const frames = 1212; // Include n=0; even n<1212 are encoded at 30 fps.
const viewport = { width: 1440, height: 900, deviceScaleFactor: 1 };
const out = resolve(`.${review}/gameplay`);
mkdirSync(out, { recursive: true });
const scratch = mkdtempSync('/tmp/opencode/riverside-');
const digest = (path) => createHash('sha256').update(readFileSync(path)).digest('hex');
const server = await createServer({ plugins: [hooks], server: { host: '127.0.0.1', port: 0, hmr: false, watch: null } });
let browser;
try {
  await server.listen();
  const port = server.httpServer.address().port;
  browser = await puppeteer.launch({
    executablePath: process.env.CHROME ?? '/usr/bin/google-chrome',
    args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  const page = await browser.newPage();
  await page.setViewport(viewport);
  await page.evaluateOnNewDocument(() => { window.__fixedReplay = true; });
  const messages = [];
  for (const event of ['console', 'pageerror', 'requestfailed', 'response']) page.on(event, (msg) => {
    if (event === 'response' && msg.status() < 400) return;
    messages.push(event === 'console' ? `${msg.type()}: ${msg.text()}` : `${event}: ${
      msg.url ? `${msg.status?.() ?? ''} ${msg.url()}` : msg.message ?? msg}`);
  });
  await page.goto(`http://127.0.0.1:${port}${demo}/movement-demo.html`);
  await page.waitForFunction(() => !!window.__replay && document.querySelector('#fishing-hud').dataset.state === 'ready');
  const rows = [];
  const switches = [];
  for (let n = 0; n < frames; n++) {
    const filmed = n % 2 === 0;
    rows.push(await page.evaluate((n, filmed) => {
      if (n) return window.__replay.advance(n, filmed);
      window.__replay.draw();
      return window.__replay.read();
    }, n, filmed));
    if (filmed) {
      await page.screenshot({ path: `${scratch}/${String(n / 2).padStart(4, '0')}.jpg`, type: 'jpeg', quality: 94, captureBeyondViewport: false });
    }
    const cue = schedule.find(([tick]) => tick === n);
    if (cue) {
      const fishingSwitch = /\+f|\+Escape/.test(cue[1]);
      const beforeInput = fishingSwitch ? await page.evaluate(() => window.__replay.read(false)) : null;
      for (const key of cue[1].split(' ')) await page.keyboard[key[0] === '+' ? 'down' : 'up'](key.slice(1));
      if (fishingSwitch) switches.push({
        tick: n, label: cue[2], beforeInput, afterInput: await page.evaluate(() => window.__replay.read(false)),
      });
    }
    if (n % 120 === 0) console.log(`${variant}: ${n}/${frames}`);
  }
  const sources = [asset, accepted, fishing, 'movement-demo.html', 'movement.css', 'movement.js', 'fishing.js', 'fishing-effects.js', 'river-field.js']
    .map((file) => file.startsWith('/') ? file : `${demo}/${file}`);
  const report = {
    variant, viewport, tickRate: 60, videoRate: 30, frames, camera: 'Unchanged Riverside follow camera',
    browser: await browser.version(), messages,
    inputs: schedule, switches,
    hashes: Object.fromEntries([...new Set(sources)].map((file) => [file, digest(`.${file}`)])),
  };
  writeFileSync(`${out}/${variant}-run.json`, JSON.stringify(report, null, 2) + '\n');
  writeFileSync(`${out}/${variant}-samples.jsonl`, rows.map((row) => JSON.stringify(row)).join('\n') + '\n');
  execFileSync('gst-launch-1.0', ['-q', 'multifilesrc', `location=${scratch}/%04d.jpg`, `stop-index=${frames / 2 - 1}`,
    'caps=image/jpeg,framerate=30/1', '!', 'jpegdec', '!', 'videoconvert', '!', 'vp8enc', 'deadline=10000', 'cpu-used=6',
    'threads=4', 'target-bitrate=5500000', '!', 'webmmux', '!', 'filesink', `location=${out}/${variant}.webm`], { stdio: 'inherit' });
  execFileSync('python3', [resolve(`.${library.replace('probes.js', 'summarize.py')}`), out, variant, scratch], { stdio: 'inherit' });
} finally {
  await browser?.close();
  await server.close();
  rmSync(scratch, { recursive: true, force: true });
}
