import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';
import { createServer } from 'vite';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../../../../../../');
const engine = resolve(here, '../engine');
const [destination] = process.argv.slice(2);
assert(destination && relative(root, resolve(destination)).startsWith('../'), 'Supply a new private scratch directory');
const out = resolve(destination);
const inputs = {
  solo: ['/assets/props/minnow-rod/export/runtime-v1/minnow-rod.glb',
    'd6621840a6cf4a58dbc90b44d7092a7769d391ac6a2c991e708b0f9aab11049e'],
  equipped: ['/assets/characters/angler-minnow-fishing/export/runtime-v1/angler-minnow-fishing.glb',
    '3414e2d1a6609267c8d3f360391fb05d594f5c1f5b1e787f6f6d957d2d9cc0db'],
  source: ['/assets/props/minnow-rod/source/styled-v1/minnow-styled-v1.blend',
    '6da13c1cf60c28376510a844a83730c082b86d24bb0802609c4c6c9a1e31aa72'],
};
const sha = b => createHash('sha256').update(b).digest('hex');
for (const [file,pin] of Object.values(inputs)) assert.equal(sha(readFileSync(root+file)),pin,file);
mkdirSync(out);
const viewport = { width:1440, height:900, deviceScaleFactor:1 };
const report = { inputs, viewport, frames: [], console: [], failures: [], perf: null };
const server = await createServer({ root, configFile:false, publicDir:false, server:{host:'127.0.0.1',port:0} });
const adapter = readFileSync(resolve(here,'adapter.js'),'utf8');
let browser;
try {
  await server.listen();
  const origin = `http://127.0.0.1:${server.httpServer.address().port}`;
  browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless:true,
    args:['--enable-unsafe-swiftshader','--use-angle=swiftshader'] });
  report.browser = await browser.version();
  async function open(model) {
    const page = await browser.newPage();
    await page.setViewport(viewport);
    await page.setCacheEnabled(false);
    page.on('pageerror', e=>report.failures.push(String(e)));
    page.on('console', msg=>{
      if (['warning','error','assert'].includes(msg.type())) report.console.push(`${msg.type()}: ${msg.text()}`);
    });
    await page.setRequestInterception(true);
    page.on('request', async req=>{
      const url = new URL(req.url());
      if (url.origin===origin && url.pathname.endsWith('/engine/harness.js')) {
        const r = await fetch(url);
        return req.respond({status:r.status,contentType:'text/javascript',body:(await r.text())+'\n'+adapter});
      }
      if (url.origin===origin || ['blob:','data:'].includes(url.protocol)) return req.continue();
      return req.abort();
    });
    await page.goto(`${origin}/${relative(root,resolve(engine,'index.html'))}`);
    await page.waitForFunction(()=>window.boundsRegression);
    const [url,pin] = inputs[model];
    const waiting = page.waitForResponse(`${origin}${url}`);
    const [meta,response] = await Promise.all([
      page.evaluate((url,model)=>harness.load(url,{model}),url,model),waiting,
    ]);
    assert.equal(response.status(),200);
    assert.equal(sha(await response.buffer()),pin);
    assert.equal(meta.three,'164');
    assert.deepEqual(meta.warnings,[]);
    return {page,meta};
  }
  const solo = await open('solo');
  report.standalone = { meshes: solo.meta.meshes.length, skinned: solo.meta.meshes.filter(m=>m.skinned).length };
  assert.equal(report.standalone.skinned,0);
  await solo.page.close(); // The integration helper is only for the equipped character.

  async function compare(page, group, clip, frame, view, { baseline=false,screenshot=false,mode='toon' }={}) {
    const start = { Cast:1, Reel:81, Pull:245 }[clip];
    let row;
    try {
      row = await page.evaluate(args=>boundsRegression.run(args),
        { clip, seconds:(frame-start)/24, view, mode, baseline, screenshot });
    } catch (error) {
      throw new Error(`${group} ${clip} f${frame} ${view}: ${error.message}`);
    }
    for (const variant of ['before','after','reference']) if (row[variant]) {
      if (row[variant].png) writeFileSync(resolve(out, `${group}-${frame}-${variant}.png`),Buffer.from(row[variant].png,'base64'));
      delete row[variant].png;
    }
    report.frames.push({group,clip,frame,view,mode,...row});
    // A 1–2 code value variation on a subpixel edge is not a missing surface.
    // Fail on any material channel error or changed foreground support.
    if (row.afterDiff.overTwo || row.afterDiff.zeroAlphaMismatch || row.afterDiff.pixels > 4) {
      report.failures.push(`${group} ${clip} f${frame} ${view}: ${JSON.stringify(row.afterDiff)}`);
    }
  }

  const first = await open('equipped');
  report.gpu = first.meta.gl;
  assert.equal(await first.page.evaluate(()=>boundsRegression.init()),128);
  const c = (...args)=>compare(first.page,...args);
  await c('warm','Cast',1,'gameplay',{baseline:true});
  await c('warm','Reel',81,'reverse-grip',{baseline:true});
  for(let f=245; f<=303; f++) {
    await c('forward','Pull',f,'transfer',{
      baseline:[255,270,287].includes(f),screenshot:f===270,
    });
    await c('forward','Pull',f,'gameplay');
  }
  // Measure update cost without a renderer or readback.
  const ms = (await first.page.evaluate(()=>boundsRegression.benchmark(240))).sort((a,b)=>a-b);
  const pct = p=>ms[Math.ceil(p*ms.length)-1];
  report.perf = {samples:ms.length,medianMs:pct(.5),p95Ms:pct(.95),maxMs:pct(1),minMs:ms[0],sortedMs:ms};
  await first.page.close();

  const direct = await open('equipped');
  assert.equal(await direct.page.evaluate(()=>boundsRegression.init()),128);
  const d = (...args)=>compare(direct.page,...args);
  await d('direct','Pull',270,'transfer'); // First draw in a fresh page; no priming pose.
  for (const [clip,f,view] of [
    ['Pull',303,'gameplay'],['Pull',287,'transfer'],['Cast',31,'gameplay'],['Pull',255,'transfer'],
    ['Reel',117,'reverse-grip'],['Pull',270,'transfer'],['Cast',30,'gameplay'],
    ['Pull',245,'transfer'],['Pull',300.95703125,'transfer'],['Pull',302.33203125,'transfer'],
  ]) await d('jumps',clip,f,view,{mode:'portable'});
  for (const [i,f] of [255,270,287,303].entries()) {
    await direct.page.evaluate(options=>boundsRegression.place(options), {
      position:[.5 - .25*i, .17, -.21], rotation:[.07, .1 + i*.14, -.055],
      // Large shear in the camera anchor can slew the authored orthographic
      // close-up away from the subject. Keep a visible test case at both poses.
      scale:i===1 ? [1.2,.92,.84] : i===3 ? [1.015,.99,.995] : [1,1,1],
    });
    for (const view of ['transfer','gameplay']) await d('moving-root','Pull',f,view);
  }
  await direct.page.close();
} catch(e) {
  report.failures.push(String(e.stack ?? e));
} finally {
  await browser?.close();
  await server.close();
  if (report.console.length) report.failures.push('Unexpected browser console warning/error');
  writeFileSync(resolve(out,'browser-results.json'),JSON.stringify(report,null,2)+'\n');
  console.log(JSON.stringify({browser:report.browser, compared:report.frames.length, performance:report.perf &&
    {medianMs:report.perf.medianMs,p95Ms:report.perf.p95Ms,maxMs:report.perf.maxMs},
    failures:report.failures,console:report.console}));
  if (report.failures.length) process.exitCode=1;
}
