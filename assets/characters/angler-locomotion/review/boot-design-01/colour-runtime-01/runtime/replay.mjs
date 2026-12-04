import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { cp, mkdir, mkdtemp, readFile, realpath, rename, rm, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { join, resolve, sep } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';

const here = fileURLToPath(new URL('.', import.meta.url));
const root = fileURLToPath(new URL('../../../../../../../', import.meta.url));
const viewport = { width: 1440, height: 900, deviceScaleFactor: 1 };
const demo = '/demos/angler-locomotion/movement-demo.html';
const controlFile = 'assets/characters/angler-locomotion/export/boot-flex-02/angler-boot-flex-02.glb';
const fishingFile = 'assets/characters/angler-minnow-fishing/export/runtime-v2/angler-minnow-fishing.glb';
const controlSha = '94d57a73c5e597dee32ab22df976cfecfbc8fc2e743a51e2f412dae5e13a2447';
const fishingSha = '66c306154fd2de27c2de41351e31d4ac0c2a1e7c2b8fdd1eeff01b8a941ceb27';
const fittedSha = '9f423eabc348bcf8ee67c657c87edfb5920296bc03fda901e8409f88de79926c';
const colouredSha = 'd2df2c21becfc1d5201cfb9d75df2817d933e301202f8842e9fd0db3c8a42d46';
const prior = resolve(here, '../../fastening-playback-01/runtime/gameplay');
const gameplay = join(here, 'gameplay');
const fitFile = resolve(here, '../../fastening-playback-01/exports/fitted.glb');
const colourFile = resolve(here, '../exports/coloured.glb');
const palette = {
  'Leather upper': '805237', 'Navy instep': '3c4b65',
  'Dark leather strap': '5f3b2a', 'Ochre toe cap': 'dda055',
  'Rubber sole': 'bd854b', 'Brass buckle': 'd9a65e',
};
const { durationMs, keys } = JSON.parse(await readFile(join(here, 'schedule.json')));
const sha = b => createHash('sha256').update(b).digest('hex');
const [mode, arg, ...extra] = process.argv.slice(2);
assert(!extra.length && ((mode === '--prepare' && !arg) || (['--capture', '--serve'].includes(mode) && arg)),
  'Use --prepare, --capture <coordinator-handoff.json> or --serve <coordinator-handoff.json>');
const prepare = mode === '--prepare';
const serve = mode === '--serve';
const capture = mode === '--capture';
const scratch = await mkdtemp('/tmp/opencode/riverside-colour-');
console.log(`Scratch: ${scratch}`);
const reportPath = join(scratch, 'replay.json');
const report = {
  result: 'in progress', evidence: prepare ? 'fitted readiness probe only (no capture)' :
    serve ? 'shared built preview probe' : 'coloured vs archived fitted gameplay',
  viewport, durationMs, keys, scratch, runs: {},
};
const assets = new Map();
const sharedAssets = new Set();
const save = () => writeFile(reportPath, JSON.stringify(report, null, 2) + '\n');
const run = (cmd, args, opts) => execFileSync(cmd, args, {
  encoding: 'utf8', maxBuffer: 8 * 1024 * 1024, ...opts,
});
let server, browser;

try {
  const fishing = await readFile(join(root, fishingFile));
  assert.equal(sha(fishing), fishingSha, fishingFile);
  if (prepare) {
    assets.set('fitted', { hash: fittedSha, file: fitFile });
  } else {
    const handoff = JSON.parse(await readFile(arg, 'utf8'));
    assert.equal(handoff.independentExport, 'pass', 'Need independent colour export pass first');
    assert.deepEqual(handoff.hashes, { fitted: fittedSha, coloured: colouredSha });
    const checks = await realpath(join(here, '../checks'));
    const evidence = await realpath(resolve(checks, handoff.checkFile));
    assert(evidence.startsWith(checks + sep), 'Handoff checkFile must resolve inside checks/');
    const checked = await readFile(evidence, 'utf8');
    assert.equal(sha(checked), handoff.checkFileSha256, 'Independent report bytes differ from signed-off handoff');
    const gate = JSON.parse(checked);
    assert.equal(gate.colourOnlyReplay, 'pass');
    assert.equal(gate.hashes.coloured, colouredSha);
    assert.equal(gate.hashes.fitted, fittedSha);
    report.handoff = { ...handoff, checkFile: evidence };
    assert.equal(sha(await readFile(fitFile)), fittedSha);
    assets.set('coloured', { hash: colouredSha, file: colourFile });
  }
  for (const [label, a] of assets) {
    a.bytes = await readFile(a.file);
    assert.equal(sha(a.bytes), a.hash, `Locked ${label} export`);
    a.path = `/__colour/${a.hash}.glb`;
  }

  const build = serve
    ? await capturedBuild()
    : await buildPreview(assets.values().next().value.path);
  if (capture) {
    for (const el of ['multifilesrc', 'jpegdec', 'videoconvert', 'vp8enc', 'webmmux']) run('gst-inspect-1.0', [el]);
  }

  const host = serve ? run('tailscale', ['ip', '-4']).trim() : '127.0.0.1';
  const port = serve ? Number(process.env.PREVIEW_PORT || '18173') : 0;
  assert(!serve || (/^(100\.)\d+\.\d+\.\d+$/.test(host) && Number.isInteger(port) && port > 1024 && port <= 65535));
  const dist = join(build, 'dist');
  server = createServer(serveFile);
  await new Promise((done, reject) => {
    server.once('error', reject);
    server.listen(port, host, done);
  });
  const origin = `http://${host}:${server.address().port}`;
  const angle = process.env.ANGLE || 'gl';
  browser = await puppeteer.launch({
    executablePath: process.env.CHROME ?? '/usr/bin/google-chrome',
    args: ['--no-sandbox', '--no-proxy-server', '--use-gl=angle', `--use-angle=${angle}`, '--enable-unsafe-swiftshader'],
  });
  report.browser = { version: await browser.version(), angle, origin };
  for (const [label, a] of assets) await replay(label, a, origin);
  if (capture) await compareAndStage();
  report.result = 'pass';
  await save();
  console.log(`Results: ${reportPath}`);
  if (capture) await publish();
  if (serve) {
    console.log(`Verified Chrome preview: ${origin}${demo}`);
    await browser.close();
    browser = undefined;
    await new Promise(done => {
      process.once('SIGINT', done);
      process.once('SIGTERM', done);
    });
  }

  async function serveFile(req, res) {
    try {
      const path = new URL(req.url, origin).pathname;
      if (!['GET', 'HEAD'].includes(req.method)) return res.writeHead(405).end();
      const asset = [...assets.values()].find(a => a.path === path);
      let bytes;
      if (asset) bytes = asset.bytes;
      else if (path === '/favicon.ico') return res.writeHead(204).end();
      else if (path === demo || (/^\/assets\/[A-Za-z0-9_.-]+$/.test(path) &&
        (!serve || sharedAssets.has(path.slice(1))))) {
        bytes = await readFile(join(dist, path.slice(1)));
      } else if (serve && /^\/gameplay\/(?:coloured|fitted)[A-Za-z0-9.-]*\.(?:jpg|webm)$/.test(path)) {
        bytes = await readFile(join(gameplay, path.split('/').pop()));
      } else if (serve && /^\/gameplay\/(?:replay\.json|build\.log|RESULTS\.md|playback\.json)$/.test(path)) {
        bytes = await readFile(join(gameplay, path.split('/').pop()));
      } else return res.writeHead(404).end();
      const types = { html: 'text/html', js: 'text/javascript', css: 'text/css', glb: 'model/gltf-binary',
        json: 'application/json', log: 'text/plain', md: 'text/plain; charset=utf-8', jpg: 'image/jpeg', webm: 'video/webm' };
      const headers = { 'Content-Type': types[path.split('.').pop()] ?? 'application/octet-stream',
        'Cache-Control': 'no-store', 'Accept-Ranges': 'bytes' };
      let status = 200;
      if (req.headers.range) {
        const range = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range);
        const start = range?.[1] ? Number(range[1]) : Math.max(0, bytes.length - Number(range?.[2]));
        const end = range?.[1] && range[2] ? Math.min(Number(range[2]), bytes.length - 1) : bytes.length - 1;
        if (!range || !(start <= end && end < bytes.length)) {
          return res.writeHead(416, { 'Content-Range': `bytes */${bytes.length}` }).end();
        }
        headers['Content-Range'] = `bytes ${start}-${end}/${bytes.length}`;
        bytes = bytes.subarray(start, end + 1);
        status = 206;
      }
      res.writeHead(status, { ...headers, 'Content-Length': bytes.length }).end(req.method === 'HEAD' ? undefined : bytes);
    } catch {
      res.writeHead(404).end();
    }
  }
} catch (e) {
  report.result = 'failed';
  report.error = String(e.stack ?? e);
  throw e;
} finally {
  await save();
  await browser?.close();
  if (server) await new Promise(done => server.close(done));
}

