import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { accessSync, constants, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';
import { build, createServer } from 'vite';
import { fixture } from './fixture.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../../../../../../');
const prop = 'assets/props/minnow-rod';
const styled = `${prop}/review/styled-v1`;
const paths = {
  solo: `${prop}/export/runtime-v1/minnow-rod.glb`,
  equipped: 'assets/characters/angler-minnow-fishing/export/runtime-v1/angler-minnow-fishing.glb',
};
const registrations = JSON.parse(readFileSync(join(here, 'cameras.json')));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const [job, dest, planPath] = process.argv.slice(2);
assert(['smoke', 'capture', 'build'].includes(job) && dest && (job !== 'capture' || planPath),
  'Usage: node run.mjs smoke|build <new-private-directory> | capture <new-private-directory> <review-plan.json>');
const out = resolve(dest);
const rel = relative(root, out);
assert(rel.startsWith('../'), 'Write harness output outside the repository');
mkdirSync(out);
const entry = relative(root, join(here, 'index.html'));
if (job === 'build') {
  await build({ root, configFile: false, publicDir: false,
    build: { outDir: out, rollupOptions: { input: { 'minnow-harness': join(here, 'index.html') } } } });
  process.exit(0);
}

const plan = job === 'capture' ? JSON.parse(readFileSync(resolve(planPath))) : {};
const source = `${prop}/source/styled-v1/minnow-styled-v1.blend`;
const modes = ['portable', 'toon'];
const first = { Cast: 1, Reel: 81, Pull: 245 };
const ffmpeg = process.env.FFMPEG || [...(process.env.PATH ?? '').split(':').filter(Boolean).map(p => join(p, 'ffmpeg')),
  '/usr/lib/jellyfin-ffmpeg/ffmpeg'].find(path => {
  try { accessSync(path, constants.X_OK); return true; } catch { return false; }
});
const report = { evidence: job === 'smoke' ? 'SYNTHETIC FIXTURE ONLY' : 'Frozen GLB test; not visual approval',
  sourceCameraSHA256: registrations.sourceSHA256, encoder: ffmpeg ?? null, assets: {}, frames: [], console: [], failures: [] };
const python = process.env.PYTHON || 'python3';
const command = (exe, args) => execFileSync(exe, args, { stdio: ['ignore', 'ignore', 'pipe'] });
function frame(clip, f) {
  assert(Number.isFinite(f));
  return { clip, seconds: (f - first[clip]) / 24 };
}
function safeName(name) {
  assert(typeof name === 'string' && /^[a-zA-Z0-9_-]+$/.test(name), 'Invalid output name');
  return name;
}
function encode(dir, target) {
  assert(ffmpeg, 'FFmpeg unavailable; set FFMPEG to an executable with libx264, or disable playback in a capture plan');
  command(ffmpeg, ['-nostdin', '-v', 'error', '-framerate', '24', '-start_number', '0', '-i', join(dir, '%04d.png'),
    '-vf', 'format=yuv420p', '-c:v', 'libx264', '-threads', '2', '-crf', '17', '-movflags', '+faststart', target]);
}
const defaultStills = [
  ...['profile', 'top', 'reel-end', 'three-quarter', 'reel-detail', 'lure'].map(view => ({ view, name: view, reference: view })),
  { name: 'gameplay-f031', view: 'gameplay', clip: 'Cast', frame: 31, reference: 'gameplay-f031' },
  { name: 'gameplay-f090', view: 'gameplay', clip: 'Reel', frame: 90, reference: 'gameplay-f090' },
  { name: 'reverse-grip-f090', view: 'reverse-grip', clip: 'Reel', frame: 90, reference: 'reverse-grip-f090' },
  ...[30, 30.999, 31.001].map(f => ({ name: `handoff-${String(f).replace('.', '_')}`, view: 'gameplay', clip: 'Cast', frame: f })),
  ...[81, 99, 108, 116, 117].map(f => ({ name: `reel-pad-f${f}`, view: 'reverse-grip', clip: 'Reel', frame: f })),
  ...[245, 262, 285.25, 288.65625, 289, 303].map(f => ({ name: `pull-${String(f).replace('.', '_')}`, view: 'transfer', clip: 'Pull', frame: f })),
];
const playback = [
  ['cast', 'motion', 'Cast', 61, 61], ['reel', 'motion', 'Reel', 144, 36], ['reel-pad', 'pad', 'Reel', 144, 36],
  ['pull', 'motion', 'Pull', 59, 59], ['pull-transfer', 'transfer', 'Pull', 59, 59],
];

