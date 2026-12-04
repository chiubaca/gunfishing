// Imported only by the scratch build. No camera/input/model changes.
import { Vector3 } from 'three';

const trace = window.__fasteningTrace = { frames: [], inputs: [], focus: [] };
const anchors = [];
const v = new Vector3();
let gltf;
let firstSceneFrame = false;

export function asset(value) {
  gltf = value;
  gltf.scene.traverse(node => {
    const name = original(node) ?? node.name;
    if (node.isBone && /^(foot|toe)[._][lr]$/i.test(name)) anchors.push({ name, node });
  });
}

function original(node) {
  return gltf.parser.json.nodes[gltf.parser.associations.get(node)?.nodes]?.name;
}

trace.visibility = function () {
  const meshes = [];
  gltf.scene.traverse(node => {
    if (!node.isMesh) return;
    let visible = true;
    for (let p = node; p; p = p.parent) visible &&= p.visible;
    // Mesh primitives can be children of their named glTF node.
    const i = gltf.parser.associations.get(node)?.meshes;
    meshes.push({
      node: original(node) ?? original(node.parent) ?? node.name,
      gltfMesh: gltf.parser.json.meshes[i]?.name ?? null,
      ancestorVisible: visible, skinned: !!node.isSkinnedMesh,
      materials: [node.material].flat().map(m => ({
        name: m.name, type: m.type, visible: m.visible, opacity: m.opacity,
        transparent: m.transparent, map: !!m.map, color: m.color.getHexString(),
        fog: m.fog, toneMapped: m.toneMapped,
      })),
    });
  });
  return meshes;
};

for (const type of ['keydown', 'keyup']) {
  window.addEventListener(type, e => trace.inputs.push({
    type, code: e.code, key: e.key, trusted: e.isTrusted, repeat: e.repeat,
    at: performance.now(), eventTime: e.timeStamp, shift: e.shiftKey,
    target: e.target.id || e.target.tagName,
  }), true);
}
for (const type of ['visibilitychange', 'focus', 'blur']) {
  window.addEventListener(type, () => trace.focus.push({
    type, at: performance.now(), visible: !document.hidden, focused: document.hasFocus(),
  }), true);
}

export function frame(raf, dt, camera, root, renderer, cycles, rest, phase, gait, speed) {
  if (!firstSceneFrame) {
    firstSceneFrame = true;
    const gl = renderer.getContext();
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    trace.graphics = {
      renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
      canvas: [renderer.domElement.width, renderer.domElement.height],
      view: [innerWidth, innerHeight, devicePixelRatio],
      outputColorSpace: renderer.outputColorSpace,
      toneMapping: renderer.toneMapping,
    };
    trace.clips = [...cycles, rest].map(a => ({
      name: a.getClip().name, duration: a.getClip().duration,
      trackCount: a.getClip().tracks.length,
    }));
  }
  trace.readyFrame = true;
  if (trace.start === undefined) return;
  const end = performance.now();
  const bootAnchors = {};
  for (const { name, node } of anchors) {
    // renderer.render has already updated the world matrices. This is a frame
    // check on the skeleton, not proof of visible surfaces or full boot extent.
    v.setFromMatrixPosition(node.matrixWorld).project(camera);
    bootAnchors[name] = [
      (v.x + 1) * innerWidth / 2, (1 - v.y) * innerHeight / 2, v.z,
    ];
  }
  trace.frames.push({
    raf, end, dt, root: root.position.toArray(), yaw: root.rotation.y,
    camera: camera.position.toArray(), cameraRotation: camera.quaternion.toArray(),
    fov: camera.fov, phase, gait, speed: Number(speed),
    fishing: document.querySelector('#fishing-hud').dataset.state,
    sprint: document.querySelector('.sprint-control').dataset.state,
    visible: !document.hidden && gltf.scene.visible,
    actions: [...cycles, rest].map(a => [a.time, a.getEffectiveWeight()]),
    bootAnchors,
  });
}
