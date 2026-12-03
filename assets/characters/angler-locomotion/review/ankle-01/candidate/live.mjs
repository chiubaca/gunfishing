// Run the unchanged Riverside game at its 1x simulation clock; private automation, not a preview server.
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { join, relative, resolve } from 'node:path';

const here = fileURLToPath(new URL('.', import.meta.url));
const mode = process.argv[2] ?? 'ankle';
const table = {control: resolve(here,'../../rough-01/candidate/angler-locomotion-rough.glb'),
  ankle: join(here,'angler-ankle-01.glb')};
if (!Object.hasOwn(table,mode)) throw Error('Expected control or ankle');
const gapTicks = [440,483,519];
const ticks = process.argv.includes('--gaps') ? gapTicks : [0,196,258,309,314,315,316,317,318,319,320,
  358,359,360,436,525,529,550,584,...gapTicks,465,604,605,606,607,608,609,610,626,627,628,629,630,648,
  675,679,715,733,752,842,870,936,938,
  1011,1033,1092,1094,1167,1189];
const movie = process.argv.includes('--movie');
let js = readFileSync('demos/angler-locomotion/review/rough-01/replay.mjs','utf8');
function replace(a,b) {
  if (js.split(a).length !== 2) throw Error(`Replay source changed: ${a}`);
  js = js.replace(a, () => b);
}
replace("const variant = process.argv[2] ?? 'baseline';","const variant = 'candidate';");
replace("const asset = candidate ? `${review}/candidate/angler-locomotion-rough.glb` : accepted;",
  `const asset = ${JSON.stringify('/'+relative(process.cwd(),table[mode]))};`);
replace("const out = resolve(`.${review}/gameplay`);",`const out = ${JSON.stringify(join(here,'live-'+mode))};`);
replace("const scratch = mkdtempSync('/tmp/opencode/riverside-');", movie ?
  "const scratch = mkdtempSync(resolve(out, 'native-'));" : "const scratch = out;");
if (movie) {
  const anchor = "    const cue = schedule.find(([tick]) => tick === n);";
  replace(anchor, `    if (${JSON.stringify(ticks)}.includes(n)) {
      if (!filmed) await page.evaluate(() => window.__replay.draw());
      await page.screenshot({ path: \`\${out}/\${String(n).padStart(4,'0')}.jpg\`, type:'jpeg', quality:94 });
    }\n${anchor}`);
  const first = js.indexOf("  execFileSync('python3',");
  const last = js.indexOf('} finally {',first);
  if(first<0||last<0) throw Error('Replay writing anchors changed');
  js=js.slice(0,first)+js.slice(last);
} else {
  replace("const filmed = n % 2 === 0;",`const filmed = ${JSON.stringify(ticks)}.includes(n);`);
  replace("String(n / 2).padStart(4, '0')","String(n).padStart(4, '0')");
  const first=js.indexOf("  execFileSync('gst-launch");
  const last=js.indexOf('} finally {',first);
  if(first<0||last<0) throw Error('Replay writing anchors changed');
  js=js.slice(0,first)+js.slice(last);
  replace("  rmSync(scratch, { recursive: true, force: true });","");
}
const dir=mkdtempSync(join(here,'replay-temp-'));
try {
  replace("  args: ['--no-sandbox',",`  userDataDir: ${JSON.stringify(join(dir,'chrome'))},\n    args: ['--no-sandbox',`);
  replace("createServer({ plugins: [hooks],",`createServer({ cacheDir: ${JSON.stringify(join(dir,'vite-cache'))}, plugins: [hooks],`);
  const path=join(dir,'guarded.mjs');
  writeFileSync(path,js);
  await import(pathToFileURL(path));
} finally {
  rmSync(dir,{recursive:true,force:true});
}
