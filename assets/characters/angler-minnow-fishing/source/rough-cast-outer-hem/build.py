"""One private Cast-only outer cuff-lip corrective, from the pinned left-only save."""
from pathlib import Path
import hashlib
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
CONTROL = A / "source/rough-cast-elbow-isolation/left-only.blend"
CONTROL_SHA = "55f0740ea79b96f42c3ed86fa47d2d81dc758efebf6f5dbf5610149b41df6374"
CANDIDATE = HERE / "cast-outer-hem.blend"
SL, ARM = "Sleeve • folded cotton", "Arm • bending loops"
KEY = "Right sleeve — exterior lip approach"
ACTION = "Cast | " + KEY
PROFILE = ((39, 0), (41, 1), (43, 1), (45.75, 0))
# The contiguous exposed 3D sector, not the screen-right side. Entries are
# (travel toward the stock forearm, inward radial ease) in posed world BU.
# The only distal-cap vertex is 88, supported by the exterior ear (87,88,89).
MASK = {63: (.002, .001), 64: (.005, .002),
        75: (.009, .004), 76: (.019, .009),
        88: (.040, .014)}

sys.path.insert(0, str(A / "source/rough-pull-hood-compression"))
from apply_hood import profile


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def world(ob):
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return np.array([tuple(ev.matrix_world @ v.co) for v in ev.data.vertices])


def unit(x):
    return x / np.linalg.norm(x)


def build(out):
    assert not out.exists() and sha(CONTROL) == CONTROL_SHA
    bpy.ops.wm.open_mainfile(filepath=str(CONTROL), load_ui=False)
    s = bpy.data.scenes["02 | Minnow rough motion"]
    bpy.context.window.scene = s
    s.frame_set(42)
    ob, arm = s.objects[SL], s.objects[ARM]
    assert not ob.data.shape_keys and not arm.data.shape_keys and ob.data.users == 1
    assert list(ob.users_scene) == [s] and len(ob.data.vertices) == 96
    assert [(m.name, m.type) for m in ob.modifiers] == [("Deform", "ARMATURE")]
    v = world(ob)
    a = world(arm).reshape(7,12,3).mean(axis=1)
    c = v.reshape(8,12,3).mean(axis=1)
    along = unit(a[4] - a[2])
    axis = unit(c[7] - c[5])
    ids = list(MASK)
    target = []
    for i, (advance, taper) in MASK.items():
        r = v[i] - c[i//12]
        radial = unit(r - axis * (axis @ r))
        target.append(advance * along - taper * radial)
    target = np.asarray(target)
    basis = ob.shape_key_add(name="Basis", from_mix=False)
    k = ob.shape_key_add(name=KEY, from_mix=False)
    rest = np.array([tuple(p.co) for p in basis.data])
    data = rest.copy()
    k.value = 1

    def put(coords):
        k.data.foreach_set("co", np.asarray(coords, dtype=np.float32).ravel())
        ob.data.shape_keys.update_tag()

    jac = []
    for e in np.eye(3):
        data[ids] = rest[ids] + .02 * e
        put(data)
        jac.append((world(ob)[ids] - v[ids]) / .02)
    local_delta = np.linalg.solve(np.stack(jac, axis=-1), target[...,None])[...,0]
    data[ids] = rest[ids] + local_delta
    put(data)
    delta = world(ob) - v
    assert np.max(np.linalg.norm(delta[ids]-target, axis=1)) < 1e-5
    assert not np.any(np.delete(delta, ids, axis=0))
    profile(k, PROFILE)
    ob.data.shape_keys.animation_data.action.name = ACTION
    for i, dl in zip(ids, local_delta):
        print(i, "rest delta", dl.tolist(), "f42 world delta", delta[i].tolist())
    s.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, relative_remap=False)
    assert sha(CONTROL) == CONTROL_SHA
    print("candidate sha256", sha(out), flush=True)


if __name__ == "__main__":
    build(Path(sys.argv[sys.argv.index("--")+1]).resolve() if "--" in sys.argv else CANDIDATE)
