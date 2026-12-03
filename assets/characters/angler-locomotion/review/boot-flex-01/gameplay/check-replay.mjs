// Re-run only the live probes and input queue, not the screenshot/encoding pipeline.
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { join, relative, resolve } from 'node:path';
import assert from 'node:assert/strict';

const here = fileURLToPath(new URL('.', import.meta.url));
const rough = resolve(here, '../../rough-01');
const flex = resolve(here, '../candidate');
const project = resolve(here, '../../../../../..');
process.chdir(project);
const read = file => readFileSync(file, 'utf8');
const json = file => JSON.parse(read(file));
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const pathInGame = file => '/' + relative(project, file);
const control = join(rough, 'candidate/angler-locomotion-rough.glb');
const candidate = join(flex, 'angler-boot-flex-01.glb');
const controlRun = json(join(rough, 'gameplay/candidate-run.json'));
const candidateRun = json(join(flex, 'live-flex/candidate-run.json'));
const expected = {
  [pathInGame(control)]: '9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b',
  [pathInGame(candidate)]: 'b1dc92e7c517ab7912ff7b82d030b15e490790a9ea1e1722933dd98d7703bbf1',
};
const sources = run => Object.fromEntries(Object.entries(run.hashes).filter(([file]) => !(file in expected)));
assert.deepEqual(sources(controlRun), sources(candidateRun));
for (const [file, digest] of Object.entries({ ...sources(controlRun), ...expected }))
  assert.equal(hash(readFileSync('.' + file)), digest, file);
assert.equal(controlRun.hashes[pathInGame(control)], expected[pathInGame(control)]);
assert.equal(candidateRun.hashes[pathInGame(candidate)], expected[pathInGame(candidate)]);
const audit = ({ inputs, switches, viewport, tickRate, videoRate, frames, camera }) =>
  ({ inputs, switches, viewport, tickRate, videoRate, frames, camera });
assert.deepEqual(audit(controlRun), audit(candidateRun));
assert.deepEqual(audit(controlRun), audit(json(join(flex, 'live-control/candidate-run.json'))));
const worker = json(join(flex, 'replay-parity.json'));
const movies = [join(rough, 'gameplay/candidate.webm'), join(flex, 'live-flex/candidate.webm')].map(file => hash(readFileSync(file)));
assert.equal(worker.candidate_glb_sha256, expected[pathInGame(candidate)]);
const archived = readFileSync(join(rough, 'gameplay/candidate-samples.jsonl'));
assert.equal(hash(archived), worker.sample_rows_sha256);

const [a, b] = [control, candidate].map(file => readFileSync(file));
const jsonEnd = 20 + a.readUInt32LE(12);
assert.equal(a.length, b.length);
assert.ok(a.subarray(0, jsonEnd + 8).equals(b.subarray(0, jsonEnd + 8)));
const gltf = JSON.parse(a.subarray(20, jsonEnd));
const skin = [38, 39].map(accessor => {
  const view = gltf.bufferViews[gltf.accessors[accessor].bufferView];
  const start = jsonEnd + 8 + view.byteOffset;
  return { accessor, start, end: start + view.byteLength, changed: 0 };
});
for (let i = jsonEnd + 8; i < a.length; i++) {
  if (a[i] === b[i]) continue;
  const range = skin.find(({ start, end }) => i >= start && i < end);
  assert.ok(range, `Unexpected changed GLB byte ${i}`);
  range.changed++;
}
assert.equal(skin.reduce((sum, r) => sum + r.changed, 0), 11521);

function trustedTrace() {
  window.__reviewKeys = [];
  for (const type of ['keydown', 'keyup']) addEventListener(type, event => {
    if (event.isTrusted && window.__replay)
      window.__reviewKeys.push([window.__replay.read(false).tick, event.key, type]);
  }, true);
}
const expectedKeys = controlRun.inputs.flatMap(([tick, events]) =>
  events.split(' ').map(key => [tick, key.slice(1).replace(/^Space$/, ' '), key[0] === '+' ? 'keydown' : 'keyup']));