// In serve mode this is populated from the exact build requests in the
// completed capture, so unrelated demo outputs are not exposed.
function addSharedAssets(assets) {
  for (const path of Object.keys(assets)) sharedAssets.add(path);
}

async function capturedBuild() {
  const saved = JSON.parse(await readFile(join(gameplay, 'replay.json')));
  assert.equal(saved.result, 'pass');
  assert.deepEqual(saved.handoff, report.handoff);
  assert.equal(saved.runs.coloured.expectedSha256, colouredSha);
  const build = await realpath(join(saved.scratch, 'app'));
  assert(/^\/tmp\/opencode\/riverside-colour-[^/]+\/app$/.test(build));
  assert.equal(sha(await readFile(join(build, 'dist', demo.slice(1)))), saved.builtPageSha256);
  for (const [path, hash] of Object.entries(saved.builtAssets)) {
    assert(/^assets\/[A-Za-z0-9_.-]+$/.test(path));
    assert.equal(sha(await readFile(join(build, 'dist', path))), hash, path);
  }
  addSharedAssets(saved.builtAssets);
  return build;
}

async function buildPreview(assetPath) {
  const build = join(scratch, 'app');
  await mkdir(build);
  // All existing Vite entries get built, but copy only their source + current
  // runtime dependencies. No write/rebuild in the working tree or live dist.
  for (const name of ['package.json', 'package-lock.json', 'vite.config.js', 'index.html', 'demos']) {
    await cp(join(root, name), join(build, name), { recursive: true,
      filter: p => !p.split(sep).includes('review') });
  }
  await cp(join(root, 'node_modules'), join(build, 'node_modules'), { recursive: true, verbatimSymlinks: true,
    filter: p => !['.vite', '.vite-temp'].includes(p.split(sep).at(-1)) });
  for (const file of [fishingFile, 'assets/characters/angler-v4/export/angler-v4.glb',
    'assets/characters/angler-minnow-fishing/runtime/three/animated-skin-bounds.js']) {
    await mkdir(join(build, file, '..'), { recursive: true });
    await cp(join(root, file), join(build, file));
  }
  const movement = join(build, 'demos/angler-locomotion/movement.js');
  let js = await readFile(movement, 'utf8');
  report.movementSourceSha256 = sha(js);
  assert.equal(sha(await readFile(join(root, controlFile))), controlSha, 'Shipped Boot Flex control changed');
  function replace(from, to) {
    assert.equal(js.split(from).length, 2, `Scratch patch anchor: ${from}`);
    js = js.replace(from, to);
  }
  replace(`import * as THREE from 'three';`,
    `import * as THREE from 'three';\nimport * as replay from './observe.js';`);
  replace(`new URL('../../${controlFile}', import.meta.url)`,
    `new URL(${JSON.stringify(assetPath)}, location.origin)`);
  replace('const { scene: model, animations } = await new GLTFLoader().loadAsync(glbUrl.href);',
    'const gltf = await new GLTFLoader().loadAsync(glbUrl.href);\n  replay.asset(gltf);\n  const { scene: model, animations } = gltf;');
  replace('    renderer.render(scene, camera);\n  });',
    '    renderer.render(scene, camera);\n    replay.frame(now, dt, camera, motionRoot, renderer, cycles, rest, phase, currentGait, currentSpeed);\n  });');
  await cp(join(here, 'observe.js'), join(build, 'demos/angler-locomotion/observe.js'));
  await writeFile(movement, js);
  const buildLog = join(scratch, 'build.log');
  const built = spawnSync('npm', ['run', 'build'], { cwd: build, encoding: 'utf8' });
  await writeFile(buildLog, `${built.stdout ?? ''}\n${built.stderr ?? ''}`);
  report.build = { result: built.status === 0 ? 'pass' : 'failed', command: 'npm run build', log: buildLog };
  assert.equal(built.status, 0, `Build failed; see ${buildLog}`);
  report.builtPageSha256 = sha(await readFile(join(build, 'dist', demo.slice(1))));
  return build;
}

