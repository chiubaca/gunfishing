import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import puppeteer from 'puppeteer-core';

const ip = execFileSync('tailscale', ['ip', '-4'], { encoding: 'utf8' }).trim();
const url = `http://${ip}:${process.argv[2] ?? 5187}/boot-flex-01/`;
const path = name => new URL(name, import.meta.url).pathname;
const fetchAsset = (name, options) => fetch(new URL(name, url), options);
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const archive = JSON.parse(readFileSync(path('replay-check.json'), 'utf8'));
const media = [];
for (const [i, name] of ['rough.webm', 'flex-b.webm'].entries()) {
  const response = await fetchAsset(name);
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('content-type'), 'video/webm');
  const data = Buffer.from(await response.arrayBuffer());
  assert.equal(digest(data), archive.moviesSha256[i]);
  const range = await fetchAsset(name, { headers: { Range: 'bytes=500-799' } });
  assert.equal(range.status, 206);
  assert.equal(range.headers.get('content-range'), `bytes 500-799/${data.length}`);
  assert.ok(Buffer.from(await range.arrayBuffer()).equals(data.subarray(500, 800)));
  media.push({ name, bytes: data.length, sha256: digest(data), range: range.headers.get('content-range') });
}
assert.equal((await fetchAsset('candidate/angler-boot-flex-01.glb')).status, 404);
const sheets = ['gameplay-full-body.jpg', 'walk-run-witnesses.jpg', 'run-and-opening-witnesses.jpg', 'native-rom.jpg'];
for (const sheet of sheets) {
  const response = await fetchAsset(sheet);
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('content-type'), 'image/jpeg');
  assert.equal(digest(Buffer.from(await response.arrayBuffer())), digest(readFileSync(path(`../candidate/${sheet}`))));
}
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME ?? '/usr/bin/google-chrome', args: ['--no-sandbox', '--no-proxy-server'],
});
try {
  const page = await browser.newPage();
  const messages = [];
  page.on('console', m => messages.push(`${m.type()}: ${m.text()}`));
  page.on('pageerror', e => messages.push(e.message));
  page.on('requestfailed', r => {
    if (r.failure()?.errorText !== 'net::ERR_ABORTED') messages.push(`${r.url()} ${r.failure()?.errorText}`);
  });
  page.on('response', r => { if (r.status() >= 400) messages.push(`${r.status()} ${r.url()}`); });
  await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1 });
  assert.equal((await page.goto(url)).status(), 200);
  await page.waitForFunction(() => !document.querySelector('#play').disabled);
  const labels = await page.$$eval('figcaption', nodes => nodes.map(n => n.textContent));
  assert.deepEqual(labels, ['Rough 01 · locked control', 'Boot Flex 01 · Trial B (not promoted)']);
  assert.deepEqual(await page.$$eval('main a', nodes => nodes.map(n => n.getAttribute('href'))), sheets);
  const metadata = await page.$$eval('video', vs => vs.map(v => [v.videoWidth, v.videoHeight, v.duration, v.playbackRate]));
  assert.ok(metadata.every(([w, h, d, rate]) => w === 1440 && h === 900 && Math.abs(d - 20.2) < .001 && rate === 1));
  async function seek(selector, target, frame) {
    await page.$$eval('video', vs => vs.forEach(v => {
      v.removeAttribute('data-frame');
      v.requestVideoFrameCallback((_, f) => { v.dataset.frame = f.mediaTime; });
    }));
    await page.click(selector);
    await page.waitForFunction(t => [...document.querySelectorAll('video')].every(v =>
      v.paused && !v.seeking && Math.abs(v.currentTime - t) < .001 && v.hasAttribute('data-frame')), {}, target);
    const displayed = await page.$$eval('video', vs => vs.map(v => Number(v.dataset.frame)));
    assert.ok(displayed.every(t => Math.abs(t - frame) < .002), JSON.stringify({ target, displayed, frame }));
    return displayed;
  }
  const bookmarks = {};
  for (const t of [5.1, 8.5, 10]) bookmarks[t] = await seek(`[data-time="${t}"]`, t, t);
  for (const tick of [316, 318, 606, 608, 628, 686, 732])
    bookmarks[`t${tick}`] = await seek(`[data-tick="${tick}"]`, tick / 60 + .008, tick / 60);
  await seek('[data-tick="316"]', 316 / 60 + .008, 316 / 60);
  await page.screenshot({ path: path('viewer-desktop.jpg'), type: 'jpeg', quality: 92 });

  // Instrument the actual presented frames while both run continuously from zero.
  await page.evaluate(() => {
    const seek = document.querySelector('#seek');
    seek.value = 0;
    seek.dispatchEvent(new Event('change'));
  });
  await page.waitForFunction(() => !document.querySelector('#play').disabled &&
    [...document.querySelectorAll('video')].every(v => !v.seeking && v.currentTime === 0));
  await page.evaluate(() => {
    const vs = [...document.querySelectorAll('video')];
    const presented = [new Set(), new Set()];
    const now = [null, null];
    const stats = window.reviewStats = { count: [0, 0], maxFrameDelta: 0, maxClockDelta: 0, correctiveSeeks: 0, rates: [] };
    stats.qualityStart = vs.map(v => {
      const q = v.getVideoPlaybackQuality();
      return [q.totalVideoFrames, q.droppedVideoFrames];
    });
    vs[1].addEventListener('seeking', () => { stats.correctiveSeeks++; });
    vs.forEach((v, i) => {
      const record = (_, f) => {
        presented[i].add(f.mediaTime);
        now[i] = f.mediaTime;
        stats.count[i] = presented[i].size;
        if (now.every(t => t !== null)) stats.maxFrameDelta = Math.max(stats.maxFrameDelta, Math.abs(now[0] - now[1]));
        stats.maxClockDelta = Math.max(stats.maxClockDelta, Math.abs(vs[0].currentTime - vs[1].currentTime));
        if (!stats.rates.includes(v.playbackRate)) stats.rates.push(v.playbackRate);
        v.requestVideoFrameCallback(record);
      };
      v.requestVideoFrameCallback(record);
    });
  });
  const before = Date.now();
  await page.click('#play');
  await page.waitForFunction(() => [...document.querySelectorAll('video')].every(v => v.paused && v.currentTime >= 20.16));
  const playback = await page.evaluate(() => ({
    ...window.reviewStats,
    qualityEnd: [...document.querySelectorAll('video')].map(v => {
      const q = v.getVideoPlaybackQuality();
      return [q.totalVideoFrames, q.droppedVideoFrames];
    }),
  }));
  playback.wallSeconds = (Date.now() - before) / 1000;
  console.log('Continuous 1× playback:', playback);
  assert.deepEqual(playback.rates, [1]);
  assert.ok(playback.wallSeconds >= 19.9 && playback.wallSeconds <= 22);
  // Frame callbacks can skip compositor ticks on a busy headless host; measure
  // the playback clocks separately from callback coverage and record both.
  assert.ok(playback.count.every(n => n > 400));
  assert.ok(playback.maxClockDelta < .09, JSON.stringify(playback));

  await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true, deviceScaleFactor: 1 });
  await page.reload();
  await page.waitForFunction(() => !document.querySelector('#play').disabled);
  await seek('[data-time="8.5"]', 8.5, 8.5);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth === 390 &&
    document.querySelector('#flex').getBoundingClientRect().top > document.querySelector('#rough').getBoundingClientRect().bottom));
  await page.screenshot({ path: path('viewer-mobile.jpg'), type: 'jpeg', quality: 92 });
  assert.deepEqual(messages, []);
  const result = { url, browser: await browser.version(), labels, metadata, media, sheets, bookmarks, playback, messages, viewports: [[1440, 900], [390, 844]] };
  writeFileSync(path('viewer-check.json'), JSON.stringify(result, null, 2) + '\n');
  console.log(result);
} finally {
  await browser.close();
}
