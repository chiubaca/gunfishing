// Use the actual GLTFLoader + SkinnedMesh CPU path, not candidate utilities.
import { readFileSync } from 'node:fs';
import { AnimationMixer, Vector3, REVISION } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const [path, trace, ...ticks] = process.argv.slice(2);
const rows = new Map(readFileSync(trace,'utf8').trim().split('\n').map(s => { const r=JSON.parse(s); return [r.tick,r]; }));
globalThis.self = globalThis;
// Check PNG bytes and use a stub only for the Node-only bitmap boundary.
globalThis.createImageBitmap = async blob => {
  const png = Buffer.from(await blob.arrayBuffer());
  if (png.subarray(0,8).toString('hex') !== '89504e470d0a1a0a') throw Error('PNG');
  return {width:png.readUInt32BE(16),height:png.readUInt32BE(20)};
};
const bytes=readFileSync(path);
const {scene,animations,parser}=await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),'');
const mixer=new AnimationMixer(scene);
const actions=Object.fromEntries(animations.map(clip=>{ const a=mixer.clipAction(clip).play(); a.paused=true; return [clip.name,a]; }));
const names=["Legs and trail boots","Shorts and utility belt"];// Exact glTF node names.
const byName=new Map();
scene.traverse(n=>{const i=parser.associations.get(n)?.nodes; if(n.isSkinnedMesh && i!==undefined) byName.set(parser.json.nodes[i].name,n);});
const meshes=names.map(n=>byName.get(n));
if (meshes.some(m=>!m?.isSkinnedMesh)) throw Error('skin meshes not found');
const point=new Vector3();
const out={three:REVISION, clips:animations.map(a=>[a.name,a.duration,a.tracks.length]), atlas:[meshes[0].material.map.image.width,meshes[0].material.map.image.height], frames:{}};
for (const key of ticks) {
  const r=rows.get(+key);
  if (r.model !== 'locomotion' || r.rest.clip !== 'Idle') throw Error('wrong model/rest');
  ['Walk','Run','Sprint'].forEach((n,i)=> { actions[n].time=r.clipTimes[i]; actions[n].setEffectiveWeight(r.weights[i]*r.movingWeight); });
  actions.Idle.time=r.rest.time;
  actions.Idle.setEffectiveWeight(1-r.movingWeight);
  mixer.update(0);
  scene.updateMatrixWorld(true);
  out.frames[key]={bones:meshes[0].skeleton.bones.map(n=>n.matrixWorld.elements), meshes:meshes.map(m=>Array.from({length:m.geometry.attributes.position.count},(_,i)=>m.getVertexPosition(i,point).applyMatrix4(m.matrixWorld).toArray()))};
}
console.log(JSON.stringify(out));
