// Run diagnostic-only views against the frozen bytes. The harness module is
// extended in this private page, not edited or used for the evidence movies.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';
import { createServer } from 'vite';

const here = dirname(fileURLToPath(import.meta.url)), root = resolve(here, '../../../../../../');
const engine = resolve(here, '../engine'), entry = relative(root, resolve(engine, 'index.html'));
const [scratch, plan] = process.argv.slice(2);
const manifest = JSON.parse(readFileSync(plan));
const paths = {
  solo: '/assets/props/minnow-rod/export/runtime-v1/minnow-rod.glb',
  equipped: '/assets/characters/angler-minnow-fishing/export/runtime-v1/angler-minnow-fishing.glb',
};
const sha = b => createHash('sha256').update(b).digest('hex');
for (const model of Object.keys(paths)) assert.equal(sha(readFileSync(root + paths[model])), manifest.sha256[model]);
mkdirSync(scratch);
const report = { warnings: [], failures: [], frames: [], masks: [], metadata: {} };
const extension = `
window.inspectEngine = ({mask, culling, ...args}) => {
  const names = state.gltf.parser.json.nodes;
  const byId = new Map([...state.nodes].map(([i,o])=>[o,names[i].name]));
  const name = o => byId.get(o) ?? byId.get(o.parent) ?? o.name;
  if (culling) {
    const base = capture(args);
    const records = state.meshes.map(({object})=>[object,object.frustumCulled,object.boundingSphere?.clone()]);
    try {
      for (const [o] of records) if (o.isSkinnedMesh) o.frustumCulled = false;
      const noSkinCull = capture(args);
      for (const [o] of records) o.frustumCulled = false;
      const noCull = capture(args);
      for (const [o, v] of records) {
        o.frustumCulled = v;
        if (o.isSkinnedMesh) o.computeBoundingSphere();
      }
      const updatedSkinBounds = capture(args);
      return {base, noSkinCull, noCull, updatedSkinBounds};
    } finally {
      for (const [o,v,sphere] of records) {
        o.frustumCulled = v;
        if (o.isSkinnedMesh) o.boundingSphere = sphere ?? null;
      }
    }
  }
  if (mask) {
    const records = state.meshes.map(({object})=>[object,object.visible]);
    try {
      for (const [o] of records) o.visible = mask.some(p => name(o).startsWith(p));
      return capture(args);
    } finally {
      for (const [o,v] of records) o.visible = v;
    }
  }
  seek(args.clip,args.seconds);
  const selected = new Set([
    'Blank | bowed taper.001', 'Line | spool to tip guide.001', 'Single winding knob.001',
    'Digit 0 • tip.001', 'Digit 1 • tip.001', 'Digit 2 • tip.001', 'Digit 3 • tip.001',
    'Thumb • exposed tip.001', 'Hood • rolled throat 1', 'Sleeve • folded cotton.001',
  ]);
  const verts = {};
  const info = { total: 0, skinned: 0, morphPositions: 0, morphNormals: 0, invalid: 0, zeroArea: 0, minBaseNormal: Infinity, maxBaseNormal: 0 };
  const tmp = new T.Vector3();
  for (const {object:o} of state.meshes) {
    const n = name(o), geom = o.geometry, {position,normal} = geom.attributes;
    const p = [], idx = geom.index ? [...geom.index.array] : [...Array(position.count).keys()];
    if (Math.max(...o.matrixWorld.elements.slice(0,12).map(Math.abs)) < 1e-8) continue; // intentional gate
    info.total++;
    if (o.isSkinnedMesh) {
      info.skinned++;
      o.skeleton.update();
    }
    info.morphPositions += Boolean(geom.morphAttributes.position?.length);
    info.morphNormals += Boolean(geom.morphAttributes.normal?.length);
    for (let i=0;i<position.count;i++) {
      o.getVertexPosition(i,tmp).applyMatrix4(o.matrixWorld);
      p.push(tmp.toArray());
      if (!tmp.toArray().every(Number.isFinite)) info.invalid++;
      if (normal) {
        const len = tmp.fromBufferAttribute(normal,i).length();
        if (!Number.isFinite(len)) info.invalid++;
        info.minBaseNormal = Math.min(info.minBaseNormal,len);
        info.maxBaseNormal = Math.max(info.maxBaseNormal,len);
      }
    }
    const a = new T.Vector3(), b = new T.Vector3();
    for (let i=0;i<idx.length;i+=3) {
      a.fromArray(p[idx[i+1]]).sub(tmp.fromArray(p[idx[i]]));
      b.fromArray(p[idx[i+2]]).sub(tmp);
      if (a.cross(b).lengthSq()<1e-22) info.zeroArea++;
    }
    if (selected.has(n)) verts[n] = { vertices:p, triangles:idx };
  }
  return {info,verts};
};
`;
const server = await createServer({ root, configFile: false, publicDir: false, server: { host: '127.0.0.1', port: 0 } });
let browser;
try {
  await server.listen();
  const origin = `http://127.0.0.1:${server.httpServer.address().port}`;
  browser = await puppeteer.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', headless: true,
    args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'] });
  for (const model of Object.keys(paths)) {
    const page = await browser.newPage();
    page.on('console', m => {
      if (m.type() === 'warning') report.warnings.push(m.text());
      if (['error', 'assert'].includes(m.type())) report.failures.push(m.text());
    });
    page.on('pageerror', e => report.failures.push(String(e)));
    await page.setRequestInterception(true);
    await page.setCacheEnabled(false);
    page.on('request', async request => {
      const url = new URL(request.url());
      if (url.origin === origin && url.pathname.endsWith('/engine/harness.js')) {
        const res = await fetch(url);
        return request.respond({ status: res.status, contentType: 'text/javascript', body: (await res.text()) + extension });
      }
      if (url.origin === origin || ['data:', 'blob:'].includes(url.protocol)) return request.continue();
      return request.abort();
    });
    await page.goto(`${origin}/${entry}`);
    await page.waitForFunction(() => window.inspectEngine);
    const [meta, response] = await Promise.all([
      page.evaluate((url, model) => harness.load(url, { model }), paths[model], model),
      page.waitForResponse(`${origin}${paths[model]}`),
    ]);
    assert.equal(sha(await response.buffer()), manifest.sha256[model]);
    report.metadata[model] = { three: meta.three, console: meta.warnings, meshCount: meta.meshes.length,
      rodTriangles: meta.meshes.filter(m => m.rod).reduce((n,m) => n+m.triangles,0) };
    const masks = model === 'solo' ? [
      { key:'profile-filament', view:'profile', mask:['Line |'] },
      { key:'profile-guides', view:'profile', mask:['Guide '] },
    ] : [30,31,42].flatMap(f => [
      { key:`cast-${f}-feed`, view:'gameplay', clip:'Cast', seconds:(f-1)/24, mask:['Line | spool'] },
      { key:`cast-${f}-hang`, view:'gameplay', clip:'Cast', seconds:(f-1)/24, mask:['Line | static drop','Lure |'] },
    ]);
    for (const {key,...args} of masks) {
      const {png,...result} = await page.evaluate(args => inspectEngine(args), { ...args, mode:'toon' });
      report.masks.push({key,...result});
      // The empty isolated hang mask at/after handoff is intentional.
      if (result.errors.filter(e => !e.includes('Blank render')).length) report.failures.push(...result.errors);
      writeFileSync(resolve(scratch,key+'.png'), Buffer.from(png,'base64'));
    }
    if (model === 'equipped') {
      report.culling = [];
      // Reproduce the order of the normal capture so the cached first-pose
      // skinned/morph bounding spheres start at the same clip and camera.
      for (const s of manifest.stills) {
        if (['three-quarter','reel-detail','lure','profile','top','reel-end'].includes(s.view)) continue;
        if (s.name === 'pull-270') break;
        const start = {Cast:1,Reel:81,Pull:245}[s.clip];
        await page.evaluate(args => harness.capture(args), {view:s.view,clip:s.clip,
          seconds:(s.frame-start)/24,mode:'portable',png:false});
      }
      for (const [clip, start, view, f] of [
        ...[255,270,287,302.33203125].map(f => ['Pull',245,'transfer',f]),
        ...[255,270,287,303].map(f => ['Pull',245,'gameplay',f]),
        ...[30,31,42].map(f => ['Cast',1,'gameplay',f]),
        ...[81,90,116,117].map(f => ['Reel',81,'reverse-grip',f]),
      ]) {
        const compare = await page.evaluate(args=>inspectEngine(args), {clip,seconds:(f-start)/24,
          view,mode:'toon',culling:true});
        for (const [variant,{png,...meta}] of Object.entries(compare)) {
          const key = `cull-${view}-${f}-${variant}`;
          report.culling.push({key,...meta});
          writeFileSync(resolve(scratch,key+'.png'),Buffer.from(png,'base64'));
        }
      }
      for (const [clip, start, frames] of [
        ['Cast', 1, [30, 30.999, 31, 31.001, 42]],
        ['Reel', 81, [81, 99, 116, 117, 81]],
        ['Pull', 245, [255, 270, 287, 299.53515625, 300.94921875, 300.95703125, 302.32421875, 302.33203125, 303]],
      ]) for (const frame of frames) {
        const data = await page.evaluate(args => inspectEngine(args), { clip, seconds:(frame-start)/24 });
        report.frames.push({clip,frame,...data.info});
        if (data.info.invalid) report.failures.push(`${clip} f${frame}: invalid vertices/normals`);
        writeFileSync(resolve(scratch,`${clip}-${frame}.json`),JSON.stringify(data.verts));
      }
    }
    await page.close();
  }
} catch(error) {
  report.failures.push(String(error.stack ?? error));
} finally {
  await browser?.close();
  await server.close();
  writeFileSync(resolve(scratch,'probe.json'),JSON.stringify(report,null,2)+'\n');
  console.log(JSON.stringify({frames:report.frames.length,masks:report.masks.length,failures:report.failures,warnings:report.warnings}));
  if (report.failures.length) process.exitCode=1;
}
