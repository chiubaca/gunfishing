// Run from the repo root. Adapt the frozen rough-01 runner in memory only.
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { accessSync, constants, existsSync, mkdtempSync, readFileSync, renameSync, rmSync, symlinkSync } from 'node:fs';
import { resolve } from 'node:path';
import { runInNewContext } from 'node:vm';

const old = 'demos/angler-locomotion/review/rough-01';
const here = 'demos/angler-locomotion/review/rough-02';
const review = 'assets/characters/angler-locomotion/review';
const controls = `${review}/rough-01/gameplay`;
const output = `${review}/rough-02/gameplay`;
const candidate = `/${review}/rough-02/candidate/angler-locomotion-rough-02.glb`;
const rough01 = `/${review}/rough-01/candidate/angler-locomotion-rough.glb`;
const digest = (path) => createHash('sha256').update(readFileSync(path)).digest('hex');
const readJSON = (path) => JSON.parse(readFileSync(path, 'utf8'));
const check = (ok, message) => { if (!ok) throw Error(message); };
const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const [mode = '--dry-run', expected, ...extra] = process.argv.slice(2);
check(!extra.length && (mode === '--dry-run' && !expected ||
  mode === '--capture' && /^[a-f0-9]{64}$/.test(expected ?? '')),
  'Use --dry-run or --capture <approved candidate SHA-256>');

const locked = {
  'replay.mjs': 'e4bd46189faaf11e4e033ea5fd05a2541c91bc6478e8b4971755219851d8b0cc',
  'probes.js': 'b64eac4215a7be6139c3a45de40c6f723eb7e6dd9a17e29aa8b575a1232c038d',
  'summarize.py': '2e1d6584f03019cd92b7f501c9928381da58c9812ee6a515841893f859520e60',
};
for (const [file, sha] of Object.entries(locked)) check(digest(`${old}/${file}`) === sha, `Changed rough-01 harness: ${file}`);
const baseline = readJSON(`${controls}/baseline-run.json`);
const previous = readJSON(`${controls}/candidate-run.json`);
check(previous.hashes[rough01] === '9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b',
  'Wrong rough-01 staged export');
for (const run of [baseline, previous]) {
  check(run.frames === 1212 && run.tickRate === 60 && run.videoRate === 30 &&
    equal(run.viewport, { width: 1440, height: 900, deviceScaleFactor: 1 }), 'Wrong control capture configuration');
  for (const [path, sha] of Object.entries(run.hashes)) check(digest(`.${path}`) === sha, `Changed control source: ${path}`);
}

const cropPlan = readJSON(`${here}/crops.json`);
const odd = [...new Set(cropPlan.flatMap(({ ticks }) => ticks))].filter((n) => n % 2);
let source = readFileSync(`${old}/replay.mjs`, 'utf8');
const schedule = source.match(/const schedule = (\[[\s\S]*?\n\]);/)?.[1];
check(schedule && [baseline, previous].every((run) => equal(run.inputs, runInNewContext(schedule))),
  'Recorded inputs differ from original runner');
function replace(anchor, text) {
  check(source.split(anchor).length === 2, `Changed runner anchor: ${anchor}`);
  source = source.replace(anchor, () => text);
}
replace("const variant = process.argv[2] ?? 'baseline';", "const variant = 'candidate';");
replace("const asset = candidate ? `${review}/candidate/angler-locomotion-rough.glb` : accepted;", `const asset = '${candidate}';`);
replace('const out = resolve(`.${review}/gameplay`);', 'const out = process.env.ROUGH02_STAGE;');
replace("const server = await createServer({ plugins: [hooks],", "const server = await createServer({ configFile: false, cacheDir: `${scratch}/vite`, plugins: [hooks],");
replace('    const filmed = n % 2 === 0;', `    const filmed = n % 2 === 0;
    const sidecar = ${JSON.stringify(odd)}.includes(n);`);
