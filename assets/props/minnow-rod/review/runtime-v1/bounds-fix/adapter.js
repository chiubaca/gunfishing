// Appended to the unchanged harness module in the private test page only.
import { installAnimatedSkinBounds } from '/assets/characters/angler-minnow-fishing/runtime/three/animated-skin-bounds.js';

let bounds, pivot, active, raster, timing;
const renderOriginal = renderer.render.bind(renderer);
renderer.render = (world, camera) => {
  if (!active) return renderOriginal(world, camera);
  const skins = state.meshes.filter(row => row.object.isSkinnedMesh).map(row => row.object);
  const flags = active === 'reference' ? skins.map(o => o.frustumCulled) : null;
  try {
    if (flags) skins.forEach(o => { o.frustumCulled = false; });
    const start = performance.now();
    if (active === 'fixed') bounds.update();
    timing = performance.now() - start;
    renderOriginal(world, camera);
    const gl = renderer.getContext();
    raster = new Uint8Array(gl.drawingBufferWidth * gl.drawingBufferHeight * 4);
    gl.readPixels(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight, gl.RGBA, gl.UNSIGNED_BYTE, raster);
  } finally {
    if (flags) skins.forEach((o,i) => { o.frustumCulled = flags[i]; });
  }
};

function take(variant, args, png) {
  active = variant;
  try {
    const result = capture({ ...args, png });
    if (result.errors.length) throw Error(result.errors.join('; '));
    return { image: raster, meta: { calls: result.drawCalls, triangles: result.renderedTriangles,
      coverage: result.covered, updateMs: timing, png: result.png } };
  } finally {
    active = null;
  }
}

function diff(a,b) {
  let pixels = 0, alphaPixels = 0, zeroAlphaMismatch = 0, maxChannel = 0, overTwo = 0;
  for (let i=0; i<a.length; i+=4) {
    let m = 0;
    for (let k=0; k<4; k++) m = Math.max(m, Math.abs(a[i+k]-b[i+k]));
    if (m) pixels++;
    if (m>2) overTwo++;
    if (a[i+3]!==b[i+3]) alphaPixels++;
    if ((!a[i+3])!==(!b[i+3])) zeroAlphaMismatch++;
    maxChannel = Math.max(maxChannel,m);
  }
  return { pixels, alphaPixels, zeroAlphaMismatch, maxChannel, overTwo };
}

window.boundsRegression = {
  init() {
    // Keep an identity parent from the start, to exercise moving-parent
    // transforms later without touching any camera registration.
    pivot = new T.Group();
    scene.add(pivot);
    pivot.add(state.root);
    return state.meshes.filter(m=>m.object.isSkinnedMesh).length;
  },
  place({ position, rotation, scale }) {
    pivot.position.fromArray(position);
    pivot.rotation.set(...rotation);
    pivot.scale.fromArray(scale);
    pivot.updateMatrixWorld(true);
  },
  run({ baseline, screenshot, ...args }) {
    let before;
    if (baseline) {
      // The default measurements keep the first render's cached sphere even
      // though the fixed path temporarily installs current bounds.
      bounds?.dispose();
      before = take('baseline', args, screenshot);
      bounds = installAnimatedSkinBounds(state.root);
    } else {
      bounds ??= installAnimatedSkinBounds(state.root);
    }
    const fixed = take('fixed', args, screenshot), reference = take('reference', args, screenshot);
    return { after: fixed.meta, reference: reference.meta, before: before?.meta,
      afterDiff: diff(fixed.image,reference.image),
      beforeDiff: before ? diff(before.image,reference.image) : null };
  },
  benchmark(repeats) {
    bounds ??= installAnimatedSkinBounds(state.root);
    // Synthetic timing loop on actual candidate poses. No readback, render,
    // capture bookkeeping or animation time included in updateMs.
    const measurements = [];
    for(let i=0; i<repeats+30; i++) {
      seek('Pull', ((i*23)%59)/24);
      const t = performance.now();
      bounds.update();
      if(i>=30) measurements.push(performance.now()-t);
    }
    return measurements;
  },
};
