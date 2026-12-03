"""Coupled distal sock/shin construction on the locked Rough 01 pair."""
import importlib.util
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REVIEW = HERE.parents[1]
GARMENT = REVIEW / "garment-01/candidate"


def reference(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prior = reference("garment_delta", GARMENT / "delta.py")
sys.path.insert(0, str(GARMENT))
diag = reference("garment_probe", GARMENT / "probe.py")
BASE, SHA, Z_UP, GLB = prior.BASE, prior.SHA, prior.Z_UP, prior.GLB
parts, side, digest = prior.parts, prior.side, prior.digest
STEM = HERE / "angler-ankle-01"

# Distal ring endpoints are fitted together, not weighted independently.
# x/y are shrink factors around the ring's *own* center; dz is in Blender units.
FIT = {"sock": (32, 1., 1., 0.), "skin": (96, .84, .86, -.028)}


def kind(name):
    return "sock" if name.startswith("Sock •") else "skin" if name.startswith("Leg •") else None


def fitted(name, p, fit=FIT):
    k = kind(name)
    first, sx, sy, dz = fit[k]
    r = np.array(p, dtype=np.float32)
    rest = r[first:]
    assert len(rest) == 16 and np.ptp(rest[:, 2]) == 0
    center = (rest.max(axis=0) + rest.min(axis=0)) * .5
    for a, factor in enumerate((sx, sy)):
        if factor != 1.:
            rest[:, a] = center[a] + (rest[:, a] - center[a]) * factor
    if dz:
        rest[:, 2] += dz
    return r


def install():
    ctrl = prior.locked()
    bpy.ops.wm.open_mainfile(filepath=str(BASE.with_suffix(".blend")), load_ui=False)
    bpy.context.preferences.filepaths.save_version = 0
    assert not any(STEM.with_suffix(ext).resolve() == BASE.with_suffix(ext).resolve() for ext in SHA)
    rt, before = (GLB(ctrl[".glb"]) for _ in range(2))
    conversion = Z_UP.inverted()
    changed, touched = {}, {}

    def update(access, rows, value):
        ar = rt.access(access)
        r = np.asarray(value, dtype=ar.dtype)
        expected = touched.setdefault(access, set())
        mask = np.any(ar[rows] != r, axis=1)
        if mask.any():
            assert mask.all() and not expected.intersection(rows), (access, rows, ar[rows], r)
            ar[rows] = r
            expected.update(rows)
        return bool(mask.any())

    for o in parts():
        k = kind(o.name)
        if not k:
            continue
        first = FIT[k][0]
        assert o.matrix_world.is_identity and len(o.data.vertices) == first + 16
        slots, _ = rt.match(o)
        a = rt.group(o)["attributes"]
        s = side(o)
        shin = o.vertex_groups["shin." + s]
        assert not o.vertex_groups.get("foot." + s)
        foot = o.vertex_groups.new(name="foot." + s)
        positions = fitted(o.name, [v.co for v in o.data.vertices])
        changes = changed[o.name] = []
        for i in range(first, first + 16):
            v = o.data.vertices[i]
            assert len(v.groups) == 1 and v.groups[0].group == shin.index and v.groups[0].weight == 1.
            old = tuple(v.co)
            v.co = Vector(positions[i])
            shin.remove([i])
            foot.add([i], 1., "REPLACE")
            rows = slots[i]
            delta = {"POSITION": conversion @ v.co, "JOINTS_0": [rt.index[foot.name], 0, 0, 0],
                     "WEIGHTS_0": [1., 0., 0., 0.]}
            attrs = {n: a[n] for n, val in delta.items() if update(a[n], rows, val)}
            assert "JOINTS_0" in attrs and (("POSITION" in attrs) == (old != tuple(v.co))), (i, attrs)
            changes.append({"vertex": i, "glb_rows": rows, "attrs": attrs,
                            "before": {"position": old, "weights": {shin.name: 1.}},
                            "after": {"position": tuple(v.co), "weights": {foot.name: 1.}}})
        o.data.update()

    assert len(changed) == 4
    spans = set()
    edits = {}
    for i, ids in touched.items():
        b, ar = before.access(i), rt.access(i)
        assert set(np.flatnonzero(np.any(b != ar, axis=1))) == ids
        if not ids:
            continue
        acc = rt.doc["accessors"][i]
        view = rt.doc["bufferViews"][acc["bufferView"]]
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = ar.dtype.itemsize * ar.shape[1]
        spans.update(k for r in ids for k in range(start + r * stride, start + (r + 1) * stride))
        for key, fn in (("min", np.min), ("max", np.max)):
            if key in acc:
                assert np.allclose(fn(ar, axis=0), acc[key], rtol=0, atol=1e-7)
        edits[i] = sorted(ids)
    diff = {i for i, (b, a) in enumerate(zip(before.buf, rt.buf)) if b != a}
    assert diff and diff <= spans
    bpy.ops.wm.save_as_mainfile(filepath=str(STEM.with_suffix(".blend")), compress=True)
    STEM.with_suffix(".glb").write_bytes(rt.serialize())
    payload = {"locked": SHA, "fit": FIT, "changed": changed,
               "sha": {ext: digest(STEM.with_suffix(ext).read_bytes()) for ext in SHA},
               "export_diff": {"changed_bytes": len(diff), "changed_accessor_rows": edits, "json_chunk_identical": True}}
    STEM.with_suffix(".json").write_text(json.dumps(payload, indent=2) + "\n")


if __name__ == "__main__":
    install()
