import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import puppeteer from 'puppeteer-core';

const [base, dir] = process.argv.slice(2);
const evidence = resolve(dir);
const report = JSON.parse(readFileSync(join(evidence, 'validation.json')));
assert.equal(new URL(base).pathname, '/boot-flex-02/');
const digest = b => createHash('sha256').update(b).digest('hex');
const urls = [['b.webm', null], ['candidate.webm', 'candidate/candidate.webm'],
  ['run.webm', 'native/run.webm'], ['sprint.webm', 'native/sprint.webm'],
  ['riverside-run.png', 'riverside-run.png'], ['riverside-sprint.png', 'riverside-sprint.png'],
  ['riverside-cast.png', 'riverside-cast.png'],
  ['native-sprint-filmstrip.jpg', 'native-sprint-filmstrip.jpg'], ['native-run-filmstrip.jpg', 'native-run-filmstrip.jpg'],
  ['sprint-f4-3q.png', 'native/sprint-f4-3q.png'], ['sprint-f10-3q.png', 'native/sprint-f10-3q.png']];
const http = {};
for (const [route, path] of urls) {
  const r = await fetch(new URL(route, base));
  assert.equal(r.status, 200, route);
  const bytes = Buffer.from(await r.arrayBuffer());
  const sha256 = digest(bytes);
  assert.equal(sha256, path ? digest(readFileSync(join(evidence,path))) : report.movieSHA, route);
  const part = await fetch(new URL(route,base), { headers: { Range: 'bytes=4-67' } });
  assert.equal(part.status, 206);
  assert.equal(part.headers.get('content-range'), `bytes 4-67/${bytes.length}`);
  assert.ok(Buffer.from(await part.arrayBuffer()).equals(bytes.subarray(4, 68)));
  http[route] = { bytes: bytes.length, sha256, range: '206 bytes 4-67' };
}
const missing = await fetch(new URL('../../package.json', base));
assert.equal(missing.status, 404);

