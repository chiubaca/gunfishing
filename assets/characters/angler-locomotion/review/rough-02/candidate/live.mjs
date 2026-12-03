// Run the existing real-input replay with the new GLB and a few targeted captures.
// Temporary transformation is import-only; all files written are under this directory.
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { join, relative, resolve } from 'node:path';

const here = fileURLToPath(new URL('.', import.meta.url));
const file = process.argv[2] ?? 'angler-locomotion-rough-02.glb';
const control={'baseline':resolve(here,'../../../export/angler-locomotion.glb'),
  'rough01':resolve(here,'../../rough-01/candidate/angler-locomotion-rough.glb')};
if (!Object.hasOwn(control,file)&&!/^[\w-]+\.glb$/.test(file)) throw Error('Expected baseline, rough01 or a GLB in this directory');
const ticks = [0, 314,316,318,320, 524,525,526, 582,583,584, 606,608,610,628, 837,838,840,848, 936,937,938,1012,1032,1033,1092,1093,1094,1168,1188,1189];
const base = 'demos/angler-locomotion/review/rough-01/replay.mjs';
let js = readFileSync(base,'utf8');
function replace(a,b) {
  if (js.split(a).length !== 2) throw Error(`Replay source changed: ${a}`);
  js = js.replace(a, () => b);
}
replace("const variant = process.argv[2] ?? 'baseline';",`const variant = ${JSON.stringify(file==='baseline'?'baseline':'candidate')};`);
replace("const asset = candidate ? `${review}/candidate/angler-locomotion-rough.glb` : accepted;",
  `const asset = ${JSON.stringify('/'+relative(process.cwd(),control[file]??resolve(here,file)))};`);
replace("const out = resolve(`.${review}/gameplay`);",
  `const out = ${JSON.stringify(resolve(here,'live-'+file.replace('.glb','')))};`);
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
