/**
 * Keep r164's per-SkinnedMesh culling sphere current for one character.
 * Call update() once after each pose/world transform change, before rendering.
 * Nothing hooks the renderer, changes animation, or opts meshes out of culling.
 */
export function installAnimatedSkinBounds(root, { padding = 1e-4 } = {}) {
  if (!root?.isObject3D || !Number.isFinite(padding) || padding < 0) {
    throw new TypeError('Expected a character Object3D and non-negative local padding');
  }
  const nodes = new Set();
  root.traverse(object => nodes.add(object));
  const entries = [];
  for (const mesh of nodes) {
    if (!mesh.isSkinnedMesh) continue;
    if (!mesh.skeleton?.bones.every(bone => nodes.has(bone))) {
      throw new Error('Bounds root must contain the skinned mesh and all of its bones');
    }
    entries.push({ mesh, original: mesh.boundingSphere, installed: null });
  }
  if (!entries.length) throw new Error('No skinned meshes below the bounds root');

  let disposed = false;
  return {
    meshCount: entries.length,
    update() {
      if (disposed) throw new Error('Animated skin bounds already disposed');
      // updateWorldMatrix() on a SkinnedMesh bypasses its r164
      // updateMatrixWorld() override (attached bind inverse). Use it only
      // above the character, and traverse the character with the override.
      root.parent?.updateWorldMatrix(true, false);
      root.updateMatrixWorld(true);
      for (const entry of entries) {
        const { mesh } = entry;
        if (!mesh.frustumCulled) continue;
        mesh.boundingSphere = entry.installed;
        mesh.computeBoundingSphere(); // Current morphed + skinned positions, mesh-local.
        entry.installed = mesh.boundingSphere;
        const { center, radius } = entry.installed;
        if (!Number.isFinite(radius) || radius < 0 ||
            !Number.isFinite(center.x) || !Number.isFinite(center.y) || !Number.isFinite(center.z)) {
          throw new Error(`Invalid animated bounds for ${mesh.name || mesh.uuid}`);
        }
        // Sphere.applyMatrix4 in r164 scales by the largest column length.
        // Rotated nodes under a nonuniformly scaled ancestor can introduce
        // shear. The maximum absolute row sum of AᵀA bounds its top eigenvalue,
        // so compensate conservatively when matrixWorld is sheared.
        const a = mesh.matrixWorld.elements;
        const dot = (i, j) => a[i]*a[j] + a[i+1]*a[j+1] + a[i+2]*a[j+2];
        const xx = dot(0,0), yy = dot(4,4), zz = dot(8,8);
        const xy = Math.abs(dot(0,4)), xz = Math.abs(dot(0,8)), yz = Math.abs(dot(4,8));
        const diagonal = Math.max(xx, yy, zz);
        const upper = Math.max(xx+xy+xz, yy+xy+yz, zz+xz+yz);
        entry.installed.radius = (radius + padding) * (diagonal > 0 ? Math.sqrt(upper/diagonal) : 1);
      }
    },
    dispose() {
      if (disposed) return;
      for (const { mesh, original, installed } of entries) {
        if (installed && mesh.boundingSphere === installed) mesh.boundingSphere = original;
      }
      disposed = true;
    },
  };
}
