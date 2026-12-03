import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const v=()=>new T.Vector3();
const D=32,P={Idle:0,Walk:1.782,Run:4.2,Sprint:8.478};
const stats=(a,b)=>Math.max(...a.map((x,i)=>Math.abs(x-b[i])));
async function load(url){
 const {scene,parser,animations}=await new GLTFLoader().loadAsync(new URL(url,import.meta.url).href);
 const j=parser.json,[skin]=j.skins;
 const root=new T.Group();root.add(scene);root.updateMatrixWorld(true);
 const meshes=[];scene.traverse(o=>{if(o.isMesh)meshes.push(o)});
 const legs=meshes.find(m=>j.nodes[parser.associations.get(m)?.nodes]?.name==='Legs and trail boots');
 const texture=meshes[0].material.map;
 const inventory={triangles:meshes.reduce((s,m)=>s+(m.geometry.index?.count??m.geometry.attributes.position.count)/3,0),meshes:meshes.length,skinned:meshes.filter(m=>m.isSkinnedMesh).length,joints:skin.joints.length,materials:[...new Set(meshes.map(m=>m.material.name))],image:[texture.image.width,texture.image.height],mapped:meshes.filter(m=>m.material.map===texture).length,loadedBounds:[[],[]]};
 const bb=new T.Box3().setFromObject(scene,true);inventory.loadedBounds=[bb.min.toArray(),bb.max.toArray()];
 return {scene,parser,animations,root,j,skin,legs,inventory};
}
function match(legs,rest){
 const a=legs.geometry.attributes.position;
 return Object.fromEntries(Object.entries(rest).map(([side,points])=>[side,points.map(p=>{
  const at=new T.Vector3(...p);const h=[];
  for(let j=0;j<a.count;j++) if(v().fromBufferAttribute(a,j).applyMatrix4(legs.bindMatrix).distanceTo(at)<2e-5)h.push(j);
  if(!h.length)throw Error('unmapped sole '+side);
  return h;
 })]));
}
async function run(url,rest){
 const m=await load(url),{j,scene,root,legs}=m;
 const info=m.inventory,matches=match(legs,rest),temp=v();
 info.map=Object.fromEntries(Object.entries(matches).map(([k,h])=>[k,[h.length,h.flat().length]]));
 for(const h of Object.values(matches).flat()){
  const key=i=>['skinIndex','skinWeight'].flatMap(k=>Array.from({length:4},(_,c)=>legs.geometry.attributes[k].getComponent(i,c)));
  if(!h.every(i=>stats(key(i),key(h[0]))===0))throw Error('duplicate seam skin mismatch');
 }
 const mixer=new T.AnimationMixer(scene), result={info,clips:{}};
 for(const clip of m.animations){
  const name=clip.name,raw=j.animations.find(a=>a.name===name);
  if(clip.tracks.length!==raw.channels.length)throw Error('channel / runtime track count mismatch');
  const paths=await Promise.all(raw.channels.map(async (c,i)=>{
   const pt=T.PropertyBinding.parseTrackName(clip.tracks[i].name), target=await m.parser.getDependency('node',c.target.node), node=T.PropertyBinding.findNode(scene,pt.nodeName);
   const binding=new T.PropertyBinding(scene,clip.tracks[i].name,pt); binding.bind();
   const expected={translation:'position',rotation:'quaternion',scale:'scale'}[c.target.path];
   if(!target.isBone||target!==node||binding.targetObject!==target||pt.propertyName!==expected)throw Error('not bound '+clip.tracks[i].name);
   return [target,expected];
  }));
  mixer.stopAllAction();
  const action=mixer.clipAction(clip).reset().setLoop(T.LoopOnce,1).play();action.clampWhenFinished=true;
  const update=(t)=>{root.position.z=t*P[name];root.updateMatrixWorld(true)};
  mixer.update(0);update(0);
  const endpoints=()=>paths.map(([n,p])=>n[p].toArray());
  const beg=endpoints();let chronoCount=1;
  for(;action.time<clip.duration&&chronoCount<250;chronoCount++){mixer.update(1/60);update(action.time)}
  if(action.time!==clip.duration)throw Error('did not play to endpoint');
  const dur=clip.duration;
  const out={duration:dur,runtimeBindings:paths.length,chronologicalSamples:chronoCount,endpointMax:Math.max(...endpoints().map((x,i)=>stats(x,beg[i]))),data:{L:[],R:[]},anyLegFloor:[]};
  const n=Math.round(dur*24)*D;
  for(let i=0;i<=n;i++){
   const t=i===n?dur:i/(24*D);action.paused=true;action.time=t;mixer.update(0);update(t);
   for(const k of 'LR') out.data[k].push(matches[k].map(h=>legs.getVertexPosition(h[0],temp).applyMatrix4(legs.matrixWorld).toArray()));
   legs.computeBoundingBox();out.anyLegFloor.push(legs.boundingBox.min.clone().applyMatrix4(legs.matrixWorld).y);
  }
  result.clips[name]=out;
 }
 return result;
}
try{
 const source=await(await fetch('source-control.json')).json();
 const control=await run('../../../../export/angler-locomotion.glb',source.rest);
 const rough=await run('../../candidate/angler-locomotion-rough.glb',source.rest);
 console.log('Loaded both assets and played all native clips');
 window.result={control,rough};
}catch(e){window.failed=e.stack; console.error(e.stack)}
