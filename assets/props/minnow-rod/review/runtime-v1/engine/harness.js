import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import registrations from './cameras.json';

const status = document.querySelector('#status');
const scene = new T.Scene();
const renderer = new T.WebGLRenderer({ alpha: true, antialias: true, preserveDrawingBuffer: true });
renderer.outputColorSpace = T.SRGBColorSpace;
renderer.toneMapping = T.NoToneMapping; // Blender Standard, not AgX/ACES.
renderer.setPixelRatio(1);
document.body.append(renderer.domElement);
// Neutral inspection lighting for standard glTF PBR, not a reconstruction of
// Eevee's stage or review light rig. Unlit Angler materials ignore these lights.
const key = new T.DirectionalLight(0xffffff, 2);
const light = new T.Vector3(-.49, .73, .52).normalize(); // Blender (x,y,z) -> (x,z,-y)
key.position.copy(light);
scene.add(key, new T.AmbientLight(0xffffff, 1.05));
const rodNames = new Set([
  'Minnow v1 | illustrated pigments', 'Minnow v1 | guide graphite',
  'Minnow v1 | warm hardware', 'Minnow v1 | opaque filament',
]);
const timeline = { Cast: [1, 61], Reel: [81, 117], Pull: [245, 303] };
const shaderKey = 'frozen-minnow-eevee-two-bands';
let state;

function makeToon(material) {
  const replacement = material.clone();
  replacement.onBeforeCompile = shader => {
    const marker = '#include <opaque_fragment>';
    if (!shader.fragmentShader.includes(marker)) throw Error('Unexpected r164 shader layout');
    shader.uniforms.minnowWorldKey = { value: light };
    shader.fragmentShader = 'uniform vec3 minnowWorldKey;\n' +
      shader.fragmentShader.replace(marker, `
        float minnowD = clamp(dot(inverseTransformDirection(normal, viewMatrix), minnowWorldKey), 0.0, 1.0);
        vec3 minnowTint = minnowD >= 1.0 ? vec3(1.0) :
          (minnowD >= 0.65 ? vec3(1.06, 1.045, 1.015) : vec3(0.61, 0.63, 0.67));
        outgoingLight = diffuseColor.rgb * minnowTint;
        ${marker}`);
  };
  // diffuseColor already holds linear pigment (sRGB map decoded, linear glTF
  // factor/vertex colour); keep the renderer's normal final sRGB conversion.
  replacement.customProgramCacheKey = () => shaderKey;
  return replacement;
}

