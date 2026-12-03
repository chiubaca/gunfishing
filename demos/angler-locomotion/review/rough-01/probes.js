import { Vector3 } from 'three';

const sides = ['L', 'R'];
const groundBand = .03;
const vec = new Vector3();
const round = (v) => +v.toFixed(6);
const xyz = (v) => v.toArray().map(round);
const boneNames = ['hips', 'head', ...sides.flatMap((side) =>
  ['foot', 'hand', 'forearm', 'digit2'].map((name) => `${name}${side}`))];

function samples(model) {
  const selections = { sole: { L: [], R: [] }, boot: { L: [], R: [] }, glove: [], waist: [] };
  const seen = new Map();
  model.traverse((mesh) => {
    if (!mesh.isSkinnedMesh) return;
    const { position, skinIndex, skinWeight } = mesh.geometry.attributes;
    for (let i = 0; i < position.count; i++) {
      const components = ['getX', 'getY', 'getZ', 'getW'];
      const weights = components.map((get) => skinWeight[get](i));
      const names = components.map((get) => mesh.skeleton.bones[skinIndex[get](i)]?.name);
      const name = names[weights.indexOf(Math.max(...weights))];
      const side = name.slice(-1);
      const y = position.getY(i);
      const add = (list) => {
        // UV/normal seams frequently repeat identical sampled points and influences.
        if (!seen.has(list)) seen.set(list, new Set());
        const key = [mesh.id, ...xyz(vec.fromBufferAttribute(position, i)),
          ...names.map((n, j) => weights[j] ? `${n}:${round(weights[j])}` : '')].join('/');
        if (seen.get(list).has(key)) return;
        seen.get(list).add(key);
        list.push([mesh, i]);
      };
      if (/^foot[LR]$/.test(name)) {
        if (y <= .18) add(selections.sole[side]);
        if (y <= .65) add(selections.boot[side]);
      }
      if (/^(hand|digit\d|thumb)[LR]$/.test(name)) add(selections.glove);
      if ((/^hips$|^belt_cloth$|^thigh[LR]$/.test(name)) && y >= 1.08 && y <= 2.16) add(selections.waist);
    }
  });
  if ([...Object.values(selections.sole), ...Object.values(selections.boot), selections.glove, selections.waist]
    .some((list) => list.length < 10)) throw Error('Incomplete skinned contact/clearance probes');
  return selections;
}

const deform = (list) => list.map(([mesh, index]) => {
  mesh.getVertexPosition(index, vec);
  return vec.applyMatrix4(mesh.matrixWorld).clone();
});

function closest(a, b) {
  // Approximate surface separation: closest vertex pair, capped at .12 u.
  // This is a triage heuristic, not a signed mesh-intersection test.
  const cell = .12;
  const coord = (v) => [v.x, v.y, v.z].map((n) => Math.floor(n / cell));
  const bins = new Map();
  for (const v of b) {
    const key = coord(v).join(',');
    if (!bins.has(key)) bins.set(key, []);
    bins.get(key).push(v);
  }
  let best;
  let min = cell ** 2;
  for (const v of a) {
    const [x, y, z] = coord(v);
    for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) for (let dz = -1; dz <= 1; dz++) {
      const bin = bins.get(`${x + dx},${y + dy},${z + dz}`);
      if (!bin) continue;
      for (const q of bin) {
        const d = v.distanceToSquared(q);
        if (d < min) { min = d; best = [v, q]; }
      }
    }
  }
  return best ? { distance: round(Math.sqrt(min)), center: best[0].clone().lerp(best[1], .5) } : null;
}

export function makeProbes({ model, motionRoot, camera, view, fishing }) {
  const { sole, boot, glove, waist } = samples(model);
  let previous;
  const project = (point) => {
    const p = point.clone().project(camera);
    return [Math.round((p.x + 1) * .5 * view.clientWidth), Math.round((1 - p.y) * .5 * view.clientHeight)];
  };
  return ({ tick, contacts, weights, desiredWeights, phase, movingWeight, rest, cycles, keys }) => {
    motionRoot.updateMatrixWorld(true);
    const { model: castModel, ...fish } = fishing.review();
    const drawn = fish.state === 'idle' ? model : castModel;
    const row = {
      tick, keys: [...keys], root: xyz(motionRoot.position), yaw: round(motionRoot.rotation.y),
      camera: { xyz: xyz(camera.position), q: camera.quaternion.toArray().map(round), fov: round(camera.fov) },
      phase: round(phase), movingWeight: round(movingWeight), weights: weights.map(round), desiredWeights: [...desiredWeights],
      rest: { clip: rest.getClip().name, time: round(rest.time), duration: rest.getClip().duration },
      clipTimes: cycles.map((cycle) => round(cycle.time)), speedHud: +document.querySelector('#speed').textContent,
      gaitHud: document.querySelector('#gait').textContent,
      fish, model: drawn === model ? 'locomotion' : 'fishing',
    };
    if (fish.state === 'flight' || fish.state === 'waiting') row.release = window.__release;
    if (!contacts) {
      row.bones = Object.fromEntries(boneNames.map((name) => {
        const node = drawn.getObjectByName(name);
        const p = node.getWorldPosition(new Vector3());
        return [name, { world: xyz(p), rootLocal: xyz(motionRoot.worldToLocal(p)) }];
      }));
      return row;
    }
    if (drawn !== model) {
      previous = undefined;
      return row;
    }
    row.feet = {};
    const feet = {};
    for (const side of sides) {
      const points = feet[side] = deform(sole[side]);
      const lowest = points.reduce((a, b) => a.y < b.y ? a : b);
      const prior = previous?.tick === tick - 1 ? previous.feet[side] : null;
      let index = -1;
      if (prior) for (let i = 0; i < points.length; i++) {
        if (Math.abs(points[i].y) <= groundBand && Math.abs(prior[i].y) <= groundBand &&
          (index < 0 || Math.abs(points[i].y) + Math.abs(prior[i].y) < Math.abs(points[index].y) + Math.abs(prior[index].y))) index = i;
      }
      row.feet[side] = {
        low: xyz(lowest),
        // Same material point at both ticks; never subtract two independent minima.
        contactPair: index < 0 ? null : { vertex: sole[side][index][1], from: xyz(prior[index]), to: xyz(points[index]) },
        px: project(lowest),
      };
    }
    previous = { feet, tick };
    if (tick % 2 === 0) {
      const px = (pair) => pair && { distance: pair.distance, px: project(pair.center) };
      row.near = { boots: px(closest(deform(boot.L), deform(boot.R))), handWaist: px(closest(deform(glove), deform(waist))) };
    }
    return row;
  };
}
