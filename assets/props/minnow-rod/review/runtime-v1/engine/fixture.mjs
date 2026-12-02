// Synthetic GLB bytes only: distinct material states, normalized node name
// collisions, a rod-relative parent, a STEP gate and disjoint clip bindings.
import { Buffer } from 'node:buffer';
import { Matrix4, Quaternion, Vector3 } from 'three';

export function fixture(reg) {
  const camera = reg.views.gameplay;
  const q = new Quaternion().fromArray(camera.rotation);
  const center = new Vector3().fromArray(camera.position).addScaledVector(new Vector3().fromArray(camera.direction), 10);
  const pieces = [], accessors = [], bufferViews = [];
  function view(bytes) {
    const offset = pieces.reduce((n, b) => n+b.length, 0);
    pieces.push(Buffer.alloc((4 - offset % 4) % 4));
    bufferViews.push({ buffer: 0, byteOffset: pieces.reduce((n, b) => n+b.length, 0), byteLength: bytes.length });
    pieces.push(bytes);
    return bufferViews.length - 1;
  }
  function floats(data, type, bounds = {}) {
    return accessors.push({ bufferView: view(Buffer.from(new Float32Array(data).buffer)), componentType: 5126,
      count: data.length / ({ SCALAR: 1, VEC2: 2, VEC3: 3 }[type]), type, ...bounds }) - 1;
  }
  const positions = [-.5, -.5, 0, .5, -.5, 0, 0, .5, 0];
  const worldVertices = positions.flatMap((_, i) => i % 3 ? [] : new Vector3().fromArray(positions, i).applyQuaternion(q).toArray());
  const pos = floats(worldVertices, 'VEC3', {
    min: [0, 1, 2].map(k => Math.min(...worldVertices.filter((_, i) => i % 3 === k))),
    max: [0, 1, 2].map(k => Math.max(...worldVertices.filter((_, i) => i % 3 === k))),
  });
  const normal = v => floats([...v, ...v, ...v], 'VEC3');
  const dim = normal([0, 0, 1]), bright = normal(new Vector3(-.35, .8, .48).normalize().toArray());
  const uv = floats([0, 0, 1, 0, .5, 1], 'VEC2');
  const trans = x => center.clone().add(new Vector3(x, 0, 0).applyQuaternion(q)).toArray();
  const gateOffset = trans(-1.15);
  const scale = floats([1, 1, 1, 0, 0, 0], 'VEC3');
  const move = floats([...gateOffset, ...trans(-1.7)], 'VEC3');
  const durations = [2.5, 1.5, 58/24];
  const makeAnimation = (name, index, node, path, interpolation, values) => {
    const last = durations[index], mid = index === 0 ? 1.25 : last;
    return {
      name, channels: [{ sampler: 0, target: { node, path } }],
      samplers: [{ input: floats([0, mid], 'SCALAR', { min: [0], max: [mid] }), output: values, interpolation }],
    };
  };
  const cast = makeAnimation('Cast', 0, 0, 'scale', 'STEP', scale);
  // Keep the cast at full duration even though the last gate key is at 1.25s.
  cast.channels.push({ sampler: 1, target: { node: 1, path: 'translation' } });
  cast.samplers.push({ input: floats([0, 2.5], 'SCALAR', { min: [0], max: [2.5] }),
    output: floats([...trans(0), ...trans(0)], 'VEC3') });
  const reel = makeAnimation('Reel', 1, 0, 'translation', 'LINEAR', move);
  const anchor = reg.views['reverse-grip'].sourceAnchorWorld;
  const anchorPosition = anchor.slice(12, 15);
  const anchorOffset = [.05, -.05, .10];
  // Animate a TRS node, not a matrix node (glTF forbids matrix on animated nodes).
  const anchorRotation = q.clone().setFromRotationMatrix(new Matrix4().fromArray(anchor)).normalize();
  reel.channels.push({ sampler: 1, target: { node: 3, path: 'translation' } });
  reel.samplers.push({ input: reel.samplers[0].input, output: floats(
    [...anchorPosition, ...anchorPosition.map((v, i) => v + anchorOffset[i])], 'VEC3'), interpolation: 'LINEAR' });
  const pull = makeAnimation('Pull', 2, 1, 'scale', 'LINEAR', scale);
  // Opaque embedded sRGB swatch (128,128,128); non-unit factor also tests
  // multiplication in linear space, before the renderer's output transform.
  const imageView = view(Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNoaGgAAAMEAYFL09IQAAAAAElFTkSuQmCC', 'base64'));
  pieces.push(Buffer.alloc((4 - pieces.reduce((n, b) => n+b.length, 0) % 4) % 4));
  const json = {
    asset: { version: '2.0' }, scene: 0, scenes: [{ nodes: [0, 1, 2, 3] }],
    extensionsUsed: ['KHR_materials_unlit'],
    materials: [
      { name: 'Minnow v1 | guide graphite', pbrMetallicRoughness: { baseColorFactor: [.9, .8, .7, 1],
        baseColorTexture: { index: 0 }, metallicFactor: 0, roughnessFactor: .78 } },
      { name: 'Fixture | painted control', extensions: { KHR_materials_unlit: {} },
        pbrMetallicRoughness: { baseColorFactor: [.02, .4, .18, 1] } },
    ],
    images: [{ bufferView: imageView, mimeType: 'image/png' }],
    textures: [{ source: 0 }],
    meshes: [dim, bright, dim].map((n, i) => ({ primitives: [{ attributes: { POSITION: pos, NORMAL: n, TEXCOORD_0: uv }, material: i === 2 ? 1 : 0 }] })),
    nodes: [
      { name: 'Fixture | gate', mesh: 0, translation: gateOffset },
      { name: 'Fixture | bright', mesh: 1, translation: trans(0) },
      { name: 'Fixture  gate', mesh: 2, translation: trans(1.15) },
      { name: reg.views['reverse-grip'].anchor, translation: anchorPosition, rotation: anchorRotation.toArray() },
    ],
    animations: [cast, reel, pull],
    accessors, bufferViews, buffers: [{ byteLength: pieces.reduce((n, b) => n+b.length, 0) }],
  };
  let text = Buffer.from(JSON.stringify(json));
  text = Buffer.concat([text, Buffer.alloc((4 - text.length % 4) % 4, 32)]);
  const bin = Buffer.concat(pieces);
  const header = Buffer.alloc(12);
  [0x46546c67, 2, 28 + text.length + bin.length].forEach((n, i) => header.writeUInt32LE(n, i * 4));
  const chunk = (type, bytes) => {
    const h = Buffer.alloc(8);
    h.writeUInt32LE(bytes.length); h.writeUInt32LE(type, 4);
    return Buffer.concat([h, bytes]);
  };
  return Buffer.concat([header, chunk(0x4e4f534a, text), chunk(0x004e4942, bin)]);
}
