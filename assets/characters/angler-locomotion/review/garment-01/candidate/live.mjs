// Re-run the stock browser replay with the exact review GLB, capturing native stills only.
// The private automated browser runner is not a hosted preview.
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { join, relative, resolve } from 'node:path';

const here = fileURLToPath(new URL('.', import.meta.url));
const file = process.argv[2] ?? 'stage';
const table = {control: resolve(here,'../../rough-01/candidate/angler-locomotion-rough.glb'),
  A: join(here,'trial-A.glb'), A2: join(here,'trial-A2.glb'), B: join(here,'trial-B.glb'), stage: join(here,'angler-garment-01.glb')};
if (!Object.hasOwn(table,file)) throw Error('Expected control, A, A2, B or stage');
const ticks = [0,196,258,309,314,315,316,317,318,319,320,358,359,360,436,525,550,584,
  605,606,607,608,609,610,627,628,629,648,679,715,752,842,870,936,1033,1092,1189];
let js = readFileSync('demos/angler-locomotion/review/rough-01/replay.mjs','utf8');
function replace(a,b) {
  if (js.split(a).length !== 2) throw Error(`Replay source changed: ${a}`);
  js = js.replace(a, () => b);
}
replace("const variant = process.argv[2] ?? 'baseline';","const variant = 'candidate';");
replace("const asset = candidate ? `${review}/candidate/angler-locomotion-rough.glb` : accepted;",
  `const asset = ${JSON.stringify('/'+relative(process.cwd(),table[file]))};`);
replace("const out = resolve(`.${review}/gameplay`);",`const out = ${JSON.stringify(join(here,'live-'+file))};`);
replace("const scratch = mkdtempSync('/tmp/opencode/riverside-');","const scratch = out;");
replace("const filmed = n % 2 === 0;",`const filmed = ${JSON.stringify(ticks)}.includes(n);`);
replace("String(n / 2).padStart(4, '0')","String(n).padStart(4, '0')");
const first=js.indexOf("  execFileSync('gst-launch");
const last=js.indexOf('} finally {',first);
if(first<0||last<0) throw Error('Replay writing anchors changed');
js=js.slice(0,first)+js.slice(last);
replace("  rmSync(scratch, { recursive: true, force: true });","");
const dir=mkdtempSync(join(here,'replay-temp-'));
try {
  replace("createServer({ plugins: [hooks],",`createServer({ cacheDir: ${JSON.stringify(join(dir,'vite-cache'))}, plugins: [hooks],`);
  const path=join(dir,'guarded.mjs');
  writeFileSync(path,js);
  await import(pathToFileURL(path));
} finally {
  rmSync(dir,{recursive:true,force:true});
}
