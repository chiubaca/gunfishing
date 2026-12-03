import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { join, relative } from 'node:path';
import { createServer } from 'vite';
import puppeteer from 'puppeteer-core';

export async function captureNative({ here, project, stage, bytes, dry }) {
  const scratch = mkdtempSync(join(stage, '.native-'));
  const out = join(stage, 'native');
  mkdirSync(out);
  const movement = readFileSync('demos/angler-locomotion/movement.js', 'utf8');
  const unlit = movement.match(/^function unlitAsset\(model\) \{[\s\S]*?^\}/m)?.[0];
  assert.ok(unlit);
  const server = await createServer({
    cacheDir: join(scratch, 'vite'),
    server: { host: '127.0.0.1', port: 0, hmr: false, watch: null },
    plugins: [{
      name: 'boot-flex-native-capture',
      resolveId: id => id === 'virtual:boot-flex-unlit' ? '\0' + id : undefined,
      load: id => id === '\0virtual:boot-flex-unlit' ? `import * as THREE from 'three';\nexport ${unlit}` : undefined,
      configureServer(server) {
        server.middlewares.use((req, res, next) => {
          const i = ['/__boot-flex-native/b.glb', '/__boot-flex-native/c.glb'].indexOf(req.url);
          if (i < 0) return next();
          if (!bytes[i]) return res.writeHead(404).end();
          res.setHeader('Content-Type', 'model/gltf-binary');
          res.end(bytes[i]);
        });
      },
    }],
  });
  let browser;
  try {
    await server.listen();
    browser = await puppeteer.launch({
      executablePath: process.env.CHROME ?? '/usr/bin/google-chrome',
      userDataDir: join(scratch, 'chrome'),
      args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
    });
    const viewport = { width: 1440, height: 900, deviceScaleFactor: 1 };
    const page = await browser.newPage();
    await page.setViewport(viewport);
    const messages = [];
    page.on('console', m => messages.push(`${m.type()}: ${m.text()}`));
    page.on('pageerror', e => messages.push(String(e)));
    page.on('requestfailed', r => messages.push(`Request failed: ${r.url()}`));
    page.on('response', r => { if (r.status() >= 400) messages.push(`${r.status()} ${r.url()}`); });
    const port = server.httpServer.address().port;
    await page.goto(`http://127.0.0.1:${port}/${relative(project, join(here, 'native.html'))}${dry ? '?dry' : ''}`);
    try {
      await page.waitForFunction(() => !!window.__native, { timeout: 10000 });
    } catch (cause) {
      throw Error(`Native page did not initialize: ${messages.join('; ')}`, { cause });
    }
    const report = { viewport, rate: 48, browser: await browser.version(), messages, clips: {} };
    const show = (clip, index, view) => page.evaluate((...args) => window.__native(...args), clip, index, view);
    for (const [clip, ticks, stops] of [['Sprint', 24, [4,10]], ['Run', 32, [3,11]]]) {
      const id = clip.toLowerCase();
      const count = ticks * (dry ? 1 : 4);
      const samples = [];
      const renderDir = join(scratch, id);
      mkdirSync(renderDir);
      for (let i = 0; i < ticks; i++) {
        const snap = await show(clip, i, '3Q');
        assert.equal(snap.t, (i % ticks)/48);
        const path = join(renderDir, `${String(i).padStart(4, '0')}.png`);
        await page.screenshot({ path });
        if (stops.some(f => Math.abs(f - snap.frame) <= .5)) {
          copyFileSync(path, join(out, `${id}-f${snap.frame}-3q.png`));
          samples.push(snap);
        }
      }
      // A native cycle is deterministic and starts again at t=0. Repeat the
      // source images exactly so the 1× review lasts four complete cycles.
      for (let i = ticks; i < count; i++)
        copyFileSync(join(renderDir, `${String(i%ticks).padStart(4,'0')}.png`),
          join(renderDir, `${String(i).padStart(4,'0')}.png`));
      for (const f of stops) for (const angle of ['side','rear']) {
        samples.push(await show(clip, 2 * (f - 1), angle));
        await page.screenshot({ path: join(out, `${id}-f${f}-${angle}.png`) });
      }
      execFileSync('gst-launch-1.0', ['-q', 'multifilesrc', `location=${renderDir}/%04d.png`,
        `stop-index=${count-1}`, 'caps=image/png,framerate=48/1', '!', 'pngdec', '!', 'videoconvert', '!',
        'vp8enc', 'deadline=10000', 'cpu-used=6', 'target-bitrate=9500000', 'threads=4',
        '!', 'webmmux', '!', 'filesink', `location=${out}/${id}.webm`], { stdio: 'inherit' });
      report.clips[clip] = { count, seconds: count/48, cycles: count/ticks, samples };
    }
    assert.ok(messages.every(line => /^debug: \[vite\] (connecting\.\.\.|connected\.)$/.test(line)), messages.join('\n'));
    return report;
  } finally {
    await browser?.close();
    await server.close();
    rmSync(scratch, { recursive: true, force: true });
  }
}
