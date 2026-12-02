import * as THREE from 'three';

export const bounds = { x: 15, z: 17 };
export const landing = { x: -13.85, z: -.8, radius: 1.13 };
export const waterY = -.47;

export function addRiverField(scene) {
  const field = new THREE.Group();
  scene.add(field);
  const palette = new Map();
  const paint = (color) => {
    if (!palette.has(color)) palette.set(color, new THREE.MeshBasicMaterial({ color }));
    return palette.get(color);
  };
  const boxGeometry = new THREE.BoxGeometry();
  const batches = new Map();
  const stamp = new THREE.Object3D();
  const box = (x, y, z, w, h, d, colors, yaw = 0) => {
    if (!batches.has(colors)) batches.set(colors, []);
    stamp.position.set(x, y, z);
    stamp.scale.set(w, h, d);
    stamp.rotation.y = yaw;
    stamp.updateMatrix();
    batches.get(colors).push(stamp.matrix.clone());
  };
  const flat = (vertices, y, color) => {
    const shape = new THREE.Shape(vertices.map(([x, z]) => new THREE.Vector2(x, -z)));
    const mesh = new THREE.Mesh(new THREE.ShapeGeometry(shape), paint(color));
    mesh.rotation.x = -Math.PI / 2;
    mesh.position.y = y;
    field.add(mesh);
    return mesh;
  };
  const rectangle = (x, y, z, w, d, color) => box(x, y - .005, z, w, .01, d, color);
  let seed = 381;
  const random = () => ((seed = (1664525 * seed + 1013904223) >>> 0) / 4294967296);
  const pick = (list) => list[Math.floor(random() * list.length)];
  const wood = [0xa27755, 0x865c43, 0xc69a66, 0x664d3c, 0xb58761, 0x916d52];

  // The water and shoreline are drawn as large flat colour shapes, not surface noise.
  rectangle(0, waterY, -15, 200, 185, 0x529697);
  flat([[-38, -72], [-43, -34], [-40, -12], [-44, 5], [-40, 32], [-97, 48], [-95, -79]], -.35, 0x769a77);
  const bank = [
    [-17.5, 32], [-19.6, 22], [-17.9, 13], [-19.6, 5], [-19, -5], [-20.3, -14],
    [-21.8, -24], [-19.1, -37], [-25, -53]
  ];
  const land = (offset, y, color) => flat([
    ...bank.map(([x, z]) => [x + offset, z]), [68, -60], [68, 42], [-6, 44]
  ], y, color);
  land(-1.45, -.32, 0x76b7ad);
  land(-.65, -.17, 0xc0ad7d);
  land(0, -.10, 0x86a572);
  flat([[-15.9, -17.8], [-14.5, -18.8], [10.9, -18.7], [15.7, -17.7],
    [16, -11], [15.9, 16.9], [14.7, 18.2], [-13.7, 18.5], [-16.1, 17.5]], 0, 0xcabb92);
  flat([[-16, -16], [-13.5, -17.55], [12.9, -17.7], [15.5, -16.3], [15.7, 14],
    [13.2, 17.6], [-14.7, 17.9], [-15.7, 16.6]], .006, 0xd9c89e);

  // Small chalk dashes exactly 2 units apart show translation without a competing grid.
  for (const x of [-12, -8, -4, 0, 4, 8, 12]) {
    for (let z = -16; z <= 16; z += 2) {
      if (x === 0 && z === 0) continue;
      rectangle(x, .014, z, z % 4 ? .27 : .52, .075, z % 4 ? 0xf1e4c1 : 0xf8ecc9);
    }
  }
  // Paired dashes on the inner lane frame the starting circle without crowding the boots.
  for (const x of [-2.7, 2.7]) {
    for (let z = -14; z <= 14; z += 2) rectangle(x, .014, z, .07, 1.12, 0xe8dab4);
  }
  for (const x of [-bounds.x, bounds.x]) {
    rectangle(x, .014, 0, .077, 34, 0xb19f76);
    for (let z = -16; z <= 16; z += 2) rectangle(x, .018, z, .29, .1, 0xf9e9c1);
  }
  for (const z of [-bounds.z, bounds.z]) {
    rectangle(0, .014, z, 30, .077, 0xb19f76);
    for (let x = -14; x <= 14; x += 2) rectangle(x, .018, z, .1, .29, 0xf9e9c1);
  }
  const startRing = new THREE.Mesh(new THREE.RingGeometry(1.23, 1.32, 36), paint(0xfcf0cd));
  startRing.rotation.x = -Math.PI / 2;
  startRing.position.y = .015;
  field.add(startRing);
  for (const [x, z, w, d] of [[0, -1.62, .08, .38], [0, 1.62, .08, .38], [1.62, 0, .38, .08], [-1.62, 0, .38, .08]]) {
    rectangle(x, .016, z, w, d, 0xf8ecc9);
  }

  for (let i = 0; i < 63; i++) {
    const x = -37 + random() * 15;
    const z = -49 + random() * 81;
    const w = .25 + random() * 1.9;
    flat([[x, z], [x + w * .84, z - .045], [x + w, z], [x + w * .1, z + .045]], -.44,
      pick([0x78b6b2, 0x8bc5be, 0x64a8a6]));
  }
  // A landing and striped field stakes signal the playable edge without tall walls.
  for (let i = 0; i < 10; i++) {
    box(-17.1 - i * .55, .06, -.8, .53, .22, 2.8, wood);
  }
  for (const x of [-17.35, -21.8]) for (const z of [-2.02, .4]) {
    box(x, .18, z, .29, 1.24, .29, wood);
    box(x, .69, z, .32, .16, .32, 0xf0d9aa);
  }
  // Painted casting mark and short approach strip, all on the playable bank.
  const mark = new THREE.Mesh(new THREE.RingGeometry(.94, 1.1, 40), paint(0x436e60));
  mark.rotation.x = -Math.PI / 2;
  mark.position.set(landing.x, .024, landing.z);
  field.add(mark);
  for (const x of [-11.7, -10.85, -10]) {
    flat([[x - .41, landing.z], [x + .14, landing.z - .31], [x + .04, landing.z],
      [x + .14, landing.z + .31]], .022, 0x527d6a);
  }
  box(-16.3, .59, -4.1, .23, 1.38, .23, wood);
  box(-16.3, 1.16, -4.1, 1.25, .55, .15, 0x527d6a, .6);
  box(-16.25, 1.16, -4.04, .27, .27, .025, 0xffe2a3, .6);
  for (const [x, z] of [[-15.65, -12], [-15.65, 0], [-15.65, 12], [15.65, -12], [15.65, 0],
    [15.65, 12], [-11, -17.7], [0, -17.7], [11, -17.7], [-11, 17.7], [0, 17.7], [11, 17.7]]) {
    box(x, .33, z, .19, .8, .19, wood, .08);
    box(x, .69, z, .22, .15, .22, 0xffe2a3, .08);
  }

  // Angular cut-paper silhouettes. Assign faces from their normals for simple, hard-edged shading.
  const facetedPaint = new THREE.MeshBasicMaterial({ vertexColors: true });
  const facets = (geometry, colors) => {
    const g = geometry.index ? geometry.toNonIndexed() : geometry;
    const normal = g.attributes.normal;
    const faceColors = colors.map((c) => new THREE.Color(c));
    const vertexColors = new Float32Array(normal.count * 3);
    for (let i = 0; i < normal.count; i += 3) {
      const nx = (normal.getX(i) + normal.getX(i + 1) + normal.getX(i + 2)) / 3;
      const nz = (normal.getZ(i) + normal.getZ(i + 1) + normal.getZ(i + 2)) / 3;
      const side = nx * .65 + normal.getY(i) * .68 + nz * .47;
      const color = faceColors[side > .43 ? 0 : side > -.02 ? 1 : 2];
      for (let j = i; j < i + 3; j++) color.toArray(vertexColors, j * 3);
    }
    g.setAttribute('color', new THREE.BufferAttribute(vertexColors, 3));
    return g;
  };
  const rock = facets(new THREE.IcosahedronGeometry(1), [0x9baaa0, 0x819188, 0x6c8078]);
  const bush = facets(new THREE.IcosahedronGeometry(1), [0x91b77a, 0x789e72, 0x678d68]);
  const pine = facets(new THREE.ConeGeometry(1, 1, 6, 1), [0x7cab79, 0x60946d, 0x4f8066]);
  const piece = (geo, x, y, z, sx, sy, sz, yaw) => {
    const mesh = new THREE.Mesh(geo, facetedPaint);
    mesh.position.set(x, y, z);
    mesh.scale.set(sx, sy, sz);
    mesh.rotation.y = yaw;
    field.add(mesh);
  };
  for (let i = 0; i < 37; i++) {
    const z = -29 + i * 1.66;
    const x = -16.5 - random() * 1.22;
    const r = .4 + random() * .8;
    if (z > -3 && z < 2) continue; // keep the dock opening clear
    piece(i % 3 === 0 ? bush : rock, x, .02, z, r, r * .65, r * .85, random() * 6);
  }
  for (const [x, z, h] of [[-14, -21, 5], [-11, -24, 6.5], [-17, -24, 4.5], [-5, -25, 4.4], [2, -24, 6],
    [6, -27, 4.5], [14, -23, 5.6], [19, -20, 6], [20, -15, 3.6], [22, -5, 5.4], [23, 8, 5],
    [-17, 16, 3.8], [-19, 22, 4.5], [-13, 24, 5.6], [3, 24, 4.6], [19, 22, 6.7],
    [-44, -17, 8], [-43, -13, 5], [-47, -5, 7], [-44, 7, 5], [-47, 14, 8], [-47, 17, 7], [-49, -27, 9]]) {
    box(x, h * .14 - .1, z, .35, h * .36, .35, wood);
    piece(pine, x, h * .52, z, h * .28, h * .63, h * .26, .16);
    piece(pine, x, h * .77, z, h * .21, h * .57, h * .2, .16);
  }
  for (let i = 0; i < 29; i++) {
    const x = -15.5 + random() * 35;
    const z = (i % 3 === 0 ? 1 : -1) * (19 + random() * 4);
    const s = .45 + random() * 1.25;
    piece(i % 4 ? bush : rock, x, .04, z, s, s * .55, s * .7, random() * 6);
  }
  for (const [colors, matrices] of batches) {
    const material = Array.isArray(colors) ? colors.map(paint) : paint(colors);
    const mesh = new THREE.InstancedMesh(boxGeometry, material, matrices.length);
    matrices.forEach((matrix, i) => mesh.setMatrixAt(i, matrix));
    field.add(mesh);
  }
}