async function compareAndStage() {
    const archiveBytes = await readFile(join(prior, 'replay.json'));
    const archive = JSON.parse(archiveBytes);
    assert.equal(archive.result, 'pass', 'Existing fitted capture must have passed');
    assert.equal(archive.movementSourceSha256, report.movementSourceSha256, 'Stock demo source changed since fitted');
    for (const field of ['durationMs', 'viewport', 'keys']) assert.deepEqual(archive[field], report[field]);
    const fitted = archive.runs.fitted;
    const { coloured } = report.runs;
    assert(fitted.assets.some(a => a.sha256 === fittedSha && a.status === 200));
    assert(fitted.assets.some(a => a.sha256 === fishingSha && a.status === 200));
    assert.deepEqual(fitted.clips, coloured.clips);
    assert.deepEqual(fitted.gaits.map(g => [g.gait, g.speed]), coloured.gaits.map(g => [g.gait, g.speed]));
    const garments = r => r.visibilityAtReady.filter(m =>
      m.materials.some(mat => mat.name === 'Character • illustrated colour'))
      .map(m => ({ node: m.node, ancestorVisible: m.ancestorVisible, skinned: m.skinned }));
    assert.deepEqual(garments(fitted), garments(coloured));
    report.fittedArchive = { path: join(prior, 'replay.json'), sha256: sha(archiveBytes), assets: fitted.assets,
      browser: archive.browser, gaits: fitted.gaits, travel: fitted.travel, cadence: fitted.cadence,
      media: fitted.media, errors: fitted.errors, inputErrorMs: fitted.inputErrorMs };
    const eventDeltaMs = fitted.inputErrorMs.map((e, i) => coloured.inputErrorMs[i] - e);
    const gaitDeltaMs = fitted.gaits.map((g, i) => coloured.gaits[i].ms - g.ms);
    const norm = (a, b) => Math.hypot(...b.map((v, i) => v - a[i]));
    const phaseAndFraming = [];
    for (let t = 0; t <= durationMs; t += 100) {
      const [a, b] = [fitted, coloured].map(r => r.frames.findLast(f => f.ms <= t));
      const dp = Math.abs(a.phase - b.phase);
      phaseAndFraming.push({ ms: t, sourceMs: [a.ms, b.ms], gaits: [a.gait, b.gait],
        phaseDeltaCycles: Math.min(dp, 1 - dp), travelDelta: norm(a.root, b.root),
        cameraDelta: norm(a.camera, b.camera) });
    }
    report.match = {
      eventDeltaMs, gaitDeltaMs, phaseAndFraming,
      stills: coloured.media.stills.map(s => {
        const aligned = fitted.media.stills.find(f => f.videoMs === s.videoMs);
        const a = aligned?.closestRaf ?? fitted.frames.reduce((a, b) =>
          Math.abs(b.ms - s.videoMs) < Math.abs(a.ms - s.videoMs) ? b : a);
        const b = s.closestRaf;
        const dp = Math.abs(a.phase - b.phase);
        return { mark: s.mark, videoMs: s.videoMs, gaits: [a.gait, b.gait],
          phaseDeltaCycles: Math.min(dp, 1 - dp), runClipSeconds: [a.actions[1][0], b.actions[1][0]],
          cameraDelta: norm(a.camera, b.camera), fittedRafApproximate: !aligned };
      }),
      endTravelDelta: coloured.travel - fitted.travel,
      graphicsMatch: fitted.graphics.renderer === coloured.graphics.renderer,
      startCameraMatch: JSON.stringify(fitted.start.camera) === JSON.stringify(coloured.start.camera) &&
        JSON.stringify(fitted.start.cameraRotation) === JSON.stringify(coloured.start.cameraRotation) &&
        fitted.start.fov === coloured.start.fov,
    };
    assert(report.match.graphicsMatch && report.match.startCameraMatch);
    assert(eventDeltaMs.every(v => Math.abs(v) <= 45), 'A/B input variance exceeds 45 ms');
    assert(gaitDeltaMs.every(v => Math.abs(v) <= 80), 'A/B gait variance exceeds 80 ms');
    assert(report.match.stills.every(s => s.gaits[0] === s.gaits[1]), 'A/B marked gaits differ');
    assert(Math.abs(report.match.endTravelDelta) <= .4, 'A/B travel differs by >0.4 units');
    assert.equal(sha(await readFile(join(prior, 'fitted.webm'))), fitted.media.sha256);
    const media = join(scratch, 'gameplay');
    const names = ['fitted.webm', ...coloured.media.stills.map(s => s.image.replace(/^coloured-/, 'fitted-'))];
    for (const file of names) await cp(join(prior, file), join(media, file));
    await cp(report.build.log, join(media, 'build.log'));
}

