// Play the two finished direct files in Chrome's native media document.
// This is independent of the game capture, and does not build a viewer.
import assert from 'node:assert/strict';
import { readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import puppeteer from 'puppeteer-core';

const dir = new URL('./gameplay/', import.meta.url);
const { runs, result, fittedArchive } = JSON.parse(await readFile(new URL('replay.json', dir)));
assert.equal(result, 'pass');
const browser = await puppeteer.launch({
  executablePath: process.env.CHROME ?? '/usr/bin/google-chrome',
  args: ['--no-sandbox', '--no-proxy-server', '--autoplay-policy=no-user-gesture-required'],
});
const report = { browser: await browser.version(), media: {} };
try {
  for (const label of ['coloured', 'fitted']) {
    const media = label === 'fitted' ? fittedArchive.media : runs.coloured.media;
    const file = new URL(media.clip, dir);
    assert.equal(createHash('sha256').update(await readFile(file)).digest('hex'), media.sha256);
    const page = await browser.newPage();
    const errors = [];
    page.on('console', m => {
      if (['warning', 'error'].includes(m.type())) errors.push(`${m.type()}: ${m.text()}`);
    });
    page.on('pageerror', e => errors.push(e.message));
    await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1 });
    const url = process.env.PREVIEW_ORIGIN
      ? new URL(`/gameplay/${media.clip}`, process.env.PREVIEW_ORIGIN).href
      : file.href;
    await page.goto(url);
    await page.waitForFunction(() => document.querySelector('video')?.readyState >= 2);
    const playback = await page.evaluate(async () => {
      const video = document.querySelector('video');
      video.pause();
      if (video.currentTime > 0) {
        const sought = new Promise(done => video.addEventListener('seeked', done, { once: true }));
        video.currentTime = 0;
        await sought;
      }
      const ended = new Promise((done, reject) => {
        const timeout = setTimeout(() => reject(Error('Media did not end')), 10000);
        video.addEventListener('ended', () => { clearTimeout(timeout); done(); }, { once: true });
        video.addEventListener('error', () => reject(Error(video.error?.message)), { once: true });
      });
      const start = performance.now();
      const before = video.getVideoPlaybackQuality();
      await Promise.all([video.play(), ended]);
      const after = video.getVideoPlaybackQuality();
      return {
        wallMs: performance.now() - start, duration: video.duration, position: video.currentTime,
        rate: video.playbackRate, dimensions: [video.videoWidth, video.videoHeight], ended: video.ended,
        presentedFrames: after.totalVideoFrames - before.totalVideoFrames,
        droppedFrames: after.droppedVideoFrames - before.droppedVideoFrames,
      };
    });
    report.media[label] = { file: media.clip, url, sha256: media.sha256, ...playback, errors };
    assert.deepEqual(errors, []);
    assert.deepEqual(playback.dimensions, [1440, 900]);
    assert.equal(playback.duration, media.durationSeconds);
    assert(playback.ended && playback.position === playback.duration && playback.rate === 1);
    assert(Math.abs(playback.wallMs - playback.duration * 1000) < 400, 'Playback wall time not 1×');
    await page.close();
  }
  report.result = 'pass';
} catch (error) {
  report.result = 'failed';
  report.error = String(error.stack ?? error);
  throw error;
} finally {
  await writeFile(new URL('playback.json', dir), JSON.stringify(report, null, 2) + '\n');
  await browser.close();
}
