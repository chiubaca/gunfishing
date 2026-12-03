// Re-run only the live probes and input queue, not the screenshot/encoding pipeline.
import { createHash } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { join, relative, resolve } from 'node:path';
import assert from 'node:assert/strict';

const here = fileURLToPath(new URL('.', import.meta.url));
const rough = resolve(here, '../../rough-01');
const ankle = resolve(here, '../candidate');
const project = resolve(here, '../../../../../..');
process.chdir(project);
const read = file => readFileSync(file, 'utf8');
const json = file => JSON.parse(read(file));
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const pathInGame = file => '/' + relative(project, file);
const control = join(rough, 'candidate/angler-locomotion-rough.glb');
const candidate = join(ankle, 'angler-ankle-01.glb');
const controlRun = json(join(rough, 'gameplay/candidate-run.json'));
const candidateRun = json(join(ankle, 'live-ankle/candidate-run.json'));
const expected = {
  [pathInGame(control)]: '9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b',
  [pathInGame(candidate)]: 'b05f62be6e6bc3774f65ff02f7ad712065f75c7e0e7a0c7e98258a5d11ac0b23',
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
const worker = json(join(ankle, 'live-parity.json'));
const movies = [join(rough, 'gameplay/candidate.webm'), join(ankle, 'live-ankle/candidate.webm')].map(file => hash(readFileSync(file)));
assert.equal(movies[1], worker.candidate_movie_sha256);
const archived = readFileSync(join(rough, 'gameplay/candidate-samples.jsonl'));
assert.equal(hash(archived), worker.sample_sha256);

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
assert.equal(rows.length, 1212);
const releases = [1011, 1167].map(tick => ({ tick, elapsed: (tick - (tick === 1011 ? 936 : 1092)) / 60, ...rows[tick].release }));
assert.deepEqual(releases, worker.releases);
const result = { moviesSha256: movies, sourceHashes: { ...sources(controlRun), ...expected }, identicalRows: rows.length,
  inputs: controlRun.inputs, identicalSwitches: controlRun.switches.map(s => s.tick), releases, findings };
writeFileSync(join(here, 'replay-check.json'), JSON.stringify(result, null, 2) + '\n');
console.log('Exact live replay, archived rows, input and switch parity verified.');
