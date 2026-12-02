// Injected into the unchanged review harness module by run.mjs.
import { installAnimatedSkinBounds } from '__BOUNDS_HELPER__';
const rawRender = renderer.render.bind(renderer);
let boundFix, referencePass = false, readback = false, sample, boundsMs;
renderer.render = (world, camera) => {
  boundsMs = 0;
  const skins = referencePass ? state.meshes.map(m=>m.object).filter(o=>o.isSkinnedMesh) : [];
  const flags = skins.map(o=>o.frustumCulled);
  try {
    if (referencePass) skins.forEach(o=>{o.frustumCulled=false;});
    else if (state.opts.model==='equipped') {
      boundFix ??= installAnimatedSkinBounds(state.root);
      const t = performance.now();
      boundFix.update(); // capture() has evaluated mixer, root world matrices and matched camera.
      boundsMs = performance.now()-t;
    }
    rawRender(world,camera);
    if (readback) {
      const gl = renderer.getContext();
      sample = new Uint8Array(gl.drawingBufferWidth * gl.drawingBufferHeight * 4);
      gl.readPixels(0,0,gl.drawingBufferWidth,gl.drawingBufferHeight,gl.RGBA,gl.UNSIGNED_BYTE,sample);
    }
  } finally {
    skins.forEach((o,i)=>{o.frustumCulled=flags[i];});
  }
};

function checked(args) {
  const m=capture(args);
  if(m.errors.length) throw Error(m.errors.join('; '));
  return m;
}

function rgbaDiff(a,b) {
  let pixels=0, maxChannel=0, support=0;
  for(let i=0;i<a.length;i+=4) {
    let m=0;
    for(let c=0;c<4;c++) m=Math.max(m,Math.abs(a[i+c]-b[i+c]));
    if(m) pixels++;
    if(!a[i+3]!==!b[i+3]) support++;
    maxChannel=Math.max(m,maxChannel);
  }
  return {pixels,maxChannel,support};
}

const originalName = object => {
  const a=state.gltf.parser.associations;
  const id=a.get(object)?.nodes ?? a.get(object.parent)?.nodes;
  return state.gltf.parser.json.nodes[id]?.name ?? object.name;
};
window.finalReview = {
  async loadExact(file, options) {
    // Hash the actual successful HTTP body in Chromium, and pass those very
    // bytes to GLTFLoader via a blob URL (avoids DevTools' response size cap).
    const response=await fetch(file,{cache:'no-store'});
    if(!response.ok) throw Error(`HTTP ${response.status}: ${file}`);
    const bytes=await response.arrayBuffer();
    const digest=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes));
    const responseSHA256=[...digest].map(x=>x.toString(16).padStart(2,'0')).join('');
    const url=URL.createObjectURL(new Blob([bytes],{type:'model/gltf-binary'}));
    try {
      return {...await harness.load(url,options),url:file,responseSHA256};
    } finally { URL.revokeObjectURL(url); }
  },
  capture(args) { return {...checked(args),boundsMs}; },
  inventory() {
    const {json}=state.gltf.parser;
    const rodTriangles=state.meshes.filter(m=>m.rod).reduce((n,m)=>n+m.triangles,0);
    return {rodTriangles,totalTriangles:state.meshes.reduce((n,m)=>n+m.triangles,0),
      skinned:state.meshes.filter(m=>m.object.isSkinnedMesh).length,
      images:(json.images??[]).map(({name,bufferView,mimeType})=>({name,bufferView,mimeType})),
      renderMaterials:json.materials.map(({name,extensions,pbrMetallicRoughness})=>({name,extensions,pbrMetallicRoughness}))};
  },
  mask(view,prefixes) {
    const records=state.meshes.map(({object})=>[object,object.visible]);
    try {
      records.forEach(([o])=>{o.visible=prefixes.some(p=>originalName(o).startsWith(p));});
      return checked({view,mode:'toon'});
    } finally { records.forEach(([o,v])=>{o.visible=v;}); }
  },
  compare({evidence,...args}) {
    readback=true;
    try {
      const fixed=checked({...args,png:false}), fixedPixels=sample;
      referencePass=true;
      const ref=checked({...args,png:!!evidence});
      return {diff:rgbaDiff(fixedPixels,sample),fixedCalls:fixed.drawCalls,refCalls:ref.drawCalls,
        fixedTriangles:fixed.renderedTriangles,refTriangles:ref.renderedTriangles,coverage:fixed.covered,png:ref.png};
    } finally { readback=referencePass=false; }
  },
  gates(args) {
    const m=checked({...args,probes:[9,25,27,53,55,64,139,163,207]});
    return {png:m.png,hangScale:m.details.at(-1).localScale,details:m.details,
      camera:m.camera,evaluatedSeconds:m.evaluatedSeconds};
  },
  benchmark(count) {
    const samples=[];
    for(let i=0;i<count+20;i++) {
      seek('Pull',((i*23)%59)/24);
      const t=performance.now();
      boundFix.update();
      if(i>=20) samples.push(performance.now()-t);
    }
    return samples;
  },
};
