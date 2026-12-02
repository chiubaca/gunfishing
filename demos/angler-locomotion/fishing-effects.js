import * as THREE from 'three';
import { landing, waterY } from './river-field.js';

const paint = (color) => new THREE.MeshBasicMaterial({ color, fog: false });
const ease = THREE.MathUtils.smoothstep;
export const splashPoint = new THREE.Vector3(-23.9, waterY, landing.z - .95);

export function makeFishingEffects(scene) {
  const group = new THREE.Group();
  scene.add(group);
  const points = new THREE.BufferAttribute(new Float32Array(21 * 3), 3).setUsage(THREE.DynamicDrawUsage);
  const line = new THREE.Line(new THREE.BufferGeometry().setAttribute('position', points),
    new THREE.LineBasicMaterial({ color: 0xffeed1, fog: false }));
  line.frustumCulled = false;
  group.add(line);

  const float = new THREE.Group();
  const piece = (parent, geometry, color, x, y, z) => {
    const mesh = new THREE.Mesh(geometry, paint(color));
    mesh.position.set(x, y, z);
    parent.add(mesh);
    return mesh;
  };
  piece(float, new THREE.SphereGeometry(.19, 10, 6), 0x9c4347, 0, .06, 0).scale.y = .8;
  piece(float, new THREE.SphereGeometry(.155, 10, 6), 0xff895b, 0, .135, 0).scale.y = .66;
  piece(float, new THREE.CylinderGeometry(.038, .045, .24, 7), 0xfff3c8, 0, .26, 0);
  group.add(float);

  const ringGeo = new THREE.RingGeometry(.88, 1, 32).rotateX(-Math.PI / 2);
  const ripples = Array.from({ length: 3 }, () => {
    const mesh = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({
      color: 0xc6eee0, transparent: true, depthWrite: false, fog: false,
    }));
    group.add(mesh);
    return mesh;
  });
  const droplets = Array.from({ length: 7 }, () =>
    piece(group, new THREE.OctahedronGeometry(.095), 0xc6eee0, 0, 0, 0));

  const catchFish = new THREE.Group();
  piece(catchFish, new THREE.IcosahedronGeometry(.41, 0), 0x38877e, 0, 0, 0).scale.set(1.59, .78, .66);
  piece(catchFish, new THREE.IcosahedronGeometry(.31, 0), 0xe0bf73, .12, -.061, 0).scale.set(1.33, .72, .87);
  piece(catchFish, new THREE.OctahedronGeometry(.31), 0x4caea2, -.56, 0, 0).scale.set(.61, 1, .38);
  piece(catchFish, new THREE.OctahedronGeometry(.19), 0x26665f, -.08, .24, 0).scale.set(.66, .62, .38);
  for (const side of [-1, 1]) {
    piece(catchFish, new THREE.SphereGeometry(.075, 8, 5), 0xffe7ae, .28, .075, side * .17);
    piece(catchFish, new THREE.SphereGeometry(.038, 8, 5), 0x213b37, .304, .079, side * .216);
  }
  group.add(catchFish);

  const origin = new THREE.Vector3();
  const end = new THREE.Vector3();
  const point = new THREE.Vector3();
  const water = new THREE.Vector3();
  const prize = new THREE.Vector3(landing.x + .28, .65, landing.z + 1.24);
  let celebration = 0;

  function update({ state, age, tip, reel }) {
    const inWater = ['waiting', 'bite', 'pull', 'reel'].includes(state);
    const flying = state === 'flight';
    const landingFish = state === 'landing';
    const onLine = inWater || flying || landingFish;
    line.visible = onLine;
    float.visible = inWater || flying;
    catchFish.visible = landingFish || celebration > 0;

    // Reel in across open water to the end of the dock before the fish hops ashore.
    water.copy(splashPoint);
    water.x += 2.25 * reel;
    water.z += .52 * reel;
    if (flying) {
      const t = Math.min(1, age / .85);
      end.lerpVectors(origin, splashPoint, t);
      end.y += 3.9 * t * (1 - t);
    } else if (landingFish) {
      const t = ease(age, 0, .74);
      end.lerpVectors(water, prize, t);
      end.y += 8.2 * t * (1 - t);
    } else {
      end.copy(water);
      const bite = state === 'bite' || state === 'pull';
      end.y += Math.sin(age * (bite ? 23 : 4)) * (bite ? .16 : .04);
      if (bite) end.z += Math.sin(age * 19) * .19;
    }
    if (onLine) {
      float.position.copy(end);
      float.rotation.z = state === 'bite' ? Math.sin(age * 23) * .55 : -.09;
      for (let i = 0; i < points.count; i++) {
        const t = i / (points.count - 1);
        point.lerpVectors(tip, end, t);
        point.y -= Math.sin(Math.PI * t) * (flying ? .38 : state === 'pull' ? .04 : .24);
        points.setXYZ(i, point.x, point.y, point.z);
      }
      points.needsUpdate = true;
    }

    ripples.forEach((ring, index) => {
      ring.visible = inWater && (state !== 'waiting' || index < 2);
      if (!ring.visible) return;
      const urgent = state === 'bite' || state === 'pull';
      const wave = (age * (urgent ? 1.9 : .94) + index / 3) % 1;
      ring.position.set(water.x, waterY + .023 + index * .001, end.z);
      ring.scale.setScalar(.17 + wave * (urgent ? 1.15 : .79));
      ring.material.color.setHex(urgent ? 0xffd477 : 0xc6eee0);
      ring.material.opacity = (1 - wave) * (urgent ? .95 : .63);
    });
    droplets.forEach((drop, i) => {
      drop.visible = state === 'waiting' && age < .48;
      if (!drop.visible) return;
      const t = age / .48;
      const theta = i * 2.39996;
      drop.position.copy(splashPoint).addScaledVector(point.set(Math.cos(theta), 0, Math.sin(theta)), t * .79);
      drop.position.y += 2.9 * t * (1 - t);
      drop.scale.setScalar(1 - t * .7);
    });
    if (catchFish.visible) {
      catchFish.position.copy(landingFish ? end : prize);
      catchFish.position.y += landingFish ? .16 : .18 + Math.sin(celebration * 7) * .11;
      catchFish.rotation.set(0, landingFish ? age * 7 : -.25 + Math.sin(celebration * 2) * .19, .12);
      catchFish.scale.setScalar(1.13);
    }
  }

  return {
    release(tip) { origin.copy(tip); },
    tick(dt) { celebration = Math.max(0, celebration - dt); },
    celebrate() { celebration = 2.9; },
    clear() { celebration = 0; },
    update,
    floatPosition: float.position,
  };
}