async function publish() {
    // Rename one completed directory, never replace existing stable evidence.
    await cp(reportPath, join(scratch, 'gameplay/replay.json'));
    const staging = await mkdtemp(join(here, '.publish-'));
    try {
      await cp(join(scratch, 'gameplay'), staging, { recursive: true });
      await rename(staging, gameplay);
    } finally {
      await rm(staging, { recursive: true, force: true });
    }
}

async function replay(label, asset, origin) {
  const page = await browser.newPage();
  const r = report.runs[label] = {
    pageUrl: `${origin}${demo}`, candidatePath: asset.file, expectedSha256: asset.hash,
    console: [], network: [],
  };
  const bad = [];
  page.on('console', m => {
    r.console.push(`${m.type()}: ${m.text()}`);
    if (['warning', 'error'].includes(m.type())) bad.push(m.text());
  });
  page.on('pageerror', e => bad.push(`pageerror: ${e.message}`));
  page.on('requestfailed', req => bad.push(`failed: ${req.url()} ${req.failure()?.errorText}`));
  page.on('response', res => {
    r.network.push({ url: res.url(), status: res.status(), cached: res.fromCache() });
    if (res.status() >= 400) bad.push(`HTTP ${res.status()}: ${res.url()}`);
  });
  try {
    await page.setViewport(viewport);
    await page.setCacheEnabled(false);
    await page.bringToFront();
    const cdp = await page.createCDPSession();
    // Make the inspector retain these *browser responses*, not a second fetch.
    const buffer = Math.max(asset.bytes.length, 20_000_000) * 2;
    await cdp.send('Network.enable', { maxResourceBufferSize: buffer, maxTotalBufferSize: buffer * 2 });
    const responses = new Map();
    cdp.on('Network.responseReceived', ({ requestId, response }) => {
      if (response.url.endsWith('.glb')) responses.set(requestId, { requestId, response });
    });
    await page.goto(r.pageUrl);
    await page.waitForFunction(() =>
      window.__fasteningTrace?.readyFrame && document.hasFocus() && !document.hidden &&
      document.querySelector('#fishing-hud').dataset.state === 'ready' &&
      document.getElementById('message').hidden && !document.getElementById('reset').disabled,
    { timeout: 20000 });
    r.assets = [];
    for (const { requestId, response } of responses.values()) {
      const { body, base64Encoded } = await cdp.send('Network.getResponseBody', { requestId });
      assert(base64Encoded && response.status === 200 && !response.fromDiskCache);
      const bytes = Buffer.from(body, 'base64');
      const hash = sha(bytes);
      assert.equal(hash, response.url === origin + asset.path ? asset.hash : fishingSha, response.url);
      r.assets.push({ url: response.url, sha256: hash, bytes: bytes.length, status: response.status });
    }
    assert.equal(r.assets.length, 2);
    assert(r.assets.some(a => a.url === origin + asset.path && a.sha256 === asset.hash));
    assert(r.assets.some(a => a.url.startsWith(`${origin}/assets/angler-minnow-fishing-`) && a.sha256 === fishingSha));
    r.visibilityAtReady = await page.evaluate(() => __fasteningTrace.visibility());
    assert(r.visibilityAtReady.length && r.visibilityAtReady.every(m => m.ancestorVisible));
    r.graphics = await page.evaluate(() => __fasteningTrace.graphics);
    assert.deepEqual(r.graphics.canvas, [1440, 900]);
    assert.deepEqual(r.graphics.view, [1440, 900, 1]);
    assert.deepEqual([r.graphics.outputColorSpace, r.graphics.toneMapping], ['srgb', 0]);
    if (label === 'coloured') {
      const bootMeshes = r.visibilityAtReady.filter(m => m.materials.some(
        m => m.name.startsWith('Boot colour preview 01 • ')));
      const entries = bootMeshes.flatMap(m => m.materials.map(mat => {
        assert(m.skinned && mat.type === 'MeshBasicMaterial' && mat.visible && !mat.transparent &&
          mat.opacity === 1 && !mat.map && !mat.fog && !mat.toneMapped);
        return [mat.name.replace('Boot colour preview 01 • ', ''), mat.color];
      }));
      assert.deepEqual(Object.fromEntries(entries), palette);
      assert.equal(entries.length, 8); // four combined leg primitives and paired straps/hoops
      r.livePaletteHex = Object.fromEntries(entries);
    }
    if (!serve) {
      report.builtAssets = {};
      for (const { url, status } of r.network) {
        const path = new URL(url).pathname.slice(1);
        if (status === 200 && url.startsWith(`${origin}/assets/`)) {
          report.builtAssets[path] = sha(await readFile(join(scratch, 'app/dist', path)));
        }
      }
    }
    assert.deepEqual(bad, []);
    if (!capture) {
      r.clips = await page.evaluate(() => __fasteningTrace.clips);
      return;
    }

    const captures = [];
    cdp.on('Page.screencastFrame', ({ metadata, data, sessionId }) => {
      captures.push({ ms: metadata.timestamp * 1000, metadata, data });
      void cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
    });
    await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 95, everyNthFrame: 1 });
    await page.keyboard.press('r'); // Real Riverside reset; not part of the timed schedule.
    const before = performance.now();
    const clocks = await page.evaluate(() => {
      const now = performance.now();
      __fasteningTrace.start = now + 450; // common recorder warm-up, excluded from output
      return { now, t0: __fasteningTrace.start, timeOrigin: performance.timeOrigin };
    });
    const after = performance.now();
    r.clock = { ...clocks, calibrationRoundTripMs: after - before };
    const nodeT0 = (before + after) / 2 + clocks.t0 - clocks.now;
    const waitUntil = async ms => {
      while (nodeT0 + ms - performance.now() > 0.5) {
        await sleep(Math.max(1, nodeT0 + ms - performance.now() - 1));
      }
    };
    for (const k of keys) {
      await waitUntil(k.ms);
      await page.keyboard[k.method](k.key);
    }
    await waitUntil(durationMs + 100); // only allows the last compositor frame to arrive
    await cdp.send('Page.stopScreencast');
    const telemetry = await page.evaluate(() => {
      const { visibility, ...t } = __fasteningTrace;
      return { ...t, visibilityAtEnd: visibility() };
    });
    Object.assign(r, { graphics: telemetry.graphics, clips: telemetry.clips,
      focus: telemetry.focus, visibilityAtEnd: telemetry.visibilityAtEnd });
    r.errors = bad;
    const { t0, timeOrigin } = clocks;
    r.inputs = telemetry.inputs.map(e => ({ ...e, relativeMs: e.at - t0 }));
    r.frames = telemetry.frames.map(f => ({ ...f, ms: f.raf - t0 }));
    r.captureFrames = captures.map(({ ms, metadata }) => ({ ms: ms - timeOrigin - t0, metadata }));
    const frames = r.frames.filter(f => f.ms >= 0 && f.ms <= durationMs);
    r.gaits = frames.filter((f, i) => f.gait !== frames[i - 1]?.gait)
      .map(f => ({ gait: f.gait, speed: f.speed, ms: f.ms, phase: f.phase, actions: f.actions }));
    r.start = r.frames.findLast(f => f.ms < 0);
    r.end = frames.at(-1);
    if (r.start && r.end) r.travel = Math.hypot(r.end.root[0] - r.start.root[0], r.end.root[2] - r.start.root[2]);
    r.cadence = cadence(frames.map(f => f.ms), r.captureFrames.map(c => c.ms), frames);
    await save();

    assert.deepEqual(bad, []);
    assert.deepEqual(r.graphics.canvas, [1440, 900]);
    assert.deepEqual(r.graphics.view, [1440, 900, 1]);
    assert.deepEqual(r.visibilityAtEnd, r.visibilityAtReady);
    assert.equal(r.start.gait, 'Standing');
    assert.equal(r.start.fishing, 'ready');
    assert.deepEqual(r.inputs.map(e => [e.type, e.code, e.trusted, e.repeat]), [
      ['keydown', 'KeyR', true, false], ['keyup', 'KeyR', true, false],
      ['keydown', 'KeyD', true, false], ['keydown', 'ShiftLeft', true, false],
      ['keydown', 'Space', true, false], ['keyup', 'Space', true, false],
      ['keyup', 'KeyD', true, false], ['keyup', 'ShiftLeft', true, false],
    ]);
    const targets = [500, 1500, 3000, 3000, 4100, 4100];
    r.inputErrorMs = r.inputs.slice(2).map((e, i) => e.relativeMs - targets[i]);
    assert(r.inputs.slice(0, 2).every(e => e.relativeMs < 0));
    assert(r.inputErrorMs.every(e => Math.abs(e) <= 55), 'Input timing exceeds 55 ms');
    assert(r.focus.filter(e => e.at >= t0 && e.at < t0 + durationMs).every(e => e.visible && e.focused));
    assert.deepEqual(r.gaits.map(g => [g.gait, g.speed]),
      [['Standing', 0], ['Walk', 1.78], ['Run', 4.2], ['Sprint', 8.48], ['Standing', 0]]);
    assert(frames.every(f => f.visible && ['ready', 'away'].includes(f.fishing)), 'Unexpected swap, action or hidden page');
    assert.deepEqual(r.clips.map(c => c.name), ['Walk', 'Run', 'Sprint', 'Walk']);
    assert(r.clips.every(c => c.trackCount > 0));
    for (const [i, gait] of ['Walk', 'Run', 'Sprint'].entries()) {
      assert(frames.some(f => f.gait === gait && f.actions[i][1] > .9), `${gait} is not dominant in runtime`);
    }
    assert(frames.every(f => ['L', 'R'].every(side => Object.entries(f.bootAnchors)
      .some(([name, [x, y, z]]) => name.toLowerCase() === `foot.${side.toLowerCase()}` &&
        x >= 8 && x <= 1432 && y >= 8 && y <= 892 && z >= -1 && z <= 1))), 'Foot anchor outside canvas');
    assert(r.travel > 16 && r.travel < 18.3, `Travel unexpected: ${r.travel} units`);
    assert(r.cadence.simulationLossMs <= 100, 'Runtime dt clamp lost >100 ms');
    assert(r.cadence.capture.maxGapMs <= 100 && r.cadence.capture.hz >= 25,
      'Capture cadence below 25 fps or gap exceeds 100 ms');
    await encode(label, captures, timeOrigin + t0, r);
    await save();
  } finally {
    r.errors = bad;
    await page.close();
  }
}

