# Three.js r164 animated skin bounds

Use `animated-skin-bounds.js` as a runtime integration helper for the **equipped** character. In Three.js r164, `SkinnedMesh.boundingSphere` can be cached from an earlier pose. In the frozen diagnostic pair, this culled the Angler’s eye and hair in the moving Pull close-up. This helper updates the culling spheres; it does **not** adjust animation, the camera, materials, exported bytes, or occlusion.

```js
import { AnimationMixer } from 'three';
import { installAnimatedSkinBounds } from './animated-skin-bounds.js';

const character = gltf.scene; // Already loaded by GLTFLoader; contains meshes and joints.
movingParent.add(character);
const mixer = new AnimationMixer(character);
const skinBounds = installAnimatedSkinBounds(character);

function draw(dt) {
  mixer.update(dt); // Or set the action time and call mixer.update(0).
  // Apply IK, morphs, character placement and ancestor transforms here, if any.
  skinBounds.update();
  // Update a character-relative camera from the now-current transforms, if needed.
  renderer.render(scene, camera);
}

// For teardown, before removing/reusing the character:
// skinBounds.dispose();
```

- Install once per equipped instance. The root must contain all skinned meshes it manages and their skeleton bones. Do not install on the static rod-only asset. Reinstall after structural changes (for example, swapping the actual mesh/skeleton instances). Use one helper per root and do not write the same spheres from elsewhere.
- Call `update()` before the **first render** and after every relevant pose, morph, direct seek, clip switch, or world-transform change, including a change to a moving ancestor. Update once, then reuse the bounds for all camera/render passes that see that pose. Frozen characters at unchanged world transforms can skip repeat calls. If your application disables normal matrix updates, it must provide current matrices as usual.
- Only descendant `SkinnedMesh` objects opted into normal frustum culling are updated. The code uses r164’s skinned/morphed CPU vertices in mesh-local space and pads by `0.0001` local units (configurable). It also compensates for shear from rotated nodes under nonuniformly scaled parents. It does not touch rigid meshes or change any object's `frustumCulled` flag. `dispose()` restores previously owned spheres.
- This is the **dynamic** option, not a cached three-clip envelope: it does not depend on sampled extrema of the known clips and does not silently omit future clips, blend states or new seeks. The tradeoff is one CPU vertex scan per managed skinned mesh per updated pose. Profile on target hardware before enabling it at crowd scale. A cheaper precomputed envelope should only be used if it is conservative over the entire supported pose/blend domain, and can fall back to dynamic bounds for uncovered states.
- The helper is for r164’s regular skinning/morph path, not arbitrary vertex shader displacement, instanced deformation, singular world transforms, or controlling cast visibility. Revalidate with the final equipped export and the intended renderer/hardware before integration approval.

See the [frozen diagnostic regression review](../../../../props/minnow-rod/review/runtime-v1/bounds-fix/REPORT.md) for measured overhead and before/after evidence.
