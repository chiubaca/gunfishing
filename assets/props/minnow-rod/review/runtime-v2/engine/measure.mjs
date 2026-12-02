// Assert GLB inventory, browser grip/pressure/clock probes and coverage.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const r=JSON.parse(readFileSync(process.argv[2]));
assert.deepEqual(r.errors,[]);
assert.deepEqual(r.console,[]);
const {solo,equipped:e}=r.assets;
assert.equal(solo.totalTriangles,1953);
assert.equal(e.totalTriangles,19460);
for(const a of [solo,e]) {
  assert.deepEqual(a.externalURIs,[]);
  assert.equal(a.materials.filter(m=>m.rod).length,4);
  assert(a.materials.every(m=>m.alphaMode==='OPAQUE'));
  assert(a.images.every(i=>Number.isInteger(i.bufferView)));
}
assert.equal(e.materials.filter(m=>!m.rod&&m.unlit).length,1);
assert.deepEqual(Object.keys(e.renderMaterials.find(m=>m.name.startsWith('Character')).extensions),['KHR_materials_unlit']);
assert.deepEqual(e.clips.map(c=>c.name),['Cast','Reel','Pull']);
const node=name=>e.nodes.find(n=>n.name===name);
assert.equal(node('Minnow | fit-v3 attachment offset').parent,node('Rod | grip socket').index);
assert.equal(node('Rod | grip socket').parent,node('hand.R').index);
const castGate=e.clips[0].channels.find(c=>c.node===207&&c.path==='scale');
assert.equal(castGate.interpolation,'STEP');
const norm = m=>Math.hypot(...m.world.slice(0,3));
const pressure={};
for(const [name, rows] of Object.entries(r.replay)) {
  let f;
  if(name.startsWith('Pull-')) f=Number(name.slice(5));
  const array=rows.map(row=>{
    assert(norm(row.details.find(d=>d.index===25))>.999,'feed lost its scale');
    const a=row.details.find(d=>d.index===139).morphs.flatMap(m=>m.weights);
    const b=row.details.find(d=>d.index===163).morphs.flatMap(m=>m.weights);
    assert(a.length===2&&b.length===1);
    if(f===undefined || f===245) assert([...a,...b].every(x=>x===0));
    return {hood:a,sleeve:b};
  });
  pressure[name]=array;
}
for(const f of [255,270,287]) for(const weights of pressure[`Pull-${f}`]) {
  assert.deepEqual(weights,{hood:[1,0],sleeve:[1]});
}
assert(pressure['Pull-288.50390625'][0].sleeve[0]>0&&pressure['Pull-288.50390625'][0].sleeve[0]<1);
for(const f of [300.95703125,302.33203125]) assert.deepEqual(pressure[`Pull-${f}`][0],{hood:[0,0],sleeve:[0]});
const whole=r.cull.filter(x=>x.group==='full-pull');
for(const v of ['transfer','gameplay']) assert.deepEqual(whole.filter(x=>x.view===v).map(x=>x.frame),
  Array.from({length:59},(_,i)=>i+245));
assert(r.cull.every(x=>x.diff.pixels===0&&x.diff.support===0&&x.diff.maxChannel===0));
function calls(rows) {
  return Object.fromEntries(['fixedCalls','refCalls'].map(k=>[k,[Math.min(...rows.map(x=>x[k])),Math.max(...rows.map(x=>x[k]))]]));
}
const stats = {pressure, durations:e.clips.map(({name,duration,tracks})=>({name,duration,tracks})),
  cull:{frames:r.cull.length,maximumChangedPixels:0, maximumChannelError:0,
    dorsal:calls(whole.filter(x=>x.view==='transfer')),gameplay:calls(whole.filter(x=>x.view==='gameplay')),
    known:whole.filter(x=>x.view==='transfer'&&[255,270,287].includes(x.frame))},
  playback:r.playback, performance:{...r.performance,samples:r.performance.samples.length}};
console.log(JSON.stringify(stats,null,2));
