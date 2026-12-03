// Usage: node smoke.mjs <built Field Trial URL>
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { writeFileSync } from 'node:fs';
import puppeteer from 'puppeteer-core';

const url = new URL(process.argv[2]).href;
const here = new URL('.', import.meta.url);
const wanted = {
  'boot-flex-02': '94d57a73c5e597dee32ab22df976cfecfbc8fc2e743a51e2f412dae5e13a2447',
  'minnow-fishing': '66c306154fd2de27c2de41351e31d4ac0c2a1e7c2b8fdd1eeff01b8a941ceb27',
};
const desktop = { width: 1440, height: 900, deviceScaleFactor: 1 };
const phone = { width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true };
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME ?? '/usr/bin/google-chrome',
  args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});
const report = { url, browser: await browser.version(), runs: {} };
try {
  async function open(label, viewport) {
    const page = await browser.newPage();
    await page.setCacheEnabled(false);
    await page.setViewport(viewport);
    const record = report.runs[label] = { viewport, messages: [], assets: [], states: [] };
    const blobs = [];
    page.on('console', m => record.messages.push(`${m.type()}: ${m.text()}`));
    page.on('pageerror', e => record.messages.push(`pageerror: ${e.message}`));
    page.on('requestfailed', req => record.messages.push(`failed: ${req.url()}`));
    page.on('response', res => {
      if (res.status() >= 400) record.messages.push(`HTTP ${res.status()}: ${res.url()}`);
      if (res.url().endsWith('.glb')) blobs.push(res);
    });
    await page.evaluateOnNewDocument(() => {
      window.smokeReleases = [];
      window.smokeCastInputs = [];
      addEventListener('keydown', e => {
        if (e.isTrusted && e.code === 'KeyF') window.smokeCastInputs.push(performance.now());
      }, true);
    });
    await page.goto(url);
    const wait = (selector, prop, value) => page.waitForFunction((sel, prop, value) => {
      const el = document.querySelector(sel);
      return (prop === 'state' ? el.dataset.state : el[prop]) === value;
    }, { timeout: 10000, polling: 'mutation' }, selector, prop, value);
    const gait = (value, speed) => Promise.all([wait('#gait', 'textContent', value), wait('#speed', 'textContent', speed)]);
    const fish = state => wait('#fishing-hud', 'state', state);
    const sprint = state => wait('.sprint-control', 'state', state);
    await fish('ready');
    await gait('Standing', '0.00');
    await wait('#message', 'hidden', true);
    await wait('#reset', 'disabled', false);
    for (const res of blobs) {
      const id = Object.keys(wanted).find(id => res.url().includes(id));
      assert.ok(id, `Unexpected asset: ${res.url()}`);
      assert.equal(res.status(), 200);
      // Fetch the exact URL seen by Chrome; the 18 MB response can exceed
      // Chrome's inspector cache, but the HTTP body is available on the server.
      const served = await fetch(res.url());
      assert.equal(served.status, 200);
      const sha256 = createHash('sha256').update(new Uint8Array(await served.arrayBuffer())).digest('hex');
      assert.equal(sha256, wanted[id]);
      record.assets.push({ id, url: res.url(), status: res.status(), sha256 });
    }
    assert.deepEqual(record.assets.map(a => a.id).sort(), Object.keys(wanted).sort());
    const state = async label => {
      record.states.push(await page.evaluate(label => ({
        label, gait: document.querySelector('#gait').textContent,
        speed: document.querySelector('#speed').textContent,
        fishing: document.querySelector('#fishing-hud').dataset.state,
        status: document.querySelector('#fish-state').textContent,
        sprint: document.querySelector('.sprint-control').dataset.state,
        score: document.querySelector('#fish-score').textContent,
      }), label));
    };
    const shot = file => page.screenshot({ path: new URL(`${file}.jpg`, here).pathname, quality: 94, type: 'jpeg' });
    await state('ready');
    await shot(`${label}-ready`);
    return { page, record, gait, fish, sprint, state, shot, wait };
  }

  const d = await open('desktop', desktop);
  const keys = d.page.keyboard;
  // Observe the release in the production bundle with a non-pausing DevTools
  // breakpoint, not an overridden response or a different locomotion model.
  const cdp = await d.page.createCDPSession();
  const scripts = [];
  cdp.on('Debugger.scriptParsed', s => scripts.push(s));
  await cdp.send('Debugger.enable');
  const main = scripts.find(s => /\/movement-demo-[^/]+\.js$/.test(s.url));
  assert.ok(main);
  const { scriptSource } = await cdp.send('Debugger.getScriptSource', { scriptId: main.scriptId });
  const cue = /([$\w]+)=([$\w]+),([$\w]+)\(\1\),([$\w]+)\.release\(([$\w]+)\),([$\w]+)\("flight"\)/.exec(scriptSource);
  assert.ok(cue, 'Could not locate bundled Cast handoff');
  const [, clipTime, releaseTime, pose, , tip] = cue;
  const poseSource = new RegExp(`function ${pose}\\(([$\\w]+)\\)\\{([$\\w]+)!==\\1`).exec(scriptSource);
  assert.ok(poseSource, 'Could not locate sampled pose time');
  const target = cue.index + cue[0].indexOf('.release(') - cue[4].length;
  const prefix = scriptSource.slice(0, target).split('\n');
  await cdp.send('Debugger.setBreakpoint', {
    location: { scriptId: main.scriptId, lineNumber: prefix.length - 1, columnNumber: prefix.at(-1).length },
    condition: `window.smokeReleases.push({clipTime:${clipTime}, authored:${releaseTime}, sampled:${poseSource[2]}, tip:${tip}.toArray(), now:performance.now()}), false`,
  });
  await keys.down('d');
  await d.gait('Walk', '1.78');
  await d.state('keyboard Walk');
  await keys.down('Shift');
  await d.gait('Run', '4.20');
  await d.state('keyboard Run');
  await d.shot('desktop-run');
  await keys.press('Space');
  await d.gait('Sprint', '8.48');
  await d.sprint('active');
  await d.state('keyboard Sprint');
  await d.shot('desktop-sprint');
  await d.gait('Run', '4.20');
  await d.sprint('cooldown');
  await d.state('Sprint expiration and Run recovery');
  await keys.up('d');
  await keys.up('Shift');
  await d.gait('Standing', '0.00');
  await d.state('stop');
  await keys.press('r');
  await d.fish('ready');
  await d.sprint('standing');
  await d.state('keyboard Reset');

  async function cast(label, sideWalk) {
    if (sideWalk) {
      await keys.down('d');
      await d.gait('Walk', '1.78');
      await d.fish('ready');
      await d.state('sideways Walk in casting zone');
    }
    await keys.press('f');
    if (sideWalk) await keys.up('d');
    await d.fish('cast');
    await d.gait('Planted', '0.00');
    await d.state(`${label} → Cast`);
    await d.fish('flight');
    await d.state(`${label} → float flight`);
    if (sideWalk) await d.shot('desktop-walk-cast-release');
    await keys.press('Escape');
    await d.fish('ready');
    await d.gait('Standing', '0.00');
    await d.wait('#fish-state', 'textContent', 'Cast cancelled');
    await d.state(`${label} → Cancel`);
  }
  await cast('standing', false);
  await cast('sideways Walk', true);
  d.record.releases = await d.page.evaluate(() => window.smokeReleases.map(({ now, ...cue }, i) => ({
    ...cue, wallSecondsFromKeydown: (now - window.smokeCastInputs[i]) / 1000,
  })));
  assert.equal(d.record.releases.length, 2);
  for (const release of d.record.releases) {
    assert.equal(release.clipTime, 1.25);
    assert.equal(release.authored, 1.25);
    assert.equal(release.sampled, 1.25);
    assert.ok(release.tip.every(Number.isFinite));
  }
  await d.page.close();

  const p = await open('phone', phone);
  const center = selector => p.page.$eval(selector, el => {
    const r = el.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (!r.width || !r.height || !el.contains(document.elementFromPoint(x, y))) throw Error(`Unavailable: ${el.id}`);
    return { x, y, width: r.width };
  });
  assert.ok(await p.page.evaluate(() => matchMedia('(any-pointer: coarse)').matches));
  for (const selector of ['#reset', '#sprint', '#fish-action']) await center(selector);
  const stick = await center('#stick');
  const touch = await p.page.createCDPSession();
  const move = (type, offset) => touch.send('Input.dispatchTouchEvent', {
    type, touchPoints: offset === undefined ? [] : [{ x: stick.x + offset, y: stick.y, id: 1 }],
  });
  await move('touchStart', stick.width * .28 * .63);
  await p.wait('#gait', 'textContent', 'Walk');
  await p.state('touch joystick partial tilt');
  await move('touchMove', stick.width * .28 * 1.02);
  await p.gait('Run', '4.20');
  await p.state('touch joystick full tilt');
  await move('touchEnd');
  await p.gait('Standing', '0.00');
  const tap = async sel => {
    const { x, y } = await center(sel);
    await p.page.touchscreen.tap(x, y);
  };
  await tap('#reset');
  await p.fish('ready');
  await p.state('touch Reset');
  await tap('#fish-action');
  await p.fish('cast');
  await p.gait('Planted', '0.00');
  await p.state('touch Cast');
  await tap('#fish-cancel');
  await p.fish('ready');
  await p.gait('Standing', '0.00');
  await p.wait('#fish-state', 'textContent', 'Cast cancelled');
  await p.state('touch Cancel');

  for (const run of Object.values(report.runs)) assert.deepEqual(run.messages, []);
  report.result = 'pass';
} catch (error) {
  report.result = String(error.stack ?? error);
  throw error;
} finally {
  writeFileSync(new URL('smoke.json', here), JSON.stringify(report, null, 2) + '\n');
  await browser.close();
}
