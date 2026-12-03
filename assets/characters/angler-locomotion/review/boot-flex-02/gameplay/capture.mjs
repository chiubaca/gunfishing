// Run from any directory. No candidate is opened without an explicit lock.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { captureNative } from './native-capture.mjs';

const here = fileURLToPath(new URL('.', import.meta.url));
const project = resolve(here, '../../../../../..');
process.chdir(project);
const read = path => readFileSync(path);
const json = path => JSON.parse(read(path));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const url = path => '/' + relative(project, path);
const B = resolve(here, '../../boot-flex-01/candidate');
const BAsset = join(B, 'angler-boot-flex-01.glb');
const BMovie = join(B, 'live-flex/candidate.webm');
const CAsset = resolve(here, '../candidate/angler-boot-flex-02.glb');
const bSHA = 'b1dc92e7c517ab7912ff7b82d030b15e490790a9ea1e1722933dd98d7703bbf1';
const movieSHA = '2d61c1c735749c39b3854f1006edaa6e5a174330a4dcc6bda923f884f0518da6';
const [flag, lock, ...extra] = process.argv.slice(2);
const dry = flag === '--dry-b' && lock === undefined;
assert.ok(dry || (flag === '--sha256' && /^[0-9a-f]{64}$/.test(lock ?? '') && lock !== bSHA && !extra.length),
  'Use --dry-b or --sha256 <coordinator-verified Boot Flex 02 GLB SHA-256>');
const files = dry ? [BAsset] : [BAsset, CAsset];
const bytes = files.map((path, i) => {
  const blob = read(path);
  assert.equal(sha(blob), [bSHA, lock][i], path);
  return blob;
});
assert.equal(sha(read(BMovie)), movieSHA, BMovie);

const archive = json(join(B, 'live-flex/candidate-run.json'));
const study = json(join(B, 'replay-parity.json'));
const archivedRows = read(resolve(here, '../../rough-01/gameplay/candidate-samples.jsonl'));
assert.equal(sha(archivedRows), study.sample_rows_sha256);
assert.equal(archive.hashes[url(BAsset)], bSHA);
const sources = Object.fromEntries(Object.entries(archive.hashes).filter(([p]) => p !== url(BAsset)));
for (const [path, hash] of Object.entries(sources)) assert.equal(sha(read('.' + path)), hash, path);
const lib = 'demos/angler-locomotion/review/rough-01/';
const replay = read(lib + 'replay.mjs');
assert.equal(sha(replay), 'e4bd46189faaf11e4e033ea5fd05a2541c91bc6478e8b4971755219851d8b0cc');
assert.equal(sha(read(lib + 'probes.js')), 'b64eac4215a7be6139c3a45de40c6f723eb7e6dd9a17e29aa8b575a1232c038d');
const keys = archive.inputs.flatMap(([tick, events]) => events.split(' ').map(e =>
  [tick, e.slice(1).replace(/^Space$/, ' '), e[0] === '+' ? 'keydown' : 'keyup']));
const schedule = ({ inputs, switches, camera, viewport, videoRate, tickRate, frames }) =>
  ({ inputs, switches, camera, viewport, videoRate, tickRate, frames });
const selected = [316, 519, 606, 608, 628, 676, 686, 746, 747, 748, 758, 938, 1011, 1094, 1167];
const rowList = raw => raw.toString().trimEnd().split('\n').map(JSON.parse);
const stripBootClearance = ({ near, ...row }) => near ? { ...row, handWaist: near.handWaist } : row;
const oldRows = rowList(archivedRows);

function glbAtlas(buf) {
  const end = 20 + buf.readUInt32LE(12);
  const doc = JSON.parse(buf.subarray(20, end));
  const images = doc.images.map(image => {
    const v = doc.bufferViews[image.bufferView];
    assert.equal(v.buffer, 0);
    const start = end + 8 + (v.byteOffset ?? 0);
    return sha(buf.subarray(start, start + v.byteLength));
  });
  return { images, materials: doc.materials, textures: doc.textures, samplers: doc.samplers };
}
const atlas = glbAtlas(bytes[0]);
for (const buf of bytes.slice(1)) assert.deepEqual(glbAtlas(buf), atlas);

function trustedTrace() {
  window.__reviewKeys = [];
  for (const type of ['keydown', 'keyup']) addEventListener(type, event => {
    if (event.isTrusted && window.__replay)
      window.__reviewKeys.push([window.__replay.read(false).tick, event.key, type]);
  }, true);
}