async function load(url, opts) {
  if (state) throw Error('Load in a fresh page (one candidate asset per page)');
  const loader = new GLTFLoader();
  const gltf = await loader.loadAsync(url);
  const { scene: root, parser, animations } = gltf;
  const { associations, json } = parser;
  const warnings = [], meshes = [], nodes = new Map(), cached = new Map();
  const configured = opts.rodMaterials ?? [];
  const isRod = (name, id) => configured.length ? configured.includes(id) : rodNames.has(name);
  if (configured.some(id => !Number.isInteger(id) || !json.materials?.[id])) {
    throw Error('rodMaterials must be an array of valid glTF material indices');
  }
  const materials = (json.materials ?? []).map((m, index) => ({
    index, name: m.name ?? null, rod: isRod(m.name, index),
    alphaMode: m.alphaMode ?? 'OPAQUE', unlit: !!m.extensions?.KHR_materials_unlit,
    baseColor: m.pbrMetallicRoughness?.baseColorFactor ?? [1, 1, 1, 1],
    baseColorTexture: m.pbrMetallicRoughness?.baseColorTexture ?? null,
  }));
  for (const name of rodNames) {
    if (!configured.length && !materials.some(m => m.name === name)) warnings.push(`Missing rod material: ${name}`);
  }
  root.traverse(object => {
    const a = associations.get(object);
    if (a?.nodes !== undefined) {
      if (nodes.has(a.nodes)) throw Error(`Ambiguous glTF node association: ${a.nodes}`);
      nodes.set(a.nodes, object);
    }
    if (!object.isMesh) return;
    const original = object.material;
    const originals = Array.isArray(original) ? original : [original];
    const materialIndices = originals.map(m => associations.get(m)?.materials ?? null);
    let rod = false;
    const replacements = originals.map((m, i) => {
      const meta = materials[materialIndices[i]];
      if (!meta?.rod) return m; // Never tint the Angler.
      rod = true;
      if (!m.isMeshStandardMaterial || !object.geometry.attributes.normal ||
          (m.map && m.map.colorSpace !== T.SRGBColorSpace)) {
        warnings.push(`Rod material ${meta.index} needs standard/physical shading, normals and sRGB base colour for toon mode`);
        return null;
      }
      if (!cached.has(m)) cached.set(m, makeToon(m));
      return cached.get(m);
    });
    if (rod && replacements.some((m, i) => m === originals[i])) warnings.push('Mixed rod/other mesh materials; inspect triangle attribution');
    const geom = object.geometry;
    const count = geom.index?.count ?? geom.attributes.position.count;
    meshes.push({ object, original, rod, materialIndices, triangles: count / 3 * (object.count ?? 1),
      toon: Array.isArray(original) ? replacements : replacements[0],
      primitive: a?.primitives ?? null, mesh: a?.meshes ?? null });
  });
  if (!meshes.some(m => m.rod)) throw Error('No rendered glTF meshes identified as rod; check original material indices');
  if (gltf.cameras.length || (json.extensions?.KHR_lights_punctual?.lights ?? []).length) {
    warnings.push('Unexpected cameras/lights in export; lights can alter portable rendering');
  }
  const externalURIs = [...(json.buffers ?? []), ...(json.images ?? [])]
    .map(v => v.uri).filter(uri => uri && !uri.startsWith('data:'));
  if (externalURIs.length) warnings.push(`External resource URIs: ${externalURIs.join(', ')}`);
  const clips = animations.map((clip, index) => ({
    index, name: clip.name, duration: clip.duration, tracks: clip.tracks.length,
    channels: json.animations[index].channels.map(c => ({
      node: c.target.node, path: c.target.path,
      interpolation: json.animations[index].samplers[c.sampler].interpolation ?? 'LINEAR',
      start: json.accessors[json.animations[index].samplers[c.sampler].input].min?.[0],
      end: json.accessors[json.animations[index].samplers[c.sampler].input].max?.[0],
    })),
  }));
  const clipMap = {};
  if (opts.model === 'equipped') {
    if (clips.length !== 3) warnings.push(`Expected 3 equipped clips; got ${clips.length}`);
    if (!meshes.some(m => !m.rod)) warnings.push('Equipped export has no non-rod meshes');
    if (materials.some(m => !m.rod && !m.unlit)) {
      warnings.push('Non-rod PBR materials are kept as exported (they receive the neutral test lights)');
    }
    for (const [name, [first, last]] of Object.entries(timeline)) {
      const override = opts.clipIndices?.[name];
      const matches = clips.filter(c => override !== undefined ? c.index === override : c.name.toLowerCase() === name.toLowerCase());
      if (matches.length !== 1) {
        warnings.push(`${name}: missing or ambiguous clip; provide clipIndices override`);
        continue;
      }
      const clip = matches[0];
      clipMap[name] = clip.index;
      if (Math.abs(clip.duration - (last - first) / 24) > 1e-5) warnings.push(`${name}: unexpected duration ${clip.duration}s`);
      if (clip.channels.some(c => !nodes.has(c.node))) warnings.push(`${name}: channels target nodes outside the active scene`);
    }
    if (new Set(Object.values(clipMap)).size !== Object.keys(clipMap).length) throw Error('Clip mapping reuses a glTF animation');
  } else {
    if (clips.length) warnings.push('Unexpected animations in standalone export');
    if (meshes.some(m => !m.rod)) warnings.push('Unclassified meshes in standalone export');
  }
  scene.add(root);
  const mixer = new T.AnimationMixer(root);
  state = { root, mixer, gltf, meshes, nodes, opts, clipMap, clip: null };
  return {
    url, three: T.REVISION, gl: renderer.getContext().getParameter(renderer.getContext().VERSION),
    sourceCameraSHA256: registrations.sourceSHA256, warnings, materials, clips, clipMap, externalURIs,
    nodes: [...nodes].map(([index, o]) => ({
      index, name: json.nodes[index].name ?? null, engineName: o.name,
      parent: associations.get(o.parent)?.nodes ?? null,
    })),
    meshes: meshes.map(m => ({
      name: m.object.name, mesh: m.mesh, primitive: m.primitive, materialIndices: m.materialIndices,
      rod: m.rod, triangles: m.triangles, skinned: !!m.object.isSkinnedMesh,
      morphs: m.object.morphTargetInfluences?.length ?? 0,
    })),
  };
}

function reset() {
  state.mixer.stopAllAction(); // restores bound rest values (including channels absent in next clip)
  state.mixer.time = 0;
  state.clip = null;
  state.action = null;
  state.root.updateMatrixWorld(true);
}

function seek(clip, seconds) {
  if (clip !== state.clip) {
    reset();
    const animation = state.gltf.animations[state.clipMap[clip]];
    if (!animation) throw Error(`No mapped clip for ${clip}`);
    state.action = state.mixer.clipAction(animation).reset().setLoop(T.LoopOnce, 1);
    state.action.clampWhenFinished = true;
    state.action.play();
    state.action.paused = true;
    state.clip = clip;
  }
  const duration = state.action.getClip().duration;
  if (!Number.isFinite(seconds) || seconds < 0 || seconds > duration + 1e-5) {
    throw Error(`${clip}: requested ${seconds}s outside [0, ${duration}]`);
  }
  state.action.time = Math.min(seconds, duration);
  state.mixer.update(0);
  state.root.updateMatrixWorld(true);
}