let js = read('demos/angler-locomotion/review/rough-01/replay.mjs');
function replace(a, b) {
  assert.equal(js.split(a).length, 2, `Replay anchor changed: ${a}`);
  js = js.replace(a, () => b);
}
const findings = [];
for (const [asset, run] of [[control, controlRun], [candidate, candidateRun]]) {
  const scratch = mkdtempSync(join(here, '.probe-'));
  const original = js;
  try {
    replace("const variant = process.argv[2] ?? 'baseline';", "const variant = 'candidate';");
    replace("const asset = candidate ? `${review}/candidate/angler-locomotion-rough.glb` : accepted;",
      `const asset = ${JSON.stringify(pathInGame(asset))};`);
    replace("const out = resolve(`.${review}/gameplay`);", `const out = ${JSON.stringify(scratch)};`);
    replace("const scratch = mkdtempSync('/tmp/opencode/riverside-');", "const scratch = out;");
    replace("createServer({ plugins: [hooks],", "createServer({ cacheDir: resolve(out,'vite-cache'), plugins: [hooks],");
    replace("  const rows = [];", `  await page.evaluate(${trustedTrace.toString()});\n  const rows = [];`);
    replace("  const report = {", "  const trustedKeys = await page.evaluate(() => window.__reviewKeys);\n  const report = { trustedKeys,");
    replace("    const filmed = n % 2 === 0;", "    const filmed = false;");
    replace("    if (filmed) {\n      await page.screenshot({ path: `${scratch}/${String(n / 2).padStart(4, '0')}.jpg`, type: 'jpeg', quality: 94, captureBeyondViewport: false });\n    }", '');
    const start = js.indexOf("  execFileSync('gst-launch");
    const end = js.indexOf('} finally {', start);
    assert.ok(start >= 0 && end > start);
    js = js.slice(0, start) + js.slice(end);
    replace("  rmSync(scratch, { recursive: true, force: true });", '');
    const runner = join(scratch, 'probe.mjs');
    writeFileSync(runner, js);
    await import(pathToFileURL(runner));
    const current = json(join(scratch, 'candidate-run.json'));
    const rows = readFileSync(join(scratch, 'candidate-samples.jsonl'));
    assert.deepEqual(current.hashes, run.hashes);
    assert.deepEqual(audit(current), audit(run));
    assert.deepEqual(current.trustedKeys, expectedKeys);
    assert.ok(rows.equals(archived), `Divergent live samples: ${asset}`);
    assert.ok(current.messages.every(line => /^debug: \[vite\] (connecting\.\.\.|connected\.)$/.test(line)),
      JSON.stringify(current.messages));
    findings.push({ asset: pathInGame(asset), browser: current.browser, messages: current.messages, rowsSha256: hash(rows) });
  } finally {
    js = original;
    rmSync(scratch, { recursive: true, force: true });
  }
}
const rows = archived.toString().trimEnd().split('\n').map(JSON.parse);
assert.equal(rows.length, worker.sample_rows_equal);
const releases = [1011, 1167].map(tick => ({ tick, elapsed: (tick - (tick === 1011 ? 936 : 1092)) / 60, ...rows[tick].release }));
for (const { tick, elapsed, ...cue } of releases) {
  assert.equal(elapsed, 1.25);
  assert.deepEqual(cue, worker.release[tick]);
}
// Blender frame 1 is clip t=0; rank only during the commanded Sprint window.
const nearestSprint = [4, 10].map(frame => {
  const choices = rows.slice(673, 747).map(r => ({ tick: r.tick, frame: 1 + 24 * r.clipTimes[2], weight: r.weights[2] }))
    .sort((a, b) => Math.abs(a.frame - frame) - Math.abs(b.frame - frame) || b.weight - a.weight || a.tick - b.tick);
  return { nativeFrame: frame, trace: choices[0], movie: choices.find(r => r.tick % 2 === 0),
    settledMovie: choices.find(r => r.tick % 2 === 0 && r.weight >= .99) };
});
const result = { moviesSha256: movies, sourceHashes: { ...sources(controlRun), ...expected }, identicalRows: rows.length,
  changedSkinBytes: skin, inputs: controlRun.inputs, trustedKeys: expectedKeys,
  identicalSwitches: controlRun.switches.map(s => s.tick), releases, nearestSprint, findings };
writeFileSync(join(here, 'replay-check.json'), JSON.stringify(result, null, 2) + '\n');
console.log('Exact live replay, archived rows, input and switch parity verified.');
