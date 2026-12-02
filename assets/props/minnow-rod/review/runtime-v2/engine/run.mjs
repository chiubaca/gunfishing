import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';
import { createServer } from 'vite';

const here = dirname(fileURLToPath(import.meta.url)), root = resolve(here, '../../../../../..');
const prop = '/assets/props/minnow-rod', angler = '/assets/characters/angler-minnow-fishing';
const old = `${prop}/review/runtime-v1`;
const entry = `${old}/engine/index.html`;
const helper = `${angler}/runtime/three/animated-skin-bounds.js`;
const pins = {
  solo: [`${prop}/export/runtime-v1/minnow-rod.glb`, 'd6621840a6cf4a58dbc90b44d7092a7769d391ac6a2c991e708b0f9aab11049e'],
  equipped: [`${angler}/export/runtime-v2/angler-minnow-fishing.glb`, '66c306154fd2de27c2de41351e31d4ac0c2a1e7c2b8fdd1eeff01b8a941ceb27'],
  source: [`${prop}/source/styled-v1/minnow-styled-v1.blend`, '6da13c1cf60c28376510a844a83730c082b86d24bb0802609c4c6c9a1e31aa72'],
};
const sha = b => createHash('sha256').update(b).digest('hex');
const out = resolve(process.argv[2] ?? '.');
assert(relative(root,out).startsWith('../'), 'Use a new private scratch output directory');
mkdirSync(out);
const data = { pins, viewport:{width:1440,height:900,deviceScaleFactor:1}, assets:{}, stills:[], cull:[], replay:{}, playback:{}, errors:[], console:[] };
const starts = {Cast:1,Reel:81,Pull:245};
const adapter = readFileSync(resolve(here,'adapter.js'),'utf8').replace('__BOUNDS_HELPER__',helper);
const server = await createServer({root,configFile:false,publicDir:false,server:{host:'127.0.0.1',port:0}});
let browser;
function args(view,clip,frame,mode='toon',extra={}) {
  return {view,clip,seconds:frame===undefined ? undefined : (frame-starts[clip])/24,mode,...extra};
}
try {
  for (const [file,pin] of Object.values(pins)) assert.equal(sha(readFileSync(root+file)),pin,file);
  await server.listen();
  const origin = `http://127.0.0.1:${server.httpServer.address().port}`;
  browser = await puppeteer.launch({executablePath:process.env.CHROME||'/usr/bin/google-chrome',headless:true,
    args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
  data.browser = await browser.version();
  async function open(model) {
    const page = await browser.newPage();
    await page.setViewport(data.viewport); await page.setCacheEnabled(false); await page.setRequestInterception(true);
    page.on('console', m=>{if(['warning','error','assert'].includes(m.type())) data.console.push([model,m.type(),m.text()]);});
    page.on('pageerror', e=>data.errors.push(String(e)));
    page.on('request', async r=>{
      const u = new URL(r.url());
      if (u.origin===origin && u.pathname===`${old}/engine/harness.js`) {
        const res = await fetch(u);
        return r.respond({status:res.status,contentType:'text/javascript',body:(await res.text())+'\n'+adapter});
      }
      return u.origin===origin || ['blob:','data:'].includes(u.protocol) ? r.continue() : r.abort();
    });
    await page.goto(origin+entry); await page.waitForFunction(()=>window.finalReview);
    const [file,pin] = pins[model];
    const waiting=page.waitForResponse(origin+file);
    const [meta,res] = await Promise.all([page.evaluate((file,model)=>finalReview.loadExact(file,{model}),file,model),waiting]);
    assert.equal(res.status(),200); assert.equal(meta.responseSHA256,pin);
    assert.equal(meta.three,'164'); assert.deepEqual(meta.warnings,[]);
    data.assets[model] = {...meta, responseSHA256:pin, ...await page.evaluate(()=>finalReview.inventory())};
    assert.equal(data.assets[model].rodTriangles,1953);
    if (model==='equipped') assert.equal(data.assets[model].skinned,128);
    return page;
  }
  async function save(page, name, opts, directory=out) {
    const { png,...m } = await page.evaluate(o=>finalReview.capture(o),opts);
    assert.deepEqual(m.errors,[]);
    const bytes = Buffer.from(png,'base64');
    writeFileSync(resolve(directory,name+'.png'),bytes);
    return {...m,sha256:sha(bytes)};
  }
  async function still(page,name,view,clip,frame,modes=['portable','toon']) {
    for(const mode of modes) data.stills.push({ name,frame,...await save(page,`${name}-${mode}`,
      args(view,clip,frame,mode,{probes:clip?[9,25,27,53,55,64,139,163,207]:[]})) });
  }
  const solo = await open('solo');
  for(const view of ['three-quarter','reel-detail','lure','profile']) await still(solo,view,view);
  data.masks = {};
  for(const [key,prefixes] of [['profile-filament',['Line |']],['profile-guides',['Guide ']]]) {
    const {png,...m}=await solo.evaluate(([view,p])=>finalReview.mask(view,p),['profile',prefixes]);
    writeFileSync(resolve(out,key+'.png'),Buffer.from(png,'base64')); data.masks[key]=m;
  }
  await solo.close();
  const page = await open('equipped');
  const shots = [
    ['cast','motion','Cast',61,61], ['reel','motion','Reel',144,36], ['reel-grip','pad','Reel',144,36],
    ['pull','motion','Pull',59,59], ['pull-dorsal','transfer','Pull',59,59],
  ];
  for(const [name,view,clip,count,period] of shots) {
    const dir=resolve(out,name); mkdirSync(dir);
    const cycle = [];
    const draws = [];
    for(let i=0;i<count;i++) {
      const m = await save(page,String(i).padStart(4,'0'),args(view,clip,starts[clip]+i%period),dir);
      draws.push(m.renderedTriangles);
      cycle.push(m.sha256);
      if(i>=period) assert.equal(cycle[i],cycle[i%period],`${name} repeat differs at ${i}`);
    }
    data.playback[name]={frames:count,period,exactRepeats:count-period,drawTriangles:[Math.min(...draws),Math.max(...draws)]};
    console.log(`v2 ${name}: ${count} fixed frames`);
  }
  for(const [n,v,c,f] of [
    ['cast-30','gameplay','Cast',30],['cast-31','gameplay','Cast',31],['cast-42','gameplay','Cast',42],
    ['gameplay-f090','gameplay','Reel',90],['reel-grip-f090','reverse-grip','Reel',90],
    ['pull-dorsal-f270','transfer','Pull',270],
  ]) await still(page,n,v,c,f);
  // New page: first-draw seek, then switch/order tests, before full Pull sweep.
  await page.close();
  const checks=await open('equipped');
  async function compare(group,view,clip,frame,extra={}) {
    const result=await checks.evaluate(o=>finalReview.compare(o),args(view,clip,frame,extra.mode??'toon',extra));
    const {png,...metrics}=result;
    if(png) writeFileSync(resolve(out,'pull-f270-reference.png'),Buffer.from(png,'base64'));
    data.cull.push({group,view,clip,frame,...metrics});
    assert.equal(metrics.diff.pixels,0,JSON.stringify(data.cull.at(-1)));
  }
  await compare('first-draw','transfer','Pull',270);
  const switchList=[['Cast',30,'gameplay'],['Cast',30.999,'gameplay'],['Cast',31,'gameplay'],
    ['Cast',31.001,'gameplay'],['Reel',117,'reverse-grip'],['Pull',287,'transfer'],['Pull',255,'transfer'],
    ['Cast',42,'gameplay'],['Cast',30,'gameplay'],['Reel',81,'reverse-grip'],
    ['Pull',288.50390625,'transfer'],['Pull',300.95703125,'transfer'],['Pull',302.33203125,'transfer'],
    ['Cast',31,'gameplay'],['Pull',270,'transfer']];
  const replay=new Map();
  for(const [clip,f,view] of switchList) {
    await compare('seek/switch',view,clip,f);
    const m=await checks.evaluate(o=>finalReview.gates(o),args(view,clip,f));
    assert.deepEqual(m.hangScale,clip==='Cast'&&f<31?[1,1,1]:[0,0,0]);
    const key=clip==='Reel'?'reel-endpoints':`${clip}-${f}`;
    if(replay.has(key)) assert.equal(m.png,replay.get(key),`${key}: replay pixels`);
    replay.set(key,m.png);
    delete m.png;
    (data.replay[key] ??= []).push(m);
  }
  for(let f=245;f<=303;f++) {
    await compare('full-pull','transfer','Pull',f,{evidence:f===270});
    await compare('full-pull','gameplay','Pull',f);
  }
  const samples=(await checks.evaluate(()=>finalReview.benchmark(150))).sort((a,b)=>a-b);
  data.performance={msMedian:samples[74],msP95:samples[142],msMax:samples.at(-1),samples};
  await checks.close();
} catch(error) {
  data.errors.push(String(error.stack??error));
} finally {
  await browser?.close(); await server.close();
  if(data.console.length) data.errors.push('Unexpected console warnings/errors');
  writeFileSync(resolve(out,'results.json'),JSON.stringify(data,null,2)+'\n');
  console.log(JSON.stringify({cull:data.cull.length,playback:data.playback,errors:data.errors,console:data.console}));
  if(data.errors.length) process.exitCode=1;
}