function cameraFor(name) {
  const reg = registrations.views[name];
  if (!reg || reg.model !== state.opts.model) throw Error(`Invalid ${state.opts.model} view: ${name}`);
  const camera = new T.OrthographicCamera(...reg.frustum, ...reg.clip);
  let anchorIndex = null;
  if (reg.anchor) {
    const indices = [...state.nodes.keys()].filter(i =>
      state.opts.anchorNode !== undefined ? i === state.opts.anchorNode : state.gltf.parser.json.nodes[i].name === reg.anchor);
    if (indices.length !== 1) throw Error(`Missing/ambiguous original glTF camera anchor "${reg.anchor}"; specify anchorNode`);
    [anchorIndex] = indices;
    const matrix = state.nodes.get(anchorIndex).matrixWorld.clone().multiply(new T.Matrix4().fromArray(reg.anchorMatrix));
    // Keep the ortho extents as authored; do not scale the camera with runtime
    // node scale. Report its transform so anchor/world discrepancies stay visible.
    matrix.decompose(camera.position, camera.quaternion, new T.Vector3());
    camera.quaternion.normalize();
  } else {
    camera.position.fromArray(reg.position);
    camera.quaternion.fromArray(reg.rotation);
  }
  return { camera, reg, anchorIndex };
}

function capture({ view, mode, clip, seconds, probes = [], png = true }) {
  if (mode !== 'portable' && mode !== 'toon') throw Error(`Unknown material mode ${mode}`);
  if (clip) seek(clip, seconds);
  else reset();
  const { camera, reg, anchorIndex } = cameraFor(view);
  const [w, h] = reg.size;
  if (renderer.domElement.width !== w || renderer.domElement.height !== h) renderer.setSize(w, h, false);
  const visible = { rod: 0, other: 0 };
  const visibleInTree = o => o.visible && (!o.parent || visibleInTree(o.parent));
  for (const mesh of state.meshes) {
    const { object, original, toon, triangles, rod } = mesh;
    if (mode === 'toon' && (toon === null || (Array.isArray(toon) && toon.includes(null)))) {
      throw Error(`Cannot shade ${object.name} in toon mode; see material metadata`);
    }
    object.material = mode === 'toon' ? toon : original;
    if (visibleInTree(object)) visible[rod ? 'rod' : 'other'] += triangles;
  }
  renderer.render(scene, camera);
  const gl = renderer.getContext();
  const pixels = new Uint8Array(w * h * 4);
  gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
  let covered = 0, opaque = 0, x0 = w, y0 = h, x1 = -1, y1 = -1;
  for (let y = 0, i = 3; y < h; y++) for (let x = 0; x < w; x++, i += 4) {
    const alpha = pixels[i];
    if (!alpha) continue;
    covered++;
    if (alpha === 255) opaque++;
    x0 = Math.min(x0, x); y0 = Math.min(y0, h - 1 - y);
    x1 = Math.max(x1, x); y1 = Math.max(y1, h - 1 - y);
  }
  const errors = [];
  if (!covered) errors.push('Blank render (no nonzero alpha)');
  if (gl.isContextLost()) errors.push('WebGL context lost');
  const code = gl.getError();
  if (code !== gl.NO_ERROR) errors.push(`WebGL error ${code}`);
  const details = probes.map(index => {
    const o = state.nodes.get(index);
    if (!o) throw Error(`Probe node not found: ${index}`);
    const morphs = [];
    o.traverse(m => {
      if (m.morphTargetInfluences) morphs.push({ name: m.name, weights: [...m.morphTargetInfluences] });
    });
    return { index, localScale: o.scale.toArray(), world: o.matrixWorld.toArray(), visible: visibleInTree(o), morphs };
  });
  status.textContent = `${state.opts.model} / ${view} / ${mode === 'toon' ? 'Renderer-side Eevee two-band treatment' : 'Portable/default glTF materials'}\n` +
    (clip ? `${clip} @ ${seconds.toFixed(6)} s\n` : '') + errors.join('\n');
  return {
    view, mode, clip: clip ?? null, seconds: seconds ?? null, evaluatedSeconds: state.action?.time ?? null,
    dimensions: reg.size, camera: { role: reg.role, orthoScale: reg.orthoScale, aspect: reg.aspect, frustum: reg.frustum,
      position: camera.position.toArray(), direction: camera.getWorldDirection(new T.Vector3()).toArray(), anchorIndex,
      anchorWorld: anchorIndex === null ? null : state.nodes.get(anchorIndex).matrixWorld.toArray() },
    details, covered, opaque, bounds: covered ? [x0, y0, x1, y1] : null,
    hierarchyVisibleTriangles: visible, renderedTriangles: renderer.info.render.triangles,
    drawCalls: renderer.info.render.calls, errors,
    png: png ? renderer.domElement.toDataURL('image/png').split(',')[1] : null,
  };
}

window.harness = Object.fromEntries(Object.entries({ load, capture, reset }).map(([name, fn]) => [
  name, async (...args) => {
    try { return await fn(...args); }
    catch (error) { status.textContent = String(error); throw error; }
  },
]));