replace('    }, n, filmed));', `    }, n, filmed || sidecar));
    if (sidecar) await page.screenshot({
      path: \`\${out}/candidate-t\${String(n).padStart(4, '0')}.png\`,
      captureBeyondViewport: false,
    });`);
replace('  await page.goto(', `  let assetResponse;
  page.on('response', (res) => {
    if (new URL(res.url()).pathname === asset) assetResponse = res;
  });
  await page.goto(`);
replace('  const rows = [];', `  if (assetResponse?.status() !== 200) throw Error('Missing candidate GLB response');
  const servedSha256 = createHash('sha256').update(await assetResponse.buffer()).digest('hex');
  if (servedSha256 !== process.env.ROUGH02_SHA) throw Error('Browser received the wrong candidate GLB');
  const rows = [];`);
replace('    browser: await browser.version(), messages,', '    browser: await browser.version(), messages, servedSha256,');

const ffmpeg = process.env.FFMPEG ?? '/usr/lib/jellyfin-ffmpeg/ffmpeg';
const ffprobe = process.env.FFPROBE ?? '/usr/lib/jellyfin-ffmpeg/ffprobe';
const chrome = process.env.CHROME ?? '/usr/bin/google-chrome';
for (const path of [ffmpeg, ffprobe, chrome]) accessSync(path, constants.X_OK);
const env = { ...process.env, FFMPEG: ffmpeg, FFPROBE: ffprobe, CHROME: chrome };
const run = (bin, args, options = {}) => execFileSync(bin, args, { stdio: 'inherit', env, ...options });
const syntax = (input) => run(process.execPath, ['--input-type=module', '--check'], { input, stdio: ['pipe', 'inherit', 'inherit'] });
syntax(source);
// Exercise serve transforms without launching Vite or touching the reserved GLB.
const hookCode = source.slice(source.indexOf('const demo ='), source.indexOf('// Keys go through'));
const hooks = runInNewContext(`${hookCode}\nhooks;`, { existsSync: () => true });
for (const file of ['movement.js', 'fishing.js']) {
  const id = `/demos/angler-locomotion/${file}`;
  const tapped = hooks.transform(readFileSync(`.${id}`, 'utf8'), id);
  check(tapped && (file !== 'movement.js' || tapped.includes(`new URL('${candidate}', location.origin)`)),
    `Missing candidate replay tap in ${file}`);
  syntax(tapped);
}
await Promise.all([import('vite'), import('puppeteer-core')]);
run('gst-launch-1.0', ['--version'], { stdio: 'ignore' });
for (const plugin of ['multifilesrc', 'jpegdec', 'videoconvert', 'vp8enc', 'webmmux', 'filesink']) {
  run('gst-inspect-1.0', [plugin], { stdio: 'ignore' });
}
run('python3', [`${here}/evidence.py`, '--dry-run']);

if (mode === '--dry-run') {
  console.log(`Dry check passed. Reserved input (not accessed): ${candidate.slice(1)}`);
} else {
  check(digest(`.${candidate}`) === expected, 'Wrong rough-02 SHA; stop before opening the browser');
  const final = resolve(output, 'capture');
  check(!existsSync(final), `Capture already exists: ${final}`);
  const stage = mkdtempSync(resolve(output, '.stage-'));
  try {
    const baselineLink = `${stage}/baseline-samples.jsonl`;
    symlinkSync(resolve(controls, 'baseline-samples.jsonl'), baselineLink);
    run(process.execPath, ['--input-type=module'], {
      input: source,
      stdio: ['pipe', 'inherit', 'inherit'],
      env: { ...env, ROUGH02_STAGE: stage, ROUGH02_SHA: expected },
    });
    rmSync(baselineLink);
    check(digest(`.${candidate}`) === expected && readJSON(`${stage}/candidate-run.json`).hashes[candidate] === expected,
      'Rough-02 candidate changed during capture');
    run('python3', [`${here}/evidence.py`, stage]);
    renameSync(stage, final);
    console.log(`Evidence: ${final}`);
  } finally {
    rmSync(stage, { recursive: true, force: true });
  }
}
