import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const v=()=>new T.Vector3();
const eps=2e-5;
const pace={Walk:1.782,Run:4.2,Sprint:8.478};
const stats=(a,b)=>Math.max(...a.map((x,i)=>Math.abs(x-b[i])));
const range=vecs=>[0,1,2].map(i=>[Math.min(...vecs.map(v=>v[i])),Math.max(...vecs.map(v=>v[i]))]);
const loc=(o)=>o.getWorldPosition(v()).toArray();
const chars={L:'L',R:'R'};
async function load(url){
 const gltf=await new GLTFLoader().loadAsync(new URL(url,import.meta.url).href);
 const {scene,parser}=gltf, j=parser.json;
 const [skin]=j.skins;
 const nodes=Object.fromEntries(await Promise.all(skin.joints.map(async i=>[j.nodes[i].name,await parser.getDependency('node',i)])));
 const meshes=[]; scene.traverse(o=>{if(o.isMesh)meshes.push(o)});
 const skinned=meshes.filter(o=>o.isSkinnedMesh);
 const movie=new T.Group();movie.add(scene);movie.updateMatrixWorld(true);
 const mixer=new T.AnimationMixer(scene);
 const info={jointCount:skin.joints.length,skinCount:j.skins.length,meshes:meshes.length,skinned:skinned.length,triangles:meshes.reduce((a,m)=>a+(m.geometry.index?.count??m.geometry.attributes.position.count)/3,0),materials:j.materials.map(m=>m.name),images:j.images.map(im=>im.mimeType),texturesLoaded:meshes.filter(m=>m.material.map?.image?.width>0).length,extensions:j.extensionsUsed,clips:j.animations.map(a=>({name:a.name,count:a.channels.length,nonJoint:a.channels.filter(c=>!skin.joints.includes(c.target.node)).map(c=>[j.nodes[c.target.node].name,c.target.path,a.samplers[c.sampler].interpolation??'LINEAR'])})),restBounds:range(skinned.flatMap(m=>{m.computeBoundingBox();return [m.boundingBox.min.clone().applyMatrix4(m.matrixWorld).toArray(),m.boundingBox.max.clone().applyMatrix4(m.matrixWorld).toArray()]}))};
 return {gltf,nodes,meshes,skinned,movie,mixer,info};
}
function trackMap(r,clip,t){
 const a=r.gltf.parser.json.animations.find(a=>a.name===clip.name);
 if(a.channels.length!==clip.tracks.length)throw Error('unexpected split tracks');
 return a.channels.map((c,i)=>{
  const name=r.gltf.parser.json.nodes[c.target.node].name, track=clip.tracks[i], parsed=T.PropertyBinding.parseTrackName(track.name);
  const node=T.PropertyBinding.findNode(r.gltf.scene,parsed.nodeName);
  if(r.nodes[name]&&node!==r.nodes[name])throw Error('unexpected native binding: '+name);
  const target=t.nodes[name];
  if(!target)return {missing:[name,c.target.path]};
  const cloned=track.clone(); cloned.name=target.name+'.'+parsed.propertyName;
  if(T.PropertyBinding.findNode(t.gltf.scene,target.name)!==target)throw Error('unexpected target binding: '+name);
  return {track:cloned,node:target,path:parsed.propertyName};
 });
}
function match(rest, meshes){
 const hits=rest.map(()=>[]);
 for(const m of meshes){
  const a=m.geometry.attributes.position;
  for(let j=0;j<a.count;j++){
   const p=v().fromBufferAttribute(a,j).applyMatrix4(m.bindMatrix);
   for(let i=0;i<rest.length;i++){
    const d=p.distanceTo(rest[i]); if(d<eps)hits[i].push({m,j,d});
   }
  }
 }
 if(hits.some(h=>!h.length))throw Error('unmapped bind points '+hits.filter(h=>!h.length).length+'/'+rest.length+' in '+meshes.map(m=>m.name));
 return hits;
}
const points=(refs)=>refs.map(({m,j})=>m.getVertexPosition(j,v()).applyMatrix4(m.matrixWorld).toArray());
const first=(h)=>h.map(v=>v[0]);
function makeAction(r,clip){
 r.mixer.stopAllAction();
 const action=r.mixer.clipAction(clip).reset().setLoop(T.LoopOnce,1).play();
 action.clampWhenFinished=true;
 return action;
}
function sample(r,a,t,speed){a.paused=true;a.time=t;r.movie.position.z=t*speed;r.mixer.update(0);r.movie.updateMatrixWorld(true)}
const boundsMesh=(meshes)=>range(meshes.flatMap(m=>{m.computeBoundingBox();return [m.boundingBox.min.clone().applyMatrix4(m.matrixWorld).toArray(),m.boundingBox.max.clone().applyMatrix4(m.matrixWorld).toArray()]}));
async function test(){
 const src=await (await fetch('./source-data.json')).json();
 for(const k of Object.keys(src.rest))src.rest[k]=src.rest[k].map(a=>new T.Vector3(...a));
 const l=await load('../../../export/angler-locomotion.glb'), f=await load('../../../../angler-minnow-fishing/export/runtime-v2/angler-minnow-fishing.glb');
 const rawName=(r,m)=>r.gltf.parser.json.nodes[r.gltf.parser.associations.get(m)?.nodes]?.name;
 const leg=l.skinned.find(m=>rawName(l,m)==='Legs and trail boots');
 const shorts=l.skinned.find(m=>rawName(l,m)==='Shorts and utility belt');
 const targetNames=Object.keys(f.nodes), common=targetNames.filter(n=>l.nodes[n]);
 const metrics={l:l.info,f:f.info,common,onlyLoc:Object.keys(l.nodes).filter(n=>!f.nodes[n]),onlyFish:targetNames.filter(n=>!l.nodes[n]),rest:{},map:{},clips:{},cross:{}};
 const lskin=l.skinned[0].skeleton, fskin=f.skinned[0].skeleton;
 const diffIBM=n=>stats(lskin.boneInverses[lskin.bones.indexOf(l.nodes[n])].elements,fskin.boneInverses[fskin.bones.indexOf(f.nodes[n])].elements);
 const diffRest=n=>stats(l.nodes[n].matrixWorld.elements,f.nodes[n].matrixWorld.elements);
 const diffLocal=n=>stats(l.nodes[n].matrix.elements,f.nodes[n].matrix.elements);
 const parentBad=common.filter(n=>l.nodes[n].parent.isBone!==f.nodes[n].parent.isBone || (l.nodes[n].parent.isBone && l.nodes[n].parent.name!==f.nodes[n].parent.name));
 metrics.rest={IBMMax:Math.max(...common.map(diffIBM)),worldMatrixMax:Math.max(...common.map(diffRest)),localMatrixMax:Math.max(...common.map(diffLocal)),parentBad};
 const sole={l:{},f:{}}, meshFish={};
 for(const side of 'LR'){
  const ms=f.skinned.filter(m=>f.gltf.parser.json.nodes[f.gltf.parser.associations.get(m)?.nodes]?.name?.startsWith('Sole')&&m.name.endsWith(side));
  meshFish[side]=ms;
  for(const [key,mm] of [['l',[leg]],['f',ms]]){
   const h=match(src.rest[side],mm);
   sole[key][side]=first(h);
   metrics.map[key+side]={sourcePoints:h.length,matches:h.flat().length,maxBindError:Math.max(...h.flat().map(x=>x.d)),restBounds:range(points(first(h))),jointNames:[...new Set(h.flat().flatMap(({m,j})=>{
    const ss=m.geometry.attributes.skinWeight, si=m.geometry.attributes.skinIndex;
    return [0,1,2,3].filter(k=>ss.getComponent(j,k)>1e-6).map(k=>m.skeleton.bones[si.getComponent(j,k)].name)}))]};
  }
 }
 const towelFish=f.skinned.find(m=>rawName(f,m)==='Belt • hanging linen towel');
 const towelL=first(match(src.rest.towel,[shorts])), towelF=first(match(src.rest.towel,[towelFish]));
 const getWeight=({m,j},name)=>[0,1,2,3].reduce((s,k)=>s+(m.skeleton.bones[m.geometry.attributes.skinIndex.getComponent(j,k)]?.name===name?m.geometry.attributes.skinWeight.getComponent(j,k):0),0);
 const clothVertices=l.skinned.flatMap(m=>Array.from({length:m.geometry.attributes.position.count},(_,j)=>({m,j}))).filter(ref=>getWeight(ref,'belt_cloth')>1e-6);
 metrics.cross.towel={restCount:towelL.length,locBeltWeightedAllExportVerts:clothVertices.length,locBeltWeightedTowel:towelL.filter(r=>getWeight(r,'belt_cloth')>1e-6).length,fishHipsRigidTowel:towelF.filter(r=>getWeight(r,'hips')>0.99999).length};
 const eyes=f.skinned.filter(o=>/Eye.*forward cornea/.test(rawName(f,o)));
 metrics.cross.faceAtRest={forwardCheck:eyes.map(e=>[e.name,range(points([{m:e,j:0}]))]),head:loc(f.nodes.head),handSide:loc(f.nodes['hand.L'])[0]-loc(f.nodes['hand.R'])[0]};
 const reverse=f.gltf.animations.map(c=>({name:c.name,missing:trackMap(f,c,l).filter(x=>x.missing).map(x=>x.missing)}));
 metrics.cross.reverseInventoryOnly=reverse;
 const locRaw=new Set(l.gltf.parser.json.nodes.map(n=>n.name));
 metrics.cross.reverseAbsentNodes=f.info.clips.map(c=>[c.name,c.nonJoint.filter(([name])=>!locRaw.has(name)).length]);
 for(const clip of l.gltf.animations){
  const name=clip.name, times=[...new Set(clip.tracks.flatMap(t=>Array.from(t.times)))].sort((a,b)=>a-b);
  const a=makeAction(l,clip); const div=src.div; const count=Math.round(clip.duration*24)*div;
  const c=metrics.clips[name]={duration:clip.duration,tracks:clip.tracks.length,times,interpolants:[...new Set(clip.tracks.map(t=>t.getInterpolation()))],series:[],legsLowest:[]};
  const properties=trackMap(l,clip,l).map(x=>[x.node,x.path]);
  const endpoints=()=>properties.map(([o,p])=>o[p].toArray());
  sample(l,a,0,pace[name]);const beg=endpoints();
  for(let i=0;i<=count;i++){
   const t=i===count?clip.duration:i/(24*div);sample(l,a,t,pace[name]);
   c.series.push(Object.fromEntries(Object.keys(chars).map(s=>[s,points(sole.l[s])])));
   c.legsLowest.push(boundsMesh([leg])[1][0]);
  }
  c.endpointMax=Math.max(...endpoints().map((x,i)=>stats(x,beg[i])));
 }
 const walk=l.gltf.animations.find(c=>c.name==='Walk');
 const mapped=trackMap(l,walk,f);
 metrics.cross.nativeNameUsable=walk.tracks.filter(t=>T.PropertyBinding.findNode(f.gltf.scene,T.PropertyBinding.parseTrackName(t.name).nodeName)).length;
 metrics.cross.skipped=mapped.filter(x=>x.missing).map(x=>x.missing);
 metrics.cross.mapped=mapped.filter(x=>x.track).length;
 const cross=new T.AnimationClip('Read-only Walk on Minnow',walk.duration,mapped.filter(x=>x.track).map(x=>x.track));
 // A real, sequential, 1x cycle with native mixer playback, plus a second deterministic subframe sweep.
 const aa=makeAction(l,walk), bb=makeAction(f,cross);
 const markers=['head','hips','hand.L','hand.R','foot.L','foot.R','digit1.L','digit1.R'];
 const count=32*src.div;
 const sweep=metrics.cross.sweep=[];
 function measure(t){
  return {t,bones:Object.fromEntries(markers.map(n=>[n,[loc(l.nodes[n]),loc(f.nodes[n])]])),
    allJointMatrixMax:Math.max(...common.map(diffRest)),
    locSoles:Object.fromEntries(Object.keys(chars).map(s=>[s,points(sole.l[s])])),fishSoles:Object.fromEntries(Object.keys(chars).map(s=>[s,points(sole.f[s])])),
    towels:[points(towelL),points(towelF)], eyeFront:eyes.map(e=>boundsMesh([e])[2][1]-loc(f.nodes.head)[2])};
 }
 const realtime=metrics.cross.realtime=[];
 // Same scene graph parent as demo, flat floor testing; zero yaw means travel in +Z.
 const update=dt=>{
  l.mixer.update(dt);f.mixer.update(dt);
  for(const r of [l,f]){r.movie.position.z=aa.time*pace.Walk;r.movie.updateMatrixWorld(true)}
  realtime.push({t:aa.time,otherT:bb.time,diff:Math.max(...common.map(diffRest))});
 };
 update(0);
 // Fixed 60 Hz stepping at 1x simulated time, no seeks/clamping to keys.
 for(let i=1;aa.time<walk.duration&&i<=100;i++)update(1/60);
 if(aa.time!==walk.duration||bb.time!==walk.duration)throw Error("sequential playback did not reach endpoint");
 for(let i=0;i<=count;i++){
  const t=i===count?walk.duration:i/(24*src.div);sample(l,aa,t,pace.Walk);sample(f,bb,t,pace.Walk);
  sweep.push(measure(t));
 }
 return metrics;
}
try{window.result=await test()}catch(e){window.failed=e.stack;console.error(e.stack)}