let server, browser;
try {
  let sourcePins;
  if (job === 'capture') {
    assert.equal(sha(readFileSync(join(root, source))), registrations.sourceSHA256, 'Frozen Blender SHA mismatch');
    sourcePins = new Map(readFileSync(join(root, styled, 'SHA256SUMS'), 'utf8').trim().split('\n').map(line => {
      const [pin, path] = line.split('  ');
      return [path, pin];
    }));
    for (const model of Object.keys(paths)) {
      assert(/^[a-f0-9]{64}$/.test(plan.sha256?.[model] ?? ''), `Explicit approved SHA required for ${model}`);
    }
    for (const [model, path] of Object.entries(paths)) {
      assert.equal(sha(readFileSync(join(root, path))), plan.sha256[model], `Pinned ${model} bytes mismatch`);
    }
  }
  server = await createServer({ root, configFile: false, publicDir: false, server: { host: '127.0.0.1', port: 0 } });
  await server.listen();
  const origin = `http://127.0.0.1:${server.httpServer.address().port}`;
  browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: true,
    args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'] });
  report.browser = await browser.version();
  async function pageFor(model) {
    const page = await browser.newPage();
    report.viewport = { width: 1440, height: 900, deviceScaleFactor: 1 };
    await page.setViewport(report.viewport);
    await page.setCacheEnabled(false);
    page.on('console', msg => {
      if (['warning', 'error', 'assert'].includes(msg.type())) report.console.push({ model, type: msg.type(), text: msg.text() });
    });
    page.on('pageerror', error => report.failures.push(`${model} page error: ${error.message}`));
    const path = job === 'smoke' ? '/synthetic-fixture.glb' : `/${paths[model]}`;
    const served = job === 'smoke' ? fixture(registrations) : null;
    await page.setRequestInterception(true);
    page.on('request', request => {
      const url = new URL(request.url());
      if (url.origin === origin && job === 'smoke' && url.pathname === path) {
        return request.respond({ status: 200, contentType: 'model/gltf-binary', body: served });
      }
      if (url.origin === origin || ['blob:', 'data:'].includes(url.protocol)) return request.continue();
      report.failures.push(`Blocked non-local request: ${url.origin}`);
      return request.abort();
    });
    await page.goto(`${origin}/${entry}`);
    await page.waitForFunction(() => window.harness);
    const response = page.waitForResponse(r => r.url() === `${origin}${path}`);
    // Ensure a failed loader cannot leave the response waiter unobserved.
    const options = job === 'smoke' ? { model, rodMaterials: [0] } : { ...plan.options?.[model], model };
    const [meta, res] = await Promise.all([
      page.evaluate((path, options) => window.harness.load(path, options), path, options), response,
    ]);
    assert.equal(res.status(), 200);
    const responseSHA256 = sha(await res.buffer());
    assert.equal(responseSHA256, served ? sha(served) : plan.sha256[model], 'Actual browser response bytes did not match pin');
    assert.equal(meta.three, '164');
    report.assets[model] = { ...meta, responseSHA256, options };
    return page;
  }
  async function capture(page, args, dest, directory = out) {
    let result;
    try {
      result = await page.evaluate(args => window.harness.capture(args), args);
    } catch (error) {
      throw Error(`Capture ${args.view}/${args.mode} ${args.clip ?? 'static'} ${args.seconds ?? ''}: ${error.message}`);
    }
    const { png, ...meta } = result;
    const output = dest ? join(directory, `${safeName(dest)}.png`) : null;
    if (output) writeFileSync(output, Buffer.from(png, 'base64'));
    report.frames.push({ ...meta, output: output ? relative(out, output) : null });
    for (const error of meta.errors) report.failures.push(`${args.view}/${args.mode}: ${error}`);
    return meta;
  }
  if (job === 'smoke') {
    const page = await pageFor('equipped');
    const common = { view: 'gameplay', mode: 'toon', probes: [0, 1, 2] };
    const at = (clip, seconds, name, extra) => capture(page, { ...common, clip, seconds, ...extra }, name);
    const rest = await at('Cast', 0, 'fixture-toon');
    const portable = await at('Cast', 0, 'fixture-portable', { mode: 'portable' });
    assert.deepEqual(rest.bounds, portable.bounds);
    assert.equal(rest.renderedTriangles, 3);
    const samplePixels = await page.evaluate(async png => {
      const bitmap = await createImageBitmap(await (await fetch(`data:image/png;base64,${png}`)).blob());
      const canvas = document.createElement('canvas');
      canvas.width = bitmap.width; canvas.height = bitmap.height;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(bitmap, 0, 0);
      return [359, 480, 600].map(x => [...ctx.getImageData(x, 400, 1, 1).data]);
    }, readFileSync(join(out, 'fixture-toon.png')).toString('base64'));
    const srgb = x => Math.round(255 * (x <= .0031308 ? x*12.92 : 1.055*x**(1/2.4) - .055));
    const pigment = ((128/255 + .055) / 1.055)**2.4;
    const factor = [.9, .8, .7];
    const tint = band => band.map((v, i) => v * factor[i] * pigment);
    const expected = [tint([.61, .63, .67]), tint([1.06, 1.045, 1.015]), [.02, .4, .18]]
      .map(rgb => [...rgb.map(srgb), 255]);
    for (let i = 0; i < 3; i++) for (let c = 0; c < 4; c++) assert(Math.abs(samplePixels[i][c] - expected[i][c]) <= 1,
      `Fixture linear pigment/two bands/unlit control: ${JSON.stringify({ samplePixels, expected })}`);
    report.fixtureColour = { samplePixels, expected };
    assert.deepEqual((await at('Cast', 1.25 - 1e-5, 'fixture-before-gate')).details[0].localScale, [1, 1, 1]);
    const after = await at('Cast', 1.25, 'fixture-at-gate');
    assert.deepEqual(after.details[0].localScale, [0, 0, 0]);
    assert(after.covered < rest.covered);
    const end = await at('Reel', 1.5, 'fixture-reel-end');
    assert.equal(end.evaluatedSeconds, 1.5);
    assert.deepEqual(end.details[0].localScale, [1, 1, 1]);
    assert.notDeepEqual(end.details[0].world, rest.details[0].world);
    const rewind = await at('Reel', 0, 'fixture-reel-rewind');
    rest.details[0].world.forEach((v, i) => assert(Math.abs(v - rewind.details[0].world[i]) < 1e-6));
    await at('Pull', 58/24, 'fixture-pull-end');
    await page.evaluate(() => window.harness.reset());
    const reset = await at(null, null, 'fixture-reset');
    assert.equal(reset.covered, rest.covered);
    const assertNear = (actual, expected, tolerance = 1e-6) => {
      assert.equal(actual.length, expected.length);
      expected.forEach((v, i) => assert(Math.abs(v - actual[i]) < tolerance, `${v} != ${actual[i]}`));
    };
    reset.details.forEach((detail, i) => {
      assertNear(detail.world, rest.details[i].world);
      assert.deepEqual(detail.localScale, rest.details[i].localScale);
    });
    const anchored = await at('Reel', .375, 'fixture-anchor', { view: 'reverse-grip' });
    assert.equal(anchored.camera.anchorIndex, 3);
    const expectedCamera = registrations.views['reverse-grip'].position.map((v, i) => v + [.05, -.05, .10][i] / 4);
    assertNear(anchored.camera.position, expectedCamera, 5e-6); // Float32 Blender matrix / glTF key precision.
    assertNear(anchored.camera.direction, registrations.views['reverse-grip'].direction);
    assert.equal(report.assets.equipped.nodes.find(n => n.index === 0).name, 'Fixture | gate');
    assert.notEqual(report.assets.equipped.nodes.find(n => n.index === 0).engineName, 'Fixture | gate');
    await page.screenshot({ path: join(out, 'fixture-browser.png') });
    command(python, [join(here, 'compare.py'), '--fixture', join(out, 'fixture-compare.png'),
      ...['fixture-before-gate', 'fixture-portable', 'fixture-toon'].map(name => join(out, `${name}.png`))]);
    const dir = join(out, 'fixture-frames');
    mkdirSync(dir);
    for (const [i, name] of ['fixture-before-gate', 'fixture-at-gate'].entries()) {
      writeFileSync(join(dir, `000${i}.png`), readFileSync(join(out, `${name}.png`)));
    }
    encode(dir, join(out, 'fixture-step-24fps.mp4'));
    await page.close();
  } else {
    const pages = { solo: await pageFor('solo'), equipped: await pageFor('equipped') };
    for (const still of plan.stills ?? defaultStills) {
      const { name, view, clip, reference } = still;
      const { model } = registrations.views[view];
      const time = still.frame !== undefined ? frame(clip, still.frame) : { clip, seconds: still.seconds };
      for (const mode of modes) await capture(pages[model], { view, mode, ...time, probes: plan.probes?.[model] }, `${safeName(name)}-${mode}`);
      if (reference) {
        const ref = `${styled}/${safeName(reference)}.png`;
        assert.equal(sha(readFileSync(join(root, ref))), sourcePins.get(ref), 'Pinned Blender still SHA mismatch');
        command(python, [join(here, 'compare.py'), join(out, `${name}-compare.png`), join(root, ref),
          ...modes.map(mode => join(out, `${name}-${mode}.png`))]);
      }
    }
    if (plan.playback !== false) {
      for (const [name, view, clip, frames, period] of playback) for (const mode of modes) {
        const dir = join(out, `${name}-${mode}-frames`);
        mkdirSync(dir);
        for (let i = 0; i < frames; i++) {
          await capture(pages.equipped, { view, mode, clip, seconds: (i % period) / 24, probes: plan.probes?.equipped },
            String(i).padStart(4, '0'), dir);
        }
        encode(dir, join(out, `${name}-${mode}-24fps.mp4`));
      }
    }
  }
} catch (error) {
  report.failures.push(String(error));
  if (error.stderr?.length) report.failures.push(error.stderr.toString());
} finally {
  if (job === 'capture' && report.console.length) {
    console.error('See report.json for browser console warnings/errors');
  }
  if (report.console.some(entry => entry.type !== 'warning')) report.failures.push('Browser console errors/assertions; see console log');
  try {
    await browser?.close();
  } finally {
    await server?.close();
  }
  writeFileSync(join(out, 'report.json'), JSON.stringify(report, null, 2) + '\n');
  console.log(`${report.evidence}: ${report.frames.length} captures; ${report.failures.length} failures; ${report.console.length} console warning/error entries`);
  if (report.failures.length) {
    console.error(report.failures.join('\n'));
    process.exitCode = 1;
  }
}
