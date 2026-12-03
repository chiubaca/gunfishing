import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { unlitAsset } from 'virtual:boot-flex-unlit';

const dry = new URLSearchParams(location.search).has('dry');
if (dry) document.querySelector('#other').textContent = 'Dry run · same Trial B bytes';
const width = 1440;
const height = 800;
const renderer = new THREE.WebGLRenderer({ canvas: document.querySelector('#canvas'), antialias: true });
renderer.toneMapping = THREE.NoToneMapping;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.setPixelRatio(1);
renderer.setSize(width, height, false);
renderer.setScissorTest(true);
const loader = new GLTFLoader();
const assets = await Promise.all(['b', dry ? 'b' : 'c'].map(async tag => {
  const { scene: model, animations } = await loader.loadAsync(`/__boot-flex-native/${tag}.glb`);
  unlitAsset(model); // Exact current Riverside conversion of the baked atlas.
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#75838e');
  scene.add(model); // Native GLB coordinates, no translation, scaling, retiming or gait blending.
  const mixer = new THREE.AnimationMixer(model);
  const clips = Object.fromEntries(animations.map(c => [c.name, c]));
  return { model, scene, mixer, clips };
}));
const required = { Sprint: 12, Run: 16 };
for (const { clips } of assets) for (const [name, frames] of Object.entries(required)) {
  if (Math.abs(clips[name]?.duration - frames / 24) >= 1e-6 || !clips[name]) throw Error(`Unexpected ${name} duration`);
}
const vec = (x, y, z) => new THREE.Vector3(x, y, z);
function panel(x, y, w, h, vertical, aim, axis) {
  const horizontal = vertical * w / h;
  const cam = new THREE.OrthographicCamera(-horizontal/2, horizontal/2, vertical/2, -vertical/2, .1, 40);
  cam.position.copy(aim).addScaledVector(axis.normalize(), 10);
  cam.lookAt(aim);
  renderer.setViewport(x, height - h - y, w, h);
  renderer.setScissor(x, height - h - y, w, h);
  return cam;
}
const foot = (model, side) => model.getObjectByName(`foot${side}`).getWorldPosition(vec(0,0,0));
let lastClip;
window.__native = (name, index, detail = '3Q') => {
  const ticks = required[name] * 2;
  if (!ticks || !Number.isInteger(index) || index < 0 || !['3Q','side','rear'].includes(detail)) throw Error('Invalid native sample');
  const t = (index % ticks) / 48;
  const frame = 1 + 24*t;
  const cue = (name === 'Sprint' ? { 4: ' · R heel checkpoint', 10: ' · L heel checkpoint' } :
    { 3: ' · R Run checkpoint', 11: ' · L Run checkpoint' })[frame] ?? '';
  document.querySelector('#cue').textContent =
    `${name} · native 1× · f${frame} / 24 fps grid · R heel top, L heel bottom (${detail})${cue}`;
  for (const { mixer, clips, scene } of assets) {
    if (lastClip !== name) {
      mixer.stopAllAction();
      mixer.clipAction(clips[name]).reset().setLoop(THREE.LoopOnce, 1).play();
    }
    mixer.setTime(t);
    scene.updateMatrixWorld(true);
  }
  lastClip = name;
  // Detail cameras translate with Trial B's foot, but never rotate or zoom.
  // Both columns use the same camera transforms for each sample.
  for (const [i, { scene }] of assets.entries()) {
    const x = 8 + i*720;
    renderer.render(scene, panel(x, 4, 408, 790, 5.55, vec(.18,1.97,.26), vec(-1,.29,.76)));
    for (const [row, side] of ['R','L'].entries()) {
      const sign = side === 'R' ? -1 : 1;
      const aim = foot(assets[0].model, side).add(vec(0,-.05,0));
      const axis = detail === 'side' ? vec(sign,.14,0)
        : detail === 'rear' ? vec(sign*.20,.16,-1) : vec(sign,.16,-.90);
      renderer.render(scene, panel(x+416, 4+row*399, 288, 391, 1.47, aim, axis));
    }
  }
  return { name, index, t, frame, detail };
};
window.__native('Sprint', 0);