function cadence(raf, captured, frames) {
  const summary = stamps => {
    const gaps = stamps.slice(1).map((v, i) => v - stamps[i]).sort((a, b) => a - b);
    return { count: stamps.length, hz: (stamps.length - 1) * 1000 / (stamps.at(-1) - stamps[0]),
      p95GapMs: gaps[Math.floor(gaps.length * .95)], maxGapMs: gaps.at(-1) };
  };
  const ordered = captured.slice().sort((a, b) => a - b);
  return { raf: summary(raf),
    capture: summary([ordered.findLast(ms => ms <= 0), ...ordered.filter(ms => ms > 0 && ms < durationMs),
      ordered.find(ms => ms >= durationMs)]),
    simulationLossMs: raf.at(-1) - raf[0] - frames.slice(1).reduce((sum, f) => sum + 1000 * f.dt, 0),
  };
}

async function encode(label, captures, epoch, r) {
  const media = join(scratch, 'gameplay');
  const frames = join(scratch, `${label}-encode`);
  await mkdir(media, { recursive: true });
  await mkdir(frames);
  const fps = 30;
  const count = durationMs * fps / 1000; // 153 frames
  const sorted = captures.slice().sort((a, b) => a.ms - b.ms);
  let j = 0;
  const picks = [];
  for (let i = 0; i < count; i++) {
    const target = epoch + i * 1000 / fps;
    while (j + 1 < sorted.length && sorted[j + 1].ms <= target) j++;
    assert(sorted[j].ms <= target && target - sorted[j].ms <= 150, 'Missing frame on capture timeline');
    picks.push(j);
    await writeFile(join(frames, `${String(i).padStart(4, '0')}.jpg`), Buffer.from(sorted[j].data, 'base64'));
  }
  const clip = join(media, `${label}.webm`);
  run('gst-launch-1.0', ['-q', 'multifilesrc', `location=${frames}/%04d.jpg`, `stop-index=${count - 1}`,
    `caps=image/jpeg,framerate=${fps}/1`, '!', 'jpegdec', '!', 'videoconvert', '!',
    'vp8enc', 'target-bitrate=6000000', 'deadline=1', 'cpu-used=3', 'threads=4',
    '!', 'webmmux', '!', 'filesink', `location=${clip}`]);
  const probe = process.env.FFPROBE || '/opt/Radarr/ffprobe';
  const { streams: [video], format } = JSON.parse(run(probe, [
    '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', clip,
  ]));
  assert.deepEqual([video.width, video.height, Number(video.nb_read_frames)], [1440, 900, count]);
  // WebM/GStreamer timebase can round the clip end by a fraction of a ms.
  assert(Math.abs(Number(format.duration) * 1000 - durationMs) < 1, `Unexpected clip duration ${format.duration}`);
  r.media = {
    clip: `${label}.webm`, sha256: sha(await readFile(clip)), fps,
    frames: count, durationSeconds: Number(format.duration), dimensions: [video.width, video.height],
    distinctCaptures: new Set(picks).size, stills: [],
  };
  for (const [mark, i] of [['ready', 0], ['run-near-f4r', 64], ['run', 72], ['run-near-f12l', 74],
    ['sprint', 104], ['stopped', 146]]) {
    const image = `${label}-${mark}.jpg`;
    await cp(join(frames, `${String(i).padStart(4, '0')}.jpg`), join(media, image));
    const captureMs = sorted[picks[i]].ms - epoch;
    r.media.stills.push({ image, mark, videoMs: i * 1000 / fps, captureMs,
      closestRaf: r.frames.reduce((a, b) => Math.abs(b.ms - captureMs) < Math.abs(a.ms - captureMs) ? b : a) });
  }
}
