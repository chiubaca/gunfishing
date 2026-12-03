// No demo/model writes. Replay the recorded clip times and weights through the repo's Three.js mixer.
import { readFileSync } from 'node:fs';
import { AnimationMixer, Matrix4 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const [glbPath, samplesPath] = process.argv.slice(2);
const rows = readFileSync(samplesPath, 'utf8').trim().split('\n').map(JSON.parse);
const raw = readFileSync(glbPath);
// Node needs the image object during load; neither pixels nor GPU rendering enter the pose check.
globalThis.self = globalThis;
globalThis.createImageBitmap = async () => ({ width: 1, height: 1 });
const {scene, animations, parser} = await new GLTFLoader().parseAsync(
  raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength), '');
const by = Object.fromEntries(animations.map(clip => [clip.name, clip]));
const mixer = new AnimationMixer(scene);
const use = clip => { const a = mixer.clipAction(clip).play(); a.paused = true; return a; };
const actions = ['Walk','Run','Sprint'].map(n => use(by[n]));
const rest = use(by[rows[0].rest.clip].clone());
let skeleton;
scene.traverse(node => { if (node.isSkinnedMesh) skeleton ??= node.skeleton; });
if (skeleton.bones.length !== 31) throw Error('Unexpected joint count');
const indices = skeleton.bones.map(n => parser.associations.get(n).nodes);
if (JSON.stringify(indices) !== JSON.stringify(parser.json.skins[0].joints)) throw Error('Unexpected joint order');

const out = new Float64Array(rows.length * indices.length * 16);
const mat = new Matrix4();
const zUp = new Matrix4().set(1,0,0,0, 0,0,-1,0, 0,1,0,0, 0,0,0,1);
for (const r of rows) {
  if (r.model !== 'locomotion') continue;
  for (let j = 0; j < actions.length; j++) {
    actions[j].time = r.clipTimes[j];
    actions[j].setEffectiveWeight(r.weights[j] * r.movingWeight);
  }
  rest.time = r.rest.time;
  rest.setEffectiveWeight(1-r.movingWeight);
  mixer.update(0);
  scene.updateMatrixWorld(true);
  for (let j = 0; j < indices.length; j++) {
    mat.copy(skeleton.bones[j].matrixWorld).multiply(skeleton.boneInverses[j]).premultiply(zUp);
    mat.toArray(out, (r.tick * indices.length + j) * 16);
  }
}
process.stdout.write(Buffer.from(out.buffer));
