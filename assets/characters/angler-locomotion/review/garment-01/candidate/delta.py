"""Build an independently switchable garment delta from the locked Rough 01 pair.

Blender 4.5, from repo root: blender -b --factory-startup --python-exit-code 1
  --python <this file> -- {A,A2,B,stage control}
"""
import hashlib
import json
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REVIEW = HERE.parents[1]
BASE = REVIEW / "rough-01/candidate/angler-locomotion-rough"
SHA = {
    ".blend": "d8b68782c43014a8b7ff5b6e6676303b5613b5b450fdc87fa49c43cda4cf4421",
    ".glb": "9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b",
}
sys.path.insert(0, str(REVIEW / "rough-01/geometry"))
from audit import Export, GROUPS, Z_UP, side


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def locked():
    raw = {suffix: BASE.with_suffix(suffix).read_bytes() for suffix in SHA}
    for suffix in SHA:
        assert digest(raw[suffix]) == SHA[suffix], suffix
    return raw


class GLB(Export):
    """Use the locked exporter layout; do not regenerate unrelated BIN data."""
    def __init__(self, raw):
        magic, version, total, size, fmt = struct.unpack_from("<4sIII4s", raw)
        assert (magic, version, total, fmt) == (b"glTF", 2, len(raw), b"JSON")
        bin_size, bin_fmt = struct.unpack_from("<I4s", raw, 20 + size)
        assert (bin_size, bin_fmt) == (len(raw) - 28 - size, b"BIN\0")
        self.header = raw[:28 + size]
        self.doc = json.loads(raw[20:20 + size])
        self.buf = bytearray(raw[28 + size:])
        self.nodes = self.doc["nodes"]
        self.joints = self.doc["skins"][0]["joints"]
        self.index = {self.nodes[k]["name"]: i for i, k in enumerate(self.joints)}

    def group(self, obj):
        name = GROUPS[obj.users_collection[0].name[:2]]
        node = next(n for n in self.nodes if n["name"] == name)
        prim, = self.doc["meshes"][node["mesh"]]["primitives"]
        assert node["skin"] == 0 and not {"rotation", "translation", "scale", "matrix"} & node.keys()
        return prim

    def serialize(self):
        assert self.doc == json.loads(self.header[20:-8])
        return self.header + bytes(self.buf)

    def match(self, obj):
        prim = self.group(obj)
        p, j, w = (self.access(prim["attributes"][key]) for key in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
        y_up = Z_UP.inverted()
        p_ids = self.access(prim["indices"]).reshape(-1, 3)
        rows = []
        for v in obj.data.vertices:
            dv = np.array(y_up @ (obj.matrix_world @ v.co))
            expected = {self.index[obj.vertex_groups[g.group].name]: g.weight for g in v.groups if g.weight > 1e-7}
            found = []
            for i in np.flatnonzero(np.linalg.norm(p - dv, axis=1) < .000002):
                actual = {int(k): float(a) for k, a in zip(j[i], w[i]) if a > 1e-7}
                if actual.keys() == expected.keys() and all(abs(actual[k] - expected[k]) < .000002 for k in actual):
                    found.append(int(i))
            assert found, (obj.name, v.index, dv, expected)
            rows.append(found)
        inv = {i: v for v, indices in enumerate(rows) for i in indices}
        assert len(inv) == sum(map(len, rows)), (obj.name, "nonunique")
        actual = [tuple(inv[int(i)] for i in tri) for tri in p_ids if all(i in inv for i in tri)]
        return rows, actual


def parts():
    rig = bpy.data.objects["Angler | skeleton"]
    return [o for o in bpy.context.scene.objects if o.parent == rig and o.type == "MESH"
            and o.users_collection[0].name[:2] in ("06", "07")]


def sock_weight(v, mode):
    """Only the bottom (insertion) ring. Both upper rings are locked to shin."""
    return (1. if mode == "A" else .10) if v.index >= 32 else 0.


def hem_offset(v):
    """Recess just the posterior arc of the bottom bevel/cap edge.

    No inner wall exists: it is a capped loft. Leave all three outer loft
    rings unchanged, including its widest profile ring.
    """
    if v.index < 60:
        return Vector((0., 0., 0.))
    i = v.index - 60
    gain = (0., 0., 0., 0., 0., 0., .10, .35, .68, .91, 1.,
            .91, .68, .35, .10, 0., 0., 0., 0., 0.)[i]
    return gain * Vector((0., -.026, .014))


def build(mode, keep=None):
    paths = {"control": None, "A": "trial-A", "A2": "trial-A2", "B": "trial-B", "stage": "angler-garment-01"}
    control = locked()
    bpy.ops.wm.open_mainfile(filepath=str(BASE.with_suffix(".blend")), load_ui=False)
    runtime = GLB(control[".glb"])
    before = GLB(control[".glb"])
    bpy.context.preferences.filepaths.save_version = 0
    if mode == "stage":
        assert keep in ("control", "A", "A2", "B", "A2+B")
    else:
        keep = mode
    a_variant = "A2" if "A2" in keep else ("A" if keep == "A" else None)
    use_a, use_b = a_variant is not None, "B" in keep
    changes, allowed = {}, {}

    def update(accessor, ids, values):
        assert not set(ids) & allowed.setdefault(accessor, set())
        allowed[accessor].update(ids)
        runtime.access(accessor)[ids] = values

    for o in parts():
        is_a = use_a and o.name.startswith("Sock •")
        is_b = use_b and o.name.startswith("Turned cream cuff")
        if not (is_a or is_b):
            continue
        assert len(o.data.vertices) == (48 if is_a else 80)
        slots, _ = runtime.match(o)
        limb = side(o)
        idx = runtime.group(o)["attributes"]
        per_part = changes[o.name] = []
        if is_a:
            shin = o.vertex_groups["shin." + limb]
            foot = o.vertex_groups.new(name="foot." + limb)
            for v in o.data.vertices:
                weight = sock_weight(v, a_variant)
                if not weight:
                    continue
                assert len(v.groups) == 1 and v.groups[0].group == shin.index and v.groups[0].weight == 1.
                if weight == 1.:
                    shin.remove([v.index])
                else:
                    shin.add([v.index], 1. - weight, "REPLACE")
                foot.add([v.index], weight, "REPLACE")
                joints, weights = ([runtime.index[foot.name], 0, 0, 0], [1., 0., 0., 0.]) if weight == 1. else (
                    [runtime.index[shin.name], runtime.index[foot.name], 0, 0], [1. - weight, weight, 0., 0.])
                update(idx["JOINTS_0"], slots[v.index], joints)
                if weight != 1.:
                    update(idx["WEIGHTS_0"], slots[v.index], weights)
                per_part.append({"vertex": v.index, "glb_rows": slots[v.index],
                                 "before": {shin.name: 1.},
                                 "after": {o.vertex_groups[g.group].name: g.weight for g in v.groups}})
        else:
            assert o.matrix_world.is_identity
            for v in o.data.vertices:
                offset = hem_offset(v)
                if not offset.length:
                    continue
                old = tuple(v.co)
                v.co += offset
                update(idx["POSITION"], slots[v.index], Z_UP.inverted() @ v.co)
                per_part.append({"vertex": v.index, "glb_rows": slots[v.index],
                                 "before": old, "after": tuple(v.co)})
            o.data.update()
            # The trial preserves the locked exported smooth normal field and baked UV/atlas.
            # Accessor bounds belong to the full merged primitive, not to individual garments.
            a = runtime.doc["accessors"][idx["POSITION"]]
            p = runtime.access(idx["POSITION"])
            for key, fn in (("min", np.min), ("max", np.max)):
                vals = fn(p, axis=0).tolist()
                assert np.allclose(vals, a[key], rtol=0, atol=1e-7), (key, vals, a[key])

    # Verify exact delta while ignoring no other byte of the GLB.
    assert before.doc == runtime.doc
    spans = set()
    for i, ids in allowed.items():
        b, a = before.access(i), runtime.access(i)
        assert set(np.flatnonzero(np.any(b != a, axis=1))) == ids, (i, ids)
        acc = runtime.doc["accessors"][i]
        view = runtime.doc["bufferViews"][acc["bufferView"]]
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = a.dtype.itemsize * a.shape[1]
        spans.update(k for r in ids for k in range(start + r*stride, start + (r+1)*stride))
    bin_diff = {i for i, (b, a) in enumerate(zip(before.buf, runtime.buf)) if b != a}
    assert bin_diff <= spans
    name = paths[mode]
    if name is None:
        return
    path = HERE / name
    if keep == "control":
        path.with_suffix(".blend").write_bytes(control[".blend"])
    else:
        bpy.ops.wm.save_as_mainfile(filepath=str(path.with_suffix(".blend")), compress=True)
    path.with_suffix(".glb").write_bytes(runtime.serialize())
    evidence = {
        "mode": mode, "retained": keep, "locked": SHA,
        "sha": {s: digest(path.with_suffix(s).read_bytes()) for s in SHA},
        "changed": changes,
        "export_diff": {"changed_bytes": len(bin_diff),
                        "accessor_rows": {i: len(ids) for i, ids in allowed.items()},
                        "json_chunk_identical": True},
    }
    path.with_suffix(".json").write_text(json.dumps(evidence, indent=2) + "\n")


if __name__ == "__main__":
    build(*sys.argv[sys.argv.index("--") + 1:])
