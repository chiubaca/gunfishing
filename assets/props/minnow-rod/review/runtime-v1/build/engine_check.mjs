/* Load actual GLBs with the project's Three.js and render/test in headless Chrome.
   No externally hosted demo; a Puppeteer request interceptor serves local bytes.
   Usage: node engine_check.mjs /private/scratch/views solo.glb equipped.glb */
import fs from "node:fs/promises";
import path from "node:path";
import assert from "node:assert/strict";
import puppeteer from "puppeteer-core";

const [, , out, solo, eq] = process.argv;
const root = process.cwd();
const origin = "http://minnow-runtime.test";
const assets = {"/solo.glb":solo, "/equipped.glb":eq, "/anchors.json":path.join(out,"anchors.json")};
const browser = await puppeteer.launch({executablePath:process.env.CHROME || "/usr/bin/google-chrome",
  headless:true, pipe:true, args:["--no-sandbox","--disable-dev-shm-usage","--enable-unsafe-swiftshader",
   "--use-angle=swiftshader"]});

try {
  const page = await browser.newPage();
  page.on("pageerror",err=>console.error(err));
  await page.setRequestInterception(true);
  page.on("request",async req=>{
    const url=new URL(req.url());
    if (url.origin!==origin) return req.abort();
    if (url.pathname==="/") return req.respond({status:200,contentType:"text/html",
      body:`<!doctype html><script type="importmap">{"imports":{"three":"/three/build/three.module.js"}}</script>`});
    const target=assets[url.pathname] ||
      (url.pathname.startsWith("/three/") && path.join(root,"node_modules",url.pathname));
    if (!target) return req.respond({status:404});
    try {
      await req.respond({status:200,contentType:target.endsWith(".js")?"text/javascript":"application/octet-stream",
        body:await fs.readFile(target)});
    } catch { await req.respond({status:404}); }
  });
  await page.goto(origin);
  const result=await page.evaluate(async()=>{
    const THREE=await import("three");
    const {GLTFLoader}=await import("/three/examples/jsm/loaders/GLTFLoader.js");
    const loader=new GLTFLoader();
    const [solo,eq,camRows]=await Promise.all([loader.loadAsync("/solo.glb"),
      loader.loadAsync("/equipped.glb"),fetch("/anchors.json").then(r=>r.json())]);
    const renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true});
    renderer.outputColorSpace=THREE.SRGBColorSpace;
    renderer.toneMapping=THREE.NoToneMapping;
    renderer.setClearColor(0,0);
    const meshStats={};
    for (const [label,g] of Object.entries({solo,eq})) {
      const set=new Set();
      let rod=0,all=0;
      g.scene.traverse(o=>{
        if (!o.isMesh) return;
        const m=o.material;
        const cfg=m.userData.minnowApprovedToonV1;
        all+=o.geometry.index.count/3;
        if (!cfg) return;
        rod+=o.geometry.index.count/3;
        if (set.has(m)) return;
        set.add(m);
        m.onBeforeCompile=s=>{
          s.uniforms.rodKey={value:new THREE.Vector3(...cfg.axis).normalize()};
          s.fragmentShader=`uniform vec3 rodKey;\n`+s.fragmentShader.replace(
            "#include <opaque_fragment>",
            `float d=dot(normalize(inverseTransformDirection(normal,viewMatrix)),rodKey);
             vec3 tint=d>=1.0?vec3(1.0):d>=.65?vec3(1.06,1.045,1.015):vec3(.61,.63,.67);
             outgoingLight=diffuseColor.rgb*tint;
             #include <opaque_fragment>`);
        };
        m.customProgramCacheKey=()=>"minnowApprovedToonV1";
      });
      meshStats[label]={rod,all,rodMaterials:set.size};
    }
    const char=[];
    eq.scene.traverse(o=>{
      if(o.isMesh && o.material.name==="Character • illustrated colour")
        char.push([o.material.type,o.material.map?.colorSpace]);
    });
    if (!char.length || !char.every(([type,space])=>type==="MeshBasicMaterial" && space==="srgb"))
      throw Error(`character unlit atlas missing: ${JSON.stringify(char.slice(0,2))}`);
    const clips=Object.fromEntries(eq.animations.map(a=>[a.name,a]));
    const mixer=new THREE.AnimationMixer(eq.scene);
    const byName=(s)=>eq.scene.getObjectByName(THREE.PropertyBinding.sanitizeNodeName(s));
    const gate=byName("Runtime | local drop/lure visibility");
    const feed=byName("Line | spool to tip guide.001");
    const cotton=byName("Sleeve • folded cotton.001");
    const hood=byName("Hood • rolled throat 1");
    const f32=x=>Math.fround(x);
    function pose(label,time) {
      // Hard switches or seeks: no cross-fade visibility mixing.
      mixer.stopAllAction();
      const a=mixer.clipAction(clips[label]);
      a.reset().setLoop(THREE.LoopOnce,1);
      a.clampWhenFinished=true;
      a.play();
      a.time=time;
      mixer.update(0);
      eq.scene.updateMatrixWorld(true);
    }
    const jumps=[];
    for (const [label,t,expected] of [
      ["Pull",f32(40.25/24),0],["Cast",1.25-1e-7,1],["Cast",1.25,0],
      ["Reel",1.11,0],["Cast",.7432,1],["Pull",2.329,0],
      ["Reel",.317,0],["Cast",0,1],["Cast",2.5,0],
    ]) {
      pose(label,t);
      const g=gate.scale.toArray();
      const weights=[...cotton.morphTargetInfluences,...hood.morphTargetInfluences];
      if (!g.every(x=>x===expected) || Math.abs(feed.matrixWorld.determinant()-1)>1e-4 ||
          label!=="Pull" && weights.some(x=>x!==0))
        throw Error(`clip jump failed: ${label},${t} gate:${g} weights:${weights}`);
      jumps.push({label,t,scale:g,pressure:weights});
    }
    if (!jumps[0].pressure.some(x=>x>0)) throw Error("inactive Pull pressure");
    pose("Reel",0);
    const bearing=byName("Minnow rough | Knob bearing");
    let m0=bearing.matrixWorld.toArray();
    pose("Reel",1.5);
    const seam=Math.max(...bearing.matrixWorld.toArray().map((x,i)=>Math.abs(x-m0[i])));
    const frames=[];
    for (const row of camRows) {
      const g=row.clip?eq:solo;
      if (row.clip) pose(row.clip,row.time);
      const c=new THREE.OrthographicCamera();
      c.matrixAutoUpdate=false;
      c.matrix.fromArray(row.cameraMatrix);
      c.updateMatrixWorld(true);
      c.projectionMatrix.fromArray(row.projection);
      c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
      g.scene.traverse(o=>{if(o.isSkinnedMesh) o.frustumCulled=false;});
      renderer.setSize(...row.size,false);
      renderer.render(g.scene,c);
      frames.push([row.name,renderer.domElement.toDataURL()]);
    }
    return {frames,meshStats,jumps,seam,characterMeshCount:char.length,
      clips:eq.animations.map(c=>[c.name,c.duration,c.tracks.length])};
  });
  assert.equal(result.meshStats.solo.rod,1953);
  assert.equal(result.meshStats.eq.rod,1953);
  assert.equal(result.seam,0);
  for (const [name,data] of result.frames)
    await fs.writeFile(path.join(out,`${name}-three.png`),Buffer.from(data.split(",")[1],"base64"));
  delete result.frames;
  await fs.writeFile(path.join(out,"engine.json"),JSON.stringify(result,null,2)+"\n");
} finally {
  await browser.close();
}
