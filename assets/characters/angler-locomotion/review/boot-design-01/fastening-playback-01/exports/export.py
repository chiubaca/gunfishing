"""Build only the locked, visible Five-pad Tread comparison. Never saves a blend."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = Path(__file__).resolve().parent
DESIGN = HERE.parents[1]
LOCO = DESIGN.parents[1]
ROOT = LOCO.parents[2]
INPUTS = {
    "bare": (DESIGN / "five-pad-tread-01/angler-boot-five-pad-tread-01.blend",
             "d1da64b8f0bb0f93417d45975c98352fa366e431ddc2e6ce15bc631ccb543687"),
    "fitted": (DESIGN / "fastening-fit-01/angler-boot-fastening-fit-01.blend",
               "fb0d9f9ba4b51d6e3d4b106b3191f91a23aa4d818bbcc8b173a6e2ffe807f649"),
    "shipped": (LOCO / "export/boot-flex-02/angler-boot-flex-02.glb",
                "94d57a73c5e597dee32ab22df976cfecfbc8fc2e743a51e2f412dae5e13a2447"),
}
REPLAY = LOCO / "review/rough-02/boot-diagnosis/replay-pose.mjs"
RIG = "Angler | skeleton"
ATLAS = "Character • illustrated colour"
LEGS = "Legs and trail boots"
SHORTS = "Shorts and utility belt"
PALETTE = {
    "upper": ("Playback • upper", 0x75),
    "cap": ("Playback • tapered cap", 0x85),
    "sole": ("Playback • sole and pads", 0x47),
    "strap": ("Playback • leather witness", 0x4f),
    "buckle": ("Playback • hoop witness", 0xc5),
}
PART = {
    "upper": "Boot upper • panelled last .",
    "cap": "Boot cap • forefoot reinforcement .",
    "sole": "Sole • moulded arch notch .",
    "strap": "Boot fit 01 • instep strap .",
    "buckle": "Boot fit 01 • square buckle .",
}
CUFF = {"R": "Turned cream cuff", "L": "Turned cream cuff.001"}
FAST = tuple(PART[k] + side for k in ("strap", "buckle") for side in "RL")
PART_ROLE = {prefix + side: k for k, prefix in PART.items() for side in "RL"}
HIDDEN = tuple(n + side for side in "RL" for n in (
    "Boot Cuff .", "Boot collar • structured padding .", "Boot blockout • faceted toe cap .",
    "Boot blockout • instep strap .", "Boot blockout • square buckle .", "Boot blockout • heel loop .",
))
MARKS = tuple((side, start + i/4) for side, start in (("R", 2.75), ("L", 10.75)) for i in range(7))
BASE_T = {"Run": 16/24, "Sprint": 12/24, "Walk": 32/24, "Idle": 72/24}


def sha(x):
    return sha256(x).hexdigest()


def dump(x):
    return json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def check_inputs():
    for p, expected in INPUTS.values():
        assert sha(p.read_bytes()) == expected, p


class GLB:
    def __init__(self, path):
        data = path.read_bytes()
        assert struct.unpack_from("<4sII", data) == (b"glTF", 2, len(data))
        n, tag = struct.unpack_from("<I4s", data, 12)
        assert tag == b"JSON"
        self.d = json.loads(data[20:20+n])
        m, tag = struct.unpack_from("<I4s", data, 20+n)
        assert tag == b"BIN\0" and 28+n+m == len(data)
        self.bin = data[28+n:]

    def view(self, i):
        v = self.d["bufferViews"][i]
        assert v["buffer"] == 0 and "byteStride" not in v
        a = v.get("byteOffset", 0)
        return self.bin[a:a+v["byteLength"]]

    def access(self, i):
        a = self.d["accessors"][i]
        assert "sparse" not in a and not a.get("normalized")
        n = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
        dt = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
        return np.frombuffer(self.view(a["bufferView"]), dt, a["count"]*n,
                             a.get("byteOffset", 0)).reshape(-1, n)

    def joints(self):
        return [self.d["nodes"][n]["name"] for n in self.d["skins"][0]["joints"]]


class Pack:
    def __init__(self):
        self.bin = bytearray()
        self.d = {"accessors": [], "bufferViews": []}
        self.views, self.accessors = {}, {}

    def view(self, src, i):
        key = src, i
        if key not in self.views:
            self.bin.extend(b"\0" * (-len(self.bin) % 4))
            v = dict(src.d["bufferViews"][i], byteOffset=len(self.bin))
            self.bin.extend(src.view(i))
            self.views[key] = len(self.d["bufferViews"])
            self.d["bufferViews"].append(v)
        return self.views[key]

    def acc(self, src, i):
        key = src, i
        if key not in self.accessors:
            a = src.d["accessors"][i]
            assert "sparse" not in a
            self.accessors[key] = len(self.d["accessors"])
            self.d["accessors"].append(dict(a, bufferView=self.view(src, a["bufferView"])))
        return self.accessors[key]

    def save(self, path):
        bin_chunk = self.bin + b"\0" * (-len(self.bin) % 4)
        self.d["buffers"] = [{"byteLength": len(self.bin)}]
        text = json.dumps(self.d, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
        text += b" " * (-len(text) % 4)
        path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 28+len(text)+len(bin_chunk), len(text), b"JSON")
                         + text + struct.pack("<I4s", len(bin_chunk), b"BIN\0") + bin_chunk)


def mesh_lock(o):
    d = o.data
    h = sha256()
    def add(x):
        h.update(repr(x).encode())
        h.update(b"\0")
    add((o.name, d.name, tuple(sl.material.name for sl in o.material_slots), tuple(o.matrix_world),
         tuple(v.name for v in o.vertex_groups), tuple(d.uv_layers.keys()),
         tuple((a.name, a.active_render) for a in d.uv_layers), d.uv_layers.active_index))
    for v in d.vertices:
        add((tuple(v.co), tuple((g.group, g.weight) for g in v.groups)))
    for p in d.polygons:
        add((tuple(p.vertices), p.material_index, p.use_smooth))
    for n in d.corner_normals:
        add(tuple(n.vector))
    for uv in d.uv_layers:
        for row in uv.uv:
            add(tuple(row.vector))
    if d.shape_keys:
        for k in d.shape_keys.key_blocks:
            add((k.name, k.value, k.relative_key.name, tuple(tuple(v.co) for v in k.data)))
    return h.hexdigest()


def xyz(o):
    return np.asarray([o.matrix_world @ v.co for v in o.data.vertices], dtype="<f4")


def native(kind):
    bpy.ops.wm.open_mainfile(filepath=str(INPUTS[kind][0]), load_ui=False)
    scene, rig = bpy.context.scene, bpy.data.objects[RIG]
    assert (scene.render.fps, scene.render.fps_base) == (24, 1)
    assert {a.name: tuple(a.frame_range) for a in bpy.data.actions} == {
        k: (1., 1.+t*24) for k, t in BASE_T.items()}
    visible = {o.name: o for o in scene.objects if o.type == "MESH" and o.parent == rig
               and o.visible_get() and not o.hide_render}
    assert set(visible) & set(FAST) == (set(FAST) if kind == "fitted" else set())
    assert all(scene.objects[n].hide_get() and scene.objects[n].hide_render for n in HIDDEN)
    assert all(n in visible for n in (*CUFF.values(), *(PART[k]+s for k in ("upper", "cap", "sole") for s in "RL")))
    assert rig.matrix_world.is_identity
    for o in visible.values():
        assert o.matrix_world.is_identity and len(o.users_collection) == 1
        m, = o.modifiers
        assert m.type == "ARMATURE" and m.object == rig and not m.use_deform_preserve_volume
        assert m.show_viewport and m.show_render and len(o.material_slots) == 1
    static = {n: mesh_lock(o) for n, o in sorted(visible.items())}
    local = {}
    for n in sorted(set(visible) & (set(PART_ROLE) | set(CUFF.values()))):
        o = visible[n]
        o.data.calc_loop_triangles()
        local[n] = {
            "x": xyz(o),
            "tri": [tuple(t.vertices) for t in o.data.loop_triangles],
            "weights": [{o.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > 0}
                        for v in o.data.vertices],
        }
    posed, protected = {}, {}
    rig.data.pose_position = "POSE"
    ad = rig.animation_data
    ad.use_nla = False
    ad.action = bpy.data.actions["Run"]
    ad.action_slot = ad.action.slots[0]
    for side, f in MARKS:
        scene.frame_set(int(f), subframe=f % 1)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        posed[side, f] = {}
        h = sha256()
        for n, o in sorted(visible.items()):
            points = xyz(o.evaluated_get(dg))
            if n in local:
                posed[side, f][n] = points
            if n not in FAST:
                h.update(n.encode() + b"\0" + points.tobytes())
        for b in rig.evaluated_get(dg).pose.bones:
            h.update(b.name.encode() + b"\0" + np.array(b.matrix, dtype="<f4").tobytes())
        protected[side, f] = h.hexdigest()
    return visible, static, local, posed, protected


def linear(gray):
    return ((gray/255 + .055)/1.055)**2.4


def stage(kind, path, visible, shipped):
    """The normal locomotion collection batches; hardware keeps exact source node names."""
    rig = bpy.data.objects[RIG]
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    neutral = {}
    for k, (name, gray) in PALETTE.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.use_backface_culling = False
        bs = mat.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value = (*(linear(gray),)*3, 1)
        bs.inputs["Metallic"].default_value = 0
        bs.inputs["Roughness"].default_value = 1
        neutral[k] = mat
    groups = {}
    for n, o in sorted(visible.items()):
        if (kind == "fitted") != (n in FAST):
            continue
        if n in PART_ROLE:
            o.material_slots[0].material = neutral[PART_ROLE[n]]
        group = n if n in FAST or o.data.shape_keys else o.users_collection[0].name[5:]
        groups.setdefault(group, []).append(o)
    selected = [rig]
    for group, objects in sorted(groups.items()):
        if len(objects) == 1:
            o, = objects
        else:
            # Choose the same active mesh datablock as the shipped batch.
            node, = [n for n in shipped.d["nodes"] if n["name"] == group]
            mesh_name = shipped.d["meshes"][node["mesh"]]["name"]
            o, = [obj for obj in objects if obj.data.name == mesh_name]
            bpy.ops.object.select_all(action="DESELECT")
            for obj in objects:
                obj.select_set(True)
            bpy.context.view_layer.objects.active = o
            assert bpy.ops.object.join() == {"FINISHED"}
        o.name = group
        assert o.name == group
        selected.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in selected:
        o.select_set(True)
    bpy.context.view_layer.objects.active = rig
    assert bpy.ops.export_scene.gltf(
        filepath=str(path), use_selection=True, export_format="GLB", export_yup=True,
        export_apply=False, export_animations=False, export_image_format="NONE",
        export_morph=True, export_morph_normal=True,
    ) == {"FINISHED"}
    return GLB(path)


def transfer_mesh(pack, src, mesh, shipped):
    assert src.joints() == shipped.joints(), "Do not translate any joint indices"
    d = pack.d
    m = deepcopy(mesh)
    count = Counter()
    for p in m["primitives"]:
        mat = src.d["materials"][p["material"]]["name"]
        names = [a["name"] for a in d["materials"]]
        if mat not in names:
            gray, = [gray for name, gray in PALETTE.values() if name == mat]
            d["materials"].append({
                "name": mat, "doubleSided": True, "extensions": {"KHR_materials_unlit": {}},
                "pbrMetallicRoughness": {"baseColorFactor": [linear(gray)]*3+[1], "metallicFactor": 0,
                                        "roughnessFactor": 1},
            })
            names.append(mat)
        p["material"] = names.index(mat)
        assert set(p["attributes"]) == {"POSITION", "NORMAL", "TEXCOORD_0", "JOINTS_0", "WEIGHTS_0"}
        ids = p["attributes"]
        assert src.access(ids["JOINTS_0"]).max() < 31
        assert np.max(np.abs(src.access(ids["WEIGHTS_0"]).sum(axis=1)-1)) < 3e-7
        count[mat] += src.d["accessors"][p["indices"]]["count"] // 3
        p["indices"] = pack.acc(src, p["indices"])
        p["attributes"] = {k: pack.acc(src, v) for k, v in ids.items()}
        if "targets" in p:
            p["targets"] = [{k: pack.acc(src, v) for k, v in t.items()} for t in p["targets"]]
    d["meshes"].append(m)
    return dict(count)


def compose(shipped, base, added, tmp):
    pack = Pack()
    sd, d = shipped.d, pack.d
    for k in ("asset", "extensionsUsed", "scene", "scenes", "nodes", "animations", "skins",
              "materials", "textures", "samplers", "images"):
        d[k] = deepcopy(sd[k])
    d["asset"]["generator"] = "Gunfishing fastening playback 01 / Blender " + bpy.app.version_string
    d["extensionsUsed"].append("KHR_materials_unlit")
    for i in d["images"]:
        i["bufferView"] = pack.view(shipped, i["bufferView"])
    skin, = d["skins"]
    skin["inverseBindMatrices"] = pack.acc(shipped, skin["inverseBindMatrices"])
    for a in d["animations"]:
        for s in a["samplers"]:
            for k in ("input", "output"):
                s[k] = pack.acc(shipped, s[k])
    d["meshes"] = []
    counts = {}
    n0 = len(d["nodes"])
    for src, kind in ((base, "bare"), (added, "fitted")):
        nodes = {n["name"]: n for n in src.d["nodes"] if "mesh" in n}
        keep = [n["name"] for n in sd["nodes"] if "mesh" in n] if kind == "bare" else list(FAST)
        assert set(nodes) == set(keep)
        skin0, = src.d["skins"]
        raw = src.access(skin0["inverseBindMatrices"])
        assert np.max(np.abs(raw-shipped.access(sd["skins"][0]["inverseBindMatrices"]))) < 2e-6
        for name in keep:
            n = nodes[name]
            assert not ({"matrix", "translation", "rotation", "scale", "children"} & n.keys())
            assert n["skin"] == 0
            idx = len(d["meshes"])
            mesh = src.d["meshes"][n["mesh"]]
            counts[name] = transfer_mesh(pack, src, mesh, shipped)
            if kind == "bare":
                orig, = [n for n in sd["nodes"] if n["name"] == name]
                assert idx == orig["mesh"] and d["meshes"][idx]["name"] == sd["meshes"][idx]["name"]
            else:
                assert name == mesh["name"]
                d["nodes"].append({"name": name, "mesh": idx, "skin": 0})
        if kind == "fitted":
            root, = [n for n in d["nodes"] if n["name"] == RIG]
            root["children"].extend(range(n0, len(d["nodes"])))
        pack.save(tmp / f"{kind}.glb")
    return counts


def contract(shipped, bare, fitted):
    a, b, s = bare.d, fitted.d, shipped.d
    assert a["nodes"] == s["nodes"] and a["scenes"] == s["scenes"]
    assert a["materials"][0] == s["materials"][0]
    assert bare.view(a["images"][0]["bufferView"]) == shipped.view(s["images"][0]["bufferView"])
    root = next(i for i, n in enumerate(a["nodes"]) if n["name"] == RIG)
    resolved = deepcopy(b["nodes"][:len(a["nodes"])])
    assert resolved[root]["children"][-4:] == list(range(len(a["nodes"]), len(b["nodes"])))
    resolved[root]["children"] = resolved[root]["children"][:-4]
    assert resolved == a["nodes"]
    assert [n["name"] for n in b["nodes"][len(a["nodes"]):]] == list(FAST)
    for k, v in a.items():
        if k not in ("nodes", "buffers", "bufferViews", "accessors", "meshes", "materials"):
            assert b[k] == v, k
    for k in ("bufferViews", "accessors", "meshes", "materials"):
        assert b[k][:len(a[k])] == a[k]
    # Ignore chunk padding: byteLength is the actual payload extent.
    assert fitted.bin[:a["buffers"][0]["byteLength"]] == bare.bin[:a["buffers"][0]["byteLength"]]
    ia, ib = (g.d["skins"][0]["inverseBindMatrices"] for g in (bare, shipped))
    assert a["skins"][0]["joints"] == s["skins"][0]["joints"]
    assert bare.access(ia).tobytes() == shipped.access(ib).tobytes()
    clips = {}
    for x, y in zip(a["animations"], s["animations"], strict=True):
        assert x["name"] == y["name"] and x["channels"] == y["channels"]
        n = x["name"]
        duration = 0.
        for p, q in zip(x["samplers"], y["samplers"], strict=True):
            assert p.get("interpolation", "LINEAR") == q.get("interpolation", "LINEAR")
            for k in ("input", "output"):
                assert bare.access(p[k]).tobytes() == shipped.access(q[k]).tobytes()
            duration = max(duration, float(bare.access(p["input"])[-1, 0]))
        assert duration == float(np.float32(BASE_T[n])), (n, duration)
        assert len(x["channels"]) == 31*3
        clips[n] = {"seconds_float32_max": duration, "channels": len(x["channels"])}
    return clips


def game_poses(path, sample):
    out = subprocess.check_output([shutil.which("node") or "node", str(REPLAY), str(path), str(sample)])
    # The repo helper returns each Three boneWorld * inverseBind, premultiplied by Y→Z.
    return np.frombuffer(out, dtype="<f8").reshape(len(MARKS), 31, 4, 4).transpose(0, 1, 3, 2)


def gltf_sources(g, rests):
    def cyc(t):
        i = t.index(min(t))
        return t[i:] + t[:i]
    data = {}
    for name, src in rests.items():
        role = PART_ROLE.get(name, "cuff")
        group = name if name in FAST else SHORTS if role == "cuff" else LEGS
        mat = ATLAS if role == "cuff" else PALETTE[role][0]
        node, = [i for i, n in enumerate(g.d["nodes"]) if n["name"] == group]
        mesh = g.d["nodes"][node]["mesh"]
        pi, p = next((i, p) for i, p in enumerate(g.d["meshes"][mesh]["primitives"])
                     if g.d["materials"][p["material"]]["name"] == mat)
        pos, joints, weights = [g.access(p["attributes"][k]) for k in ("POSITION", "JOINTS_0", "WEIGHTS_0")]
        zpos = pos[:, [0, 2, 1]] * (1, -1, 1)
        inds = g.access(p["indices"]).reshape(-1, 3)
        lookup = {}
        joint_names = g.joints()
        for i, v in enumerate(zpos):
            lookup.setdefault(tuple(v), []).append(i)
        rows = []
        for x, ws in zip(src["x"], src["weights"], strict=True):
            use = []
            for i in lookup.get(tuple(x), ()):
                jw = {joint_names[j]: float(w) for j, w in zip(joints[i], weights[i]) if w > 0}
                if set(jw) == set(ws) and all(abs(jw[n]-ws[n]/sum(ws.values())) < 2e-7 for n in jw):
                    use.append(i)
            assert use, (name, x, ws)
            rows.append(use[0])
        # Recover exported triangle indices, even if UV/normal splits changed vertex row IDs.
        by_tri = {}
        for i, tri in enumerate(inds):
            by_tri.setdefault(cyc(tuple(tuple(zpos[j]) for j in tri)), []).append(i)
        tri_rows = []
        for t in src["tri"]:
            key = cyc(tuple(tuple(src["x"][j]) for j in t))
            candidates = by_tri.get(key, [])
            assert candidates, (name, t)
            tri_rows.append(candidates.pop(0))
        assert len(tri_rows) == len(set(tri_rows))
        data[name] = {
            "node": node, "node_name": group, "mesh": mesh, "primitive": pi, "material": mat,
            "rows": rows, "tri_rows": tri_rows,
            "pos": np.c_[pos[rows], np.ones(len(rows))], "joints": joints[rows], "weights": weights[rows],
        }
    return data


def landmarks(role, x):
    lo, hi = x.argmin(0), x.argmax(0)
    if role == "sole":
        return {"toe": lo[1], "heel": hi[1], "bind_underside": lo[2]}
    if role == "cuff":
        return {"toe_ward": lo[1], "heel_ward": hi[1], "lower_hem": lo[2]}
    if role == "strap":
        return {"front_edge": lo[1], "rear_edge": hi[1], "instep_crown": hi[2]}
    if role == "buckle":
        return {"front_rim": lo[1], "rear_rim": hi[1], "crown": hi[2]}
    return {"toe": lo[1], "crown": hi[2], "x_min": lo[0], "x_max": hi[0]}


def witness(rests, saved, poses, native_poses, kind):
    result = []
    for (side, frame), matrices in zip(MARKS, poses, strict=True):
        sources = {k: p+side for k, p in PART.items() if kind == "fitted" or k not in ("strap", "buckle")}
        sources["cuff"] = CUFF[side]
        row = {"side": side, "frame": frame, "time_s": (frame-1)/24, "parts": {}, "surface_BVH": {}}
        bvhs = {}
        for role, name in sources.items():
            bind, out = rests[name], saved[name]
            gltf = np.einsum("vk,vkij,vj->vi", out["weights"], matrices[out["joints"]], out["pos"])[:, :3]
            native_x = native_poses[side, frame][name]
            err = float(np.linalg.norm(gltf-native_x, axis=1).max())
            # Shipped Run includes retargeted *fractional* support samples.
            # Integer keys agree with the sources; do not rebake or "correct" either curve.
            if frame.is_integer():
                assert err < 0.00002, (kind, name, frame, err)
            p = {k: out[k] for k in ("node", "node_name", "mesh", "primitive", "material")}
            p.update(source_object=name, triangles=len(bind["tri"]), source_to_export_max_delta_BU=err,
                     native_min_z=float(native_x[:, 2].min()), exported_min_z=float(gltf[:, 2].min()),
                     landmarks={})
            for k, i in landmarks(role, bind["x"]).items():
                p["landmarks"][k] = {
                    "source_vertex": int(i), "export_vertex_row": out["rows"][i],
                    "bind_XYZ_BU": bind["x"][i].tolist(), "native_XYZ_BU": native_x[i].tolist(),
                    "exported_XYZ_BU": gltf[i].tolist(),
                }
            row["parts"][role] = p
            bvhs[role] = tuple(BVHTree.FromPolygons(x, bind["tri"], all_triangles=True) for x in (native_x, gltf))
        pairs = [("upper", "cuff"), ("cap", "cuff"), ("sole", "cuff")]
        if kind == "fitted":
            pairs += [("strap", "cuff"), ("buckle", "cuff"), ("strap", "buckle")]
        for a, b in pairs:
            native_hits, export_hits = (sorted(bvhs[a][i].overlap(bvhs[b][i])) for i in (0, 1))
            hit = {"native_pairs": len(native_hits), "exported_pairs": len(export_hits)}
            if export_hits:
                hit["first_exported_triangle_pair"] = [
                    saved[sources[k]]["tri_rows"][i] for k, i in zip((a, b), export_hits[0])]
            if a in ("cap", "sole") or b == "buckle":
                assert not native_hits and not export_hits, (kind, frame, a, b, hit)
            if a in ("strap", "buckle") and b == "cuff" and 3.5 <= frame % 8 <= 4:
                assert native_hits, (kind, frame, a, b, hit)
                if frame.is_integer():
                    assert export_hits, (kind, frame, a, b, hit)
            row["surface_BVH"][f"{a} vs {b}"] = hit
        result.append(row)
    return result


def main(tmp):
    check_inputs()
    shipped = GLB(INPUTS["shipped"][0])
    visible, a, rest0, native0, p0 = native("bare")
    base = stage("bare", tmp/"base-stage.glb", visible, shipped)
    visible, b, rest1, native1, p1 = native("fitted")
    assert a == {n: h for n, h in b.items() if n not in FAST}
    assert p0 == p1
    added = stage("fitted", tmp/"hardware-stage.glb", visible, shipped)
    counts = compose(shipped, base, added, tmp)
    bare, fitted = [GLB(tmp/f"{n}.glb") for n in ("bare", "fitted")]
    clips = contract(shipped, bare, fitted)
    rows = [{"model": "locomotion", "tick": i, "movingWeight": 1., "weights": [0., 1., 0.],
             "clipTimes": [0., (f-1)/24, 0.], "rest": {"clip": "Walk", "time": 0.}}
            for i, (_, f) in enumerate(MARKS)]
    sample = tmp/"run.jsonl"
    sample.write_text("".join(json.dumps(r)+"\n" for r in rows))
    m0, m1, mm = [game_poses(p, sample) for p in (tmp/"bare.glb", tmp/"fitted.glb", INPUTS["shipped"][0])]
    assert np.array_equal(m0, m1) and np.array_equal(m0, mm)
    w0 = witness(rest0, gltf_sources(bare, rest0), m0, native0, "bare")
    w1 = witness(rest1, gltf_sources(fitted, rest1), m1, native1, "fitted")
    for r0, r1 in zip(w0, w1, strict=True):
        assert r0["parts"] == {k: v for k, v in r1["parts"].items() if k not in ("strap", "buckle")}
    hashes = {n: sha((tmp/f"{n}.glb").read_bytes()) for n in ("bare", "fitted")}
    check_inputs()
    manifest = {
        "inputs": {n: {"path": str(p.relative_to(ROOT)), "sha256": h} for n, (p, h) in INPUTS.items()},
        "outputs": {n: {"path": str((HERE/f"{n}.glb").relative_to(ROOT)), "sha256": h} for n, h in hashes.items()},
        "blender": bpy.app.version_string, "recipe_sha256": sha(Path(__file__).read_bytes()),
        "runtime_pose_reader": {"path": str(REPLAY.relative_to(ROOT)), "sha256": sha(REPLAY.read_bytes())},
        "clips": clips, "joint_order": bare.joints(), "triangles_by_mesh_node_and_material": counts,
        "mesh_node_names": {n: [x["name"] for x in g.d["nodes"] if "mesh" in x]
                            for n, g in (("bare", bare), ("fitted", fitted))},
        "full_node_names_in_order": [x["name"] for x in fitted.d["nodes"]],
        "hidden_source_omitted": HIDDEN,
        "neutral_srgb": {n: f"#{v:02x}{v:02x}{v:02x}" for n, v in PALETTE.values()},
        "protected_source_visible_mesh_sha256": a,
        "protected_binary_payload_bytes_identical": bare.d["buffers"][0]["byteLength"],
        "protected_rest_skin_and_clips_match_shipped": True,
        "protected_geometry_and_material_payload_exact_across_pair": True,
        "marked_Three_skin_matrices_exact_across_pair_and_shipped": True,
    }
    witnesses = {
        "sha256": hashes, "clip": "Run", "fps": 24,
        "coordinate_system": "Blender world XYZ, Z up, -Y forward; exported Y-up result converted back",
        "method": "Native evaluated meshes vs saved GLB positions/indices/weights driven by Three.js. "
                  "BVH pair counts test surface overlap only, not occlusion, penetration depth or volumetric seating. "
                  "Landmark IDs and exported triangle IDs are zero-based within source mesh and GLB primitive respectively.",
        "protected_native_pose_sha256": {f"{s} f{f:g}": p0[s, f] for s, f in MARKS},
        "bare": w0, "fitted": w1,
    }
    artifacts = {"manifest.json": dump(manifest).encode(), "run-witnesses.json": dump(witnesses).encode()}
    artifacts.update({f"{n}.glb": (tmp/f"{n}.glb").read_bytes() for n in hashes})
    artifacts["SHA256SUMS"] = "".join(f"{sha(v)}  {k}\n" for k, v in sorted(artifacts.items())).encode()
    for k, v in artifacts.items():
        assert not (HERE/k).exists() or (HERE/k).read_bytes() == v, f"Refusing to overwrite {k}"
    for k, v in artifacts.items():
        (HERE/k).write_bytes(v)
    print(dump(hashes))


if __name__ == "__main__":
    with TemporaryDirectory(prefix="fastening-playback-", dir="/tmp/opencode") as path:
        main(Path(path))