async function riverside(i, scratch, out) {
  mkdirSync(out);
  const captureMovie = i === 1;
  let js = replay.toString();
  function patch(a, b) {
    assert.equal(js.split(a).length, 2, `Replay anchor changed: ${a}`);
    js = js.replace(a, () => b);
  }
  patch("const variant = process.argv[2] ?? 'baseline';", "const variant = 'candidate';");
  patch("const asset = candidate ? `${review}/candidate/angler-locomotion-rough.glb` : accepted;",
    `const asset = ${JSON.stringify(url(files[i]))};`);
  patch("const out = resolve(`.${review}/gameplay`);", `const out = ${JSON.stringify(out)};`);
  patch("    draw,\n  };", `    matrices() {
      const drawn = fishing.review().state === 'idle' ? model : fishing.review().model;
      const bones = {};
      drawn.traverse(o => { if (o.isBone) bones[o.name] = o.matrixWorld.toArray(); });
      return { root: motionRoot.matrixWorld.toArray(), bones,
        camera: [...camera.matrixWorld.toArray(), ...camera.projectionMatrix.toArray()] };
    },
    draw,
  };`);
  // Cache/profile and interception are isolated. The exact checked bytes are served.
  patch("createServer({ plugins: [hooks],", `createServer({ cacheDir: ${JSON.stringify(join(scratch, 'vite'))},
    plugins: [hooks, { name: 'locked-glb', configureServer(server) {
      const blob = readFileSync(${JSON.stringify(join(scratch, 'locked.glb'))});
      server.middlewares.use((req,res,next) => {
        if (req.url?.split('?')[0] !== asset) return next();
        res.setHeader('Content-Type','model/gltf-binary');
        res.end(blob);
      });
    } }],`);
  patch("  args: ['--no-sandbox',", `  userDataDir: ${JSON.stringify(join(scratch, 'chrome'))},\n    args: ['--no-sandbox',`);
  patch("  const rows = [];", `  await page.evaluate(${trustedTrace.toString()});\n  const matrices = [];\n  const rows = [];`);
  patch("    if (filmed) {\n      await page.screenshot", `    matrices.push(await page.evaluate(() => window.__replay.matrices()));
    if (filmed && ${captureMovie}) {\n      await page.screenshot`);
  const anchor = "    const cue = schedule.find(([tick]) => tick === n);";
  patch(anchor, `    if (${JSON.stringify(selected)}.includes(n)) {
      if (!filmed) await page.evaluate(() => window.__replay.draw());
      await page.screenshot({ path: \`\${out}/t\${n}.jpg\`, type:'jpeg', quality:94 });
    }\n${anchor}`);
  patch("  const report = {", `  const report = {
    trustedKeys: await page.evaluate(() => window.__reviewKeys),
    matricesSha256: createHash('sha256').update(JSON.stringify(matrices)).digest('hex'),`);
  const end = js.indexOf('} finally {', js.indexOf("  execFileSync('gst-launch"));
  const start = js.indexOf(captureMovie ? "  execFileSync('python3'" : "  execFileSync('gst-launch");
  assert.ok(start >= 0 && end > start);
  js = js.slice(0, start) + js.slice(end);
  writeFileSync(join(scratch, 'locked.glb'), bytes[i]);
  const runner = join(scratch, 'runner.mjs');
  writeFileSync(runner, js);
  await import(pathToFileURL(runner));

  const report = json(join(out, 'candidate-run.json'));
  assert.deepEqual(schedule(report), schedule(archive));
  assert.deepEqual(report.hashes, { ...sources, [url(files[i])]: sha(bytes[i]) });
  assert.deepEqual(report.trustedKeys, keys);
  assert.ok(report.messages.every(line => /^debug: \[vite\] (connecting\.\.\.|connected\.)$/.test(line)), report.messages.join('\n'));
  const raw = read(join(out, 'candidate-samples.jsonl'));
  const rows = rowList(raw);
  if (i === 0) assert.ok(raw.equals(archivedRows), 'B failed exact archive parity');
  assert.equal(rows.length, oldRows.length);
  const bootClearanceChangedTicks = [];
  for (const [tick, row] of rows.entries()) {
    assert.deepEqual(stripBootClearance(row), stripBootClearance(oldRows[tick]), `Riverside parity t${tick}`);
    if (JSON.stringify(row.near?.boots) !== JSON.stringify(oldRows[tick].near?.boots)) bootClearanceChangedTicks.push(tick);
  }
  for (const [tick, start] of [[1011, 936], [1167, 1092]]) {
    assert.equal((tick - start) / 60, 1.25);
    assert.deepEqual(rows[tick].release, study.release[tick]);
  }
  return { ...report, rowsSha256: sha(raw), bootClearanceChangedTicks };
}

const stage = mkdtempSync(join(here, '.capture-'));
try {
  const live = [];
  for (const i of files.keys()) {
    const scratch = mkdtempSync(join(stage, '.runtime-'));
    try { live.push(await riverside(i, scratch, join(stage, i ? 'candidate' : 'b'))); }
    finally { rmSync(scratch, { recursive: true, force: true }); }
  }
  if (!dry) {
    assert.equal(live[1].matricesSha256, live[0].matricesSha256, 'Raw rendered/root rig matrices changed');
    for (const t of [938, 1011, 1094, 1167])
      assert.ok(read(join(stage, `b/t${t}.jpg`)).equals(read(join(stage, `candidate/t${t}.jpg`))), `Cast pixels t${t}`);
  }
  execFileSync('python3', [join(here, 'crops.py'), stage, ...(dry ? ['--dry-b'] : [])], { stdio: 'inherit' });
  const native = await captureNative({ here, project, stage, bytes, dry });
  for (const [i, file] of files.entries()) assert.equal(sha(read(file)), sha(bytes[i]), file);
  writeFileSync(join(stage, 'validation.json'), JSON.stringify({
    dry, bSHA, candidateSHA: dry ? null : lock, movieSHA, atlas, live, native,
    releases: study.release, identicalLockedRows: oldRows.length,
  }, null, 2) + '\n');
  const output = dry ? mkdtempSync('/tmp/opencode/boot-flex-02-b-') : join(here, `evidence-${lock}`);
  if (dry) rmSync(output, { recursive: true });
  renameSync(stage, output);
  console.log(`Evidence: ${output}`);
} finally {
  rmSync(stage, { recursive: true, force: true });
}