const tmp = mkdtempSync('/tmp/opencode/boot-flex-02-viewer-');
let browser;
try {
  browser = await puppeteer.launch({
    executablePath: process.env.CHROME ?? '/usr/bin/google-chrome', userDataDir: tmp,
    args: ['--no-sandbox', '--autoplay-policy=no-user-gesture-required'],
  });
  const page = await browser.newPage();
  const messages = [];
  page.on('console', msg => messages.push(`${msg.type()}: ${msg.text()}`));
  page.on('pageerror', err => messages.push(err.message));
  page.on('requestfailed', req => messages.push(`${req.url()}: ${req.failure()?.errorText}`));
  page.on('response', res => { if (res.status() >= 400) messages.push(`${res.status()} ${res.url()}`); });
  await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1 });
  assert.equal((await page.goto(base)).status(), 200);
  await page.waitForFunction(() => !document.querySelector('#play').disabled);
  await page.evaluate(() => {
    const videos = [...document.querySelectorAll('video')];
    window.videoAudit = videos.map(video => {
      const state = { frame: -1, n: 0, seeks: 0 };
      function frame(_, m) {
        state.frame = m.mediaTime;
        state.n++;
        video.requestVideoFrameCallback(frame);
      }
      video.requestVideoFrameCallback(frame);
      video.addEventListener('seeking', () => { state.seeks++; });
      return state;
    });
  });
  for (const tick of [316,608,676,748,1012,1168]) {
    const t = tick / 60;
    await page.click(`[data-tick="${tick}"]`);
    await page.waitForFunction(t => window.videoAudit.slice(0,2).every(row => Math.abs(row.frame-t) < .002), {}, t);
  }
  await page.click('[data-tick="316"]');
  await page.waitForFunction(() => !document.querySelector('#play').disabled);
  await page.screenshot({ path: join(evidence, 'viewer-desktop.jpg'), type:'jpeg', quality:90 });
  // Restart both at exactly zero without needing a review-only reset button.
  await page.evaluate(() => { document.querySelectorAll('.pair video').forEach(v => { v.currentTime = 0; }); });
  await page.waitForFunction(() => window.videoAudit.slice(0,2).every(row => Math.abs(row.frame) < .002));
  const flight = page.evaluate(async () => {
    const [b,c] = document.querySelectorAll('.pair video');
    const start = performance.now();
    let maxClock = 0, maxFrames = 0;
    const seeks = window.videoAudit.slice(0,2).map(row=>row.seeks);
    return new Promise(resolve => {
      function check() {
        maxClock = Math.max(maxClock, Math.abs(b.currentTime-c.currentTime));
        maxFrames = Math.max(maxFrames, Math.abs(window.videoAudit[0].frame-window.videoAudit[1].frame));
        if (b.currentTime > 20.15 && b.paused || performance.now()-start > 23500) {
          resolve({ time: [b.currentTime,c.currentTime], rates: [b.playbackRate,c.playbackRate],
            sizes: [b,c].map(v=>[v.videoWidth,v.videoHeight,v.duration]),
            elapsed: (performance.now()-start)/1000, maxClock, maxFrames,
            resyncs: window.videoAudit.slice(0,2).map((row,i)=>row.seeks-seeks[i]) });
        } else requestAnimationFrame(check);
      }
      requestAnimationFrame(check);
    });
  });
  await page.click('#play');
  const sync = await flight;
  assert.ok(sync.time.every(t => t > 20.1), JSON.stringify(sync));
  assert.deepEqual(sync.rates, [1,1]);
  assert.ok(sync.elapsed > 20 && sync.elapsed < 23.5 && sync.maxClock < .1, JSON.stringify(sync));
  const native = {};
  for (const [clip, i, frames] of [['sprint',2,[4,10]], ['run',3,[3,11]]]) {
    native[clip] = { bookmarks: [] };
    for (const f of frames) {
      const selector = `.native[aria-labelledby="${clip}"] [data-native-frame="${f}"]`;
      await page.click(selector);
      const target = (f-1)/24;
      await page.waitForFunction((i,t) => Math.abs(window.videoAudit[i].frame-t)<.002, {}, i, target);
      native[clip].bookmarks.push(await page.evaluate(i => window.videoAudit[i].frame, i));
      if (clip === 'sprint') {
        await page.evaluate(() => document.querySelector('#sprint').scrollIntoView());
        await page.screenshot({ path:join(evidence, `viewer-sprint-f${f}.jpg`), type:'jpeg', quality:90 });
      }
    }
    await page.evaluate(i => { document.querySelectorAll('video')[i].currentTime = 0; }, i);
    await page.waitForFunction(i => Math.abs(window.videoAudit[i].frame) < .002, {}, i);
    const play = page.evaluate(i => {
      const video = document.querySelectorAll('video')[i];
      const start = performance.now();
      const n = window.videoAudit[i].n;
      return new Promise(resolve => video.addEventListener('ended', () => resolve({
        rate: video.playbackRate, seconds: video.duration,
        elapsed: (performance.now() - start)/1000, frameCallbacks: window.videoAudit[i].n-n,
      }), { once:true }));
    }, i);
    await page.click(`.native[aria-labelledby="${clip}"] .native-play`);
    let timer;
    try {
      native[clip].play = await Promise.race([play, new Promise((_, reject) => {
        timer = setTimeout(() => reject(Error(`${clip} playback did not end`)), 10000);
      })]);
    } finally { clearTimeout(timer); }
    const motion = native[clip].play;
    assert.equal(motion.rate, 1);
    assert.ok(Math.abs(motion.seconds - (clip === 'sprint' ? 2 : 128/48)) < .002, JSON.stringify(motion));
    assert.ok(motion.frameCallbacks > 20 && Math.abs(motion.elapsed-motion.seconds) < 1, JSON.stringify(motion));
  }
  await page.setViewport({ width:390, height:844, deviceScaleFactor:1, isMobile:true, hasTouch:true });
  await page.waitForFunction(() => !document.querySelector('#play').disabled);
  await page.evaluate(() => scrollTo(0,0));
  const mobile = await page.evaluate(() => {
    const [a,b] = document.querySelectorAll('.pair video');
    const native = [...document.querySelectorAll('.native video')];
    return { stacked: b.getBoundingClientRect().top > a.getBoundingClientRect().bottom,
      noOverflow: document.documentElement.scrollWidth === innerWidth,
      noNativeOverlay: native.every(v => v.nextElementSibling.getBoundingClientRect().top >= v.getBoundingClientRect().bottom) };
  });
  assert.ok(Object.values(mobile).every(Boolean));
  await page.screenshot({ path: join(evidence,'viewer-mobile.jpg'), type:'jpeg', quality:90 });
  assert.deepEqual(messages, []);
  writeFileSync(join(evidence, 'viewer-check.json'), JSON.stringify({ base, browser: await browser.version(), http, sync, native, mobile, messages }, null, 2)+'\n');
} finally {
  await browser?.close();
  rmSync(tmp, { recursive: true, force:true });
}
