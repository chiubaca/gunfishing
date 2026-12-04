"""Transfer the locked study's face colours onto fitted.glb; never re-export geometry."""
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = Path(__file__).resolve().parent
DESIGN = HERE.parents[1]
ROOT = DESIGN.parents[4]
PREVIEW = DESIGN / "colour-preview-01"
CONTROL = DESIGN / "fastening-playback-01/exports"
MOVEMENT = ROOT / "demos/angler-locomotion/movement.js"
INPUTS = {
    PREVIEW / "angler-boot-colour-preview-01.blend": "4a9c7930c81204f4e2f324bce8fb5a17e600ec821ef01b557ee3b90e8eb72b4d",
    PREVIEW / "validation.json": "399e0aa410f950dba9c000e9749416ae055adf1a0254f147d988379825055d6f",
    CONTROL / "fitted.glb": "9f423eabc348bcf8ee67c657c87edfb5920296bc03fda901e8409f88de79926c",
    CONTROL / "export.py": "cf81b7b1b75e4e1c560d1998ba9308e57d0789ff7642a59e2b22ad98414d0fbd",
    CONTROL / "manifest.json": "e981318109290bb9f7aa853967ea19d8951da9675f3e3a7a0234b4dc38b79496",
    CONTROL / "run-witnesses.json": "dbc6bee30ea049af7330e9d06aa932f01d833f3e92932166f2e78941c648ca8a",
}
PALETTE = {
    "upper": ("Leather upper", "#805237"),
    "instep": ("Navy instep", "#3C4B65"),
    "strap": ("Dark leather strap", "#5F3B2A"),
    "cap": ("Ochre toe cap", "#DDA055"),
    "sole": ("Rubber sole", "#BD854B"),
    "buckle": ("Brass buckle", "#D9A65E"),
}
PREFIX = "Boot colour preview 01 • "
NAME_TO_ROLE = {PREFIX + name: role for role, (name, _) in PALETTE.items()}


def sha(b):
    return sha256(b).hexdigest()


def linear(srgb):
    rgb = [int(srgb[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055)**2.4 for v in rgb] + [1.]


def guard_inputs():
    for p, expected in INPUTS.items():
        assert sha(p.read_bytes()) == expected, p


def load_tools():
    sys.dont_write_bytecode = True
    spec = spec_from_file_location("fitted_export", CONTROL / "export.py")
    fp = module_from_spec(spec)
    spec.loader.exec_module(fp)
    return fp


def approved(fp):
    expected = json.loads((PREVIEW / "validation.json").read_text())
    assert expected["candidate_sha256"] == INPUTS[PREVIEW / "angler-boot-colour-preview-01.blend"]
    bpy.ops.wm.open_mainfile(filepath=str(PREVIEW / "angler-boot-colour-preview-01.blend"), load_ui=False)
    scene = bpy.context.scene
    assert (scene.render.fps, scene.render.fps_base) == (24, 1)
    for name in expected["hidden_trim"]:
        o = scene.objects[name]
        assert o.hide_get() and o.hide_render and not o.visible_get(), name

    rests, roles, coverage = {}, {}, {}
    for name in sorted(set(fp.PART_ROLE) | set(fp.CUFF.values())):
        o = scene.objects[name]
        assert o.visible_get() and not o.hide_render and o.matrix_world.is_identity
        d = o.data
        d.calc_loop_triangles()
        rests[name] = {
            "x": fp.xyz(o),
            "tri": [tuple(t.vertices) for t in d.loop_triangles],
            "weights": [{o.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > 0}
                        for v in d.vertices],
        }
        if name not in fp.PART_ROLE:
            continue
        # Read the approved polygon slots, not a regenerated list of navy face IDs.
        def face_role(poly):
            mat = o.material_slots[poly.material_index].material
            role = NAME_TO_ROLE[mat.name]
            ramp, = [n for n in mat.node_tree.nodes if n.type == "VALTORGB"]
            mid = tuple(ramp.color_ramp.elements[1].color)
            assert mid == tuple(mat.diffuse_color) == tuple(np.float32(linear(PALETTE[role][1]))), mat.name
            return role

        face_roles = [face_role(p) for p in d.polygons]
        roles[name] = [face_roles[t.polygon_index] for t in d.loop_triangles]
        coverage[name] = {
            "faces": dict(Counter(face_roles)),
            "triangles": dict(Counter(roles[name])),
            "polygon_roles_sha256": sha(fp.dump(face_roles).encode()),
        }
        check = expected["boot_material_assignments"][name]
        assert coverage[name]["faces"] == check["faces_by_new_material"]
        assert len(roles[name]) == check["triangles"]
    return rests, roles, coverage


def save(path, doc, data):
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    text += b" " * (-len(text) % 4)
    assert len(data) % 4 == 0
    path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 28+len(text)+len(data), len(text), b"JSON")
                     + text + struct.pack("<I4s", len(data), b"BIN\0") + data)


def build(fp, base, native_map, roles, path):
    doc, data = deepcopy(base.d), bytearray(base.bin)
    role_mats = {}
    for role, (label, srgb) in PALETTE.items():
        old = "upper" if role == "instep" else role
        idx, = [i for i, mat in enumerate(base.d["materials"]) if mat["name"] == fp.PALETTE[old][0]]
        mat = deepcopy(base.d["materials"][idx])
        mat["name"] = PREFIX + label
        mat["pbrMetallicRoughness"]["baseColorFactor"] = linear(srgb)
        if role == "instep":
            idx = len(doc["materials"])
            doc["materials"].append(mat)
        else:
            doc["materials"][idx] = mat
        role_mats[role] = idx

    assignments = defaultdict(dict)
    for name, tris in roles.items():
        m = native_map[name]
        assigned = assignments[(m["mesh"], m["primitive"])]
        for src_tri, old_tri, role in zip(range(len(tris)), m["tri_rows"], tris, strict=True):
            assert old_tri not in assigned, (name, old_tri)
            assigned[old_tri] = (role, name, src_tri)

    def add_indices(old, rows):
        v_idx, a_idx = len(doc["bufferViews"]), len(doc["accessors"])
        assert len(data) % 4 == 0
        template = base.d["accessors"][old]
        assert set(template) == {"bufferView", "componentType", "count", "type"}
        view = base.d["bufferViews"][template["bufferView"]]
        assert set(view) == {"buffer", "byteLength", "byteOffset", "target"} and view["target"] == 34963
        payload = rows.tobytes()
        doc["bufferViews"].append(dict(view, byteOffset=len(data), byteLength=len(payload)))
        doc["accessors"].append(dict(template, bufferView=v_idx, count=rows.size))
        data.extend(payload)
        data.extend(b"\0" * (-len(data) % 4))
        return a_idx

    resolved = {}
    split = None
    for (mi, pi), assigned in sorted(assignments.items()):
        p = doc["meshes"][mi]["primitives"][pi]
        old = p["indices"]
        rows = base.access(old).reshape(-1, 3)
        assert set(assigned) == set(range(len(rows))), (mi, pi)
        # Guard the position-only source triangle matching against coincident
        # triangle ambiguity, across both boots where they share a primitive.
        xyz = base.access(p["attributes"]["POSITION"])
        keys = {tuple(sorted(tuple(xyz[v]) for v in tri)) for tri in rows}
        assert len(keys) == len(rows), (mi, pi)
        if {v[0] for v in assigned.values()} == {"upper", "instep"}:
            ni = len(doc["meshes"][mi]["primitives"])
            assert split is None and "targets" not in p
            navy = dict(p, material=role_mats["instep"])
            for part, dest, prim in (("upper", pi, p), ("instep", ni, navy)):
                order = [i for i in range(len(rows)) if assigned[i][0] == part]
                prim["indices"] = add_indices(old, rows[order])
                for j, i in enumerate(order):
                    resolved[mi, pi, i] = (dest, j)
            doc["meshes"][mi]["primitives"].append(navy)
            split = dict(mesh=mi, original=pi, appended=ni)
        else:
            role, = set(v[0] for v in assigned.values())
            assert role_mats[role] == p["material"]
            resolved.update({(mi, pi, i): (pi, i) for i in assigned})
    assert split is not None
    doc["buffers"][0]["byteLength"] = len(data)
    save(path, doc, data)
    return assignments, resolved, role_mats, split


def asset_contract(base, out, prior, assignments, resolved, role_mats, split):
    old, new = base.d, out.d
    assert old.keys() == new.keys()
    for k in old:
        if k not in {"accessors", "bufferViews", "meshes", "materials", "buffers"}:
            assert old[k] == new[k], k
    assert len(new["materials"]) == 7 and new["materials"][0] == old["materials"][0]
    assert len(new["meshes"]) == len(old["meshes"])
    assert new["buffers"] == [{"byteLength": len(out.bin)}]
    assert old["buffers"] == [{"byteLength": len(base.bin)}] and out.bin[:len(base.bin)] == base.bin
    for k in ("accessors", "bufferViews"):
        assert len(new[k]) == len(old[k]) + 2 and new[k][:len(old[k])] == old[k], k
    for role, idx in role_mats.items():
        old_idx = role_mats["upper"] if role == "instep" else idx
        template = deepcopy(old["materials"][old_idx])
        label, srgb = PALETTE[role]
        template["name"] = PREFIX + label
        template["pbrMetallicRoughness"]["baseColorFactor"] = linear(srgb)
        assert new["materials"][idx] == template
    assert [n["name"] for n in new["nodes"]] == prior["full_node_names_in_order"]
    assert not set(prior["hidden_source_omitted"]) & {r["name"] for r in new["nodes"] + new["meshes"]}
    assert out.joints() == prior["joint_order"]

    for mi, (a, b) in enumerate(zip(old["meshes"], new["meshes"], strict=True)):
        if mi != split["mesh"]:
            assert a == b
            continue
        pi, ni = split["original"], split["appended"]
        checked = deepcopy(b)
        for i in (pi, ni):
            q = b["primitives"][i]
            assert q["attributes"] == a["primitives"][pi]["attributes"] and "targets" not in q
        assert ni == len(a["primitives"])
        checked["primitives"].pop()
        checked["primitives"][pi]["indices"] = a["primitives"][pi]["indices"]
        assert checked == a

    for (mi, pi), faces in assignments.items():
        a = old["meshes"][mi]["primitives"][pi]
        p = new["meshes"][mi]["primitives"]
        old_rows = base.access(a["indices"]).reshape(-1, 3)
        new_rows = {i: out.access(p[i]["indices"]).reshape(-1, 3)
                    for i in {resolved[mi, pi, j][0] for j in faces}}
        assert sum(map(len, new_rows.values())) == len(old_rows)
        visited = set()
        for j, (role, _, _) in faces.items():
            i, k = resolved[mi, pi, j]
            assert (i, k) not in visited
            visited.add((i, k))
            assert p[i]["material"] == role_mats[role]
            assert old_rows[j].tobytes() == new_rows[i][k].tobytes()


# Headless only: check the files with installed Three and the actual stock
# material-conversion function. Image decoding is stubbed, not pixel-tested.
THREE_PROBE = r"""
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const [aPath, bPath, movement, planPath] = process.argv.slice(1);
const plan = JSON.parse(readFileSync(planPath));
const unlitAsset = eval(`(${readFileSync(movement, 'utf8').match(
  /^function unlitAsset\(model\) \{[\s\S]*?^\}/m
)[0]})`);
globalThis.self = globalThis;
globalThis.createImageBitmap = async () => ({ width: 1, height: 1 });
function ck(ok, context) { if (!ok) throw Error(context); }
async function load(path) {
  const bytes = readFileSync(path);
  const {scene, animations, parser} = await new GLTFLoader().parseAsync(
    bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), '');
  const meshes = new Map();
  unlitAsset(scene);
  scene.traverse(o => {
    if (!o.isMesh) return;
    const {meshes: m, primitives: p} = parser.associations.get(o);
    ck(o.isSkinnedMesh && o.visible && !o.frustumCulled && !meshes.has(`${m}:${p}`),
       `unexpected loaded primitive ${m}:${p}`);
    meshes.set(`${m}:${p}`, o);
  });
  ck(scene.visible && animations.length === 4, 'scene or clips');
  for (const clip of animations) {
    ck(clip.tracks.length === 93, clip.name);
    for (const track of clip.tracks) {
      const node = THREE.PropertyBinding.findNode(scene, THREE.PropertyBinding.parseTrackName(track.name).nodeName);
      ck(node?.isBone, track.name);
    }
  }
  const skeleton = meshes.values().next().value.skeleton;
  ck(JSON.stringify(skeleton.bones.map(n => parser.associations.get(n).nodes)) ===
     JSON.stringify(parser.json.skins[0].joints), 'joint binding');
  const mixer = new THREE.AnimationMixer(scene);
  function play(n, clone = false) {
    const clip = animations.find(a => a.name === n);
    const action = mixer.clipAction(clone ? clip.clone() : clip).play();
    action.paused = true;
    return action;
  }
  const [walk, run, sprint, rest] = [play('Walk'), play('Run'), play('Sprint'), play('Walk', true)];
  function pose(t) {
    for (const action of [walk, sprint, rest]) action.setEffectiveWeight(0);
    run.setEffectiveWeight(1);
    run.time = t;
    mixer.update(0);
    scene.updateMatrixWorld(true);
  }
  return { meshes, skeleton, pose };
}
const [a, b] = await Promise.all([load(aPath), load(bPath)]);
const {mesh, original, appended} = plan.split;
ck(a.meshes.size === 15 && b.meshes.size === 16, 'primitive counts');
const colours = {};
for (const [key, m] of b.meshes) {
  const material = m.material;
  const hex = '#' + material.color.getHexString(THREE.SRGBColorSpace).toUpperCase();
  if (!(material.name in plan.swatches)) {
    const originalMaterial = a.meshes.get(key).material;
    ck(originalMaterial.name === material.name && originalMaterial.color.equals(material.color) &&
       material.map?.colorSpace === THREE.SRGBColorSpace, `protected atlas at ${key}`);
    continue;
  }
  ck(material.isMeshBasicMaterial && !material.toneMapped && !material.fog &&
     material.side === THREE.DoubleSide && material.opacity === 1 && !material.transparent &&
     material.depthTest && material.depthWrite && !material.map && hex === plan.swatches[material.name],
     `wrong imported swatch ${key}: ${material.name} ${hex}`);
  colours[material.name] = hex;
}
ck(Object.keys(colours).length === 6, 'missing swatches');
const pairs = [...b.meshes].map(([key, m]) => [a.meshes.get(key === `${mesh}:${appended}` ?
  `${mesh}:${original}` : key), m]);
const x = new THREE.Vector3(), y = new THREE.Vector3();
const zUp = new THREE.Matrix4().set(1,0,0,0, 0,0,-1,0, 0,1,0,0, 0,0,0,1);
const skin = s => s.bones.map((n, i) =>
  new THREE.Matrix4().multiplyMatrices(n.matrixWorld, s.boneInverses[i]).premultiply(zUp).toArray());
let checked = 0;
const matrices = [];
for (const t of plan.times) {
  a.pose(t);
  b.pose(t);
  const sa = skin(a.skeleton), sb = skin(b.skeleton);
  ck(JSON.stringify(sa) === JSON.stringify(sb), `skeleton at ${t}`);
  matrices.push(sb);
  for (const [p,q] of pairs) {
    const count = q.geometry.attributes.position.count;
    ck(count === p.geometry.attributes.position.count, 'vertex count');
    for (let i=0; i<count; i++) {
      q.getVertexPosition(i, x).applyMatrix4(q.matrixWorld);
      p.getVertexPosition(i, y).applyMatrix4(p.matrixWorld);
      ck(x.equals(y), `world geometry ${q.name} ${i} at ${t}`);
    }
    checked += count;
  }
}
console.log(JSON.stringify({matrices, revision: THREE.REVISION, colours, exact_posed_world_vertex_pairs: checked,
                            skinned_primitives_control_candidate: [a.meshes.size,b.meshes.size],
                            exact_skin_matrices: true, bound_bone_tracks_per_file: 372}));
"""


def three_check(tmp, path, split, marks):
    plan_path = tmp / "pose-plan.json"
    plan_path.write_text(json.dumps(dict(split=split, times=[(f-1)/24 for _, f in marks],
                                         swatches={PREFIX + n: c for n, c in PALETTE.values()})))
    p = subprocess.run([shutil.which("node") or "node", "--input-type=module", "-e", THREE_PROBE,
                        str(CONTROL / "fitted.glb"), str(path), str(MOVEMENT), str(plan_path)],
                       cwd=ROOT, capture_output=True, text=True, check=False)
    assert p.returncode == 0, p.stderr
    result = json.loads(p.stdout)
    mats = np.asarray(result.pop("matrices"), dtype="<f8").reshape(len(marks), 31, 4, 4).transpose(0, 1, 3, 2)
    return result, mats


def marked_checks(fp, out, rests, native_map, resolved, mats):
    prior = json.loads((CONTROL / "run-witnesses.json").read_text())
    assert prior["sha256"]["fitted"] == INPUTS[CONTROL / "fitted.glb"]
    assert prior["fps"] == 24 and prior["clip"] == "Run"
    scene = bpy.context.scene
    rig = scene.objects[fp.RIG]
    rig.data.pose_position = "POSE"
    ad = rig.animation_data
    ad.use_nla = False
    ad.action = bpy.data.actions["Run"]
    ad.action_slot = ad.action.slots[0]
    samples = []
    for (side, frame), matrix, old in zip(fp.MARKS, mats, prior["fitted"], strict=True):
        assert (side, frame, (frame-1)/24) == (old["side"], old["frame"], old["time_s"])
        scene.frame_set(int(frame), subframe=frame % 1)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        row = dict(side=side, frame=frame, time_s=old["time_s"], parts={}, surface_BVH={})
        bvhs, locations = {}, {}
        for role, oldpart in old["parts"].items():
            name = oldpart["source_object"]
            mapped = native_map[name]
            mi, pi = mapped["mesh"], mapped["primitive"]
            prims = out.d["meshes"][mi]["primitives"]
            dst = [resolved.get((mi, pi, j), (pi, j)) for j in mapped["tri_rows"]]
            locations[role] = dst
            attrib = prims[dst[0][0]]["attributes"]
            assert all(prims[p]["attributes"] == attrib for p, _ in dst)
            vi = mapped["rows"]
            pos, joints, weights = [out.access(attrib[k])[vi] for k in ("POSITION", "JOINTS_0", "WEIGHTS_0")]
            # Match fitted's Blender-world measurement path. These original
            # stream rows are bound to the exact saved triangles above.
            xyz = np.einsum("vk,vkij,vj->vi", weights, matrix[joints], np.c_[pos, np.ones(len(vi))])[:, :3]
            native = fp.xyz(scene.objects[name].evaluated_get(dg))
            err = float(np.linalg.norm(xyz-native, axis=1).max())
            if frame.is_integer():
                assert err < 2e-5
            tris = rests[name]["tri"]
            bvhs[role] = tuple(BVHTree.FromPolygons(pts, tris, all_triangles=True) for pts in (native, xyz))
            part = dict(source_object=name, node=oldpart["node"], mesh=mi,
                        candidate_primitives=sorted({p for p, _ in dst}), triangles=len(tris),
                        native_to_export_max_delta_BU=err, landmarks={})
            for label, landmark in oldpart["landmarks"].items():
                v, j = landmark["source_vertex"], landmark["export_vertex_row"]
                assert j == vi[v]
                incident = sorted({p for tri, (p, _) in zip(tris, dst, strict=True) if v in tri})
                assert np.array_equal(native[v], landmark["native_XYZ_BU"])
                # Prior measurements came from the same Three mixer and fitted accessors.
                assert np.linalg.norm(xyz[v] - landmark["exported_XYZ_BU"]) < 1e-12
                part["landmarks"][label] = dict(source_vertex=v, export_vertex_row=j,
                                               incident_primitives=incident, exported_XYZ_BU=xyz[v].tolist())
            row["parts"][role] = part
        for pair, expected in old["surface_BVH"].items():
            a, b = pair.split(" vs ")
            native_hits, export_hits = (sorted(bvhs[a][i].overlap(bvhs[b][i])) for i in (0, 1))
            assert len(native_hits) == expected["native_pairs"] and len(export_hits) == expected["exported_pairs"], (pair, frame)
            hit = dict(native_pairs=len(native_hits), exported_pairs=len(export_hits))
            if export_hits:
                hit["first_candidate_export_primitives_and_triangles"] = [
                    locations[k][i] for k, i in zip((a, b), export_hits[0])]
            row["surface_BVH"][pair] = hit
        # Keep full point coordinates for the two marked poses; neighbors keep counts and error.
        if frame not in (4, 12):
            for part in row["parts"].values():
                part.pop("landmarks")
        samples.append(row)
    return samples


def main(tmp):
    guard_inputs()
    movement_hash = sha(MOVEMENT.read_bytes())
    fp = load_tools()
    base = fp.GLB(CONTROL / "fitted.glb")
    prior = json.loads((CONTROL / "manifest.json").read_text())
    rests, roles, coverage = approved(fp)
    native_map = fp.gltf_sources(base, rests)
    path = tmp / "coloured.glb"
    assignments, resolved, palette, split = build(fp, base, native_map, roles, path)
    out = fp.GLB(path)
    asset_contract(base, out, prior, assignments, resolved, palette, split)
    runtime, mats = three_check(tmp, path, split, fp.MARKS)
    marks = marked_checks(fp, out, rests, native_map, resolved, mats)
    counts = {}
    for node in out.d["nodes"]:
        if "mesh" in node:
            counts[node["name"]] = {
                out.d["materials"][p["material"]]["name"]: out.d["accessors"][p["indices"]]["count"]//3
                for p in out.d["meshes"][node["mesh"]]["primitives"]
            }

    guard_inputs()
    assert sha(MOVEMENT.read_bytes()) == movement_hash
    payload = path.read_bytes()
    manifest = {
        "inputs": {str(p.relative_to(ROOT)): h for p, h in INPUTS.items()},
        "output": {"path": str((HERE / path.name).relative_to(ROOT)), "sha256": sha(payload)},
        "recipe_sha256": sha(Path(__file__).read_bytes()),
        "blender": bpy.app.version_string,
        "stock_material_source": {"path": str(MOVEMENT.relative_to(ROOT)), "sha256": movement_hash},
        "palette": {role: dict(material=PREFIX + name, index=palette[role], sRGB=srgb,
                               linear_RGBA=linear(srgb)) for role, (name, srgb) in PALETTE.items()},
        "approved_boot_coverage_by_source_object": coverage,
        "export_triangles_by_mesh_node_and_material": counts,
        "split": split,
        "buffer_payload": dict(exact_prefix_bytes=len(base.bin), appended_index_bytes=len(out.bin)-len(base.bin)),
        "exact_original_payload_includes": ["positions", "normals", "UVs", "joint indices", "weights",
                                            "morph deltas", "inverse binds", "animation samples", "atlas image"],
        "preserved": dict(node_names_order=prior["full_node_names_in_order"], joint_order=prior["joint_order"],
                          clips=prior["clips"], expression_target_names=out.d["meshes"][2]["extras"]["targetNames"],
                          expression_defaults=out.d["meshes"][2]["weights"],
                          hidden_trim_omitted=prior["hidden_source_omitted"]),
        "all_boot_triangles_matched_to_approved_slots_and_original_index_triplets": True,
        "three_headless": runtime,
        "run": dict(fps=24, coordinates="Blender world XYZ, Z-up, -Y forward",
                    positional_tolerance_against_past_fitted_landmarks_BU=1e-12,
                    samples=marks),
    }
    entries = {path.name: payload, "manifest.json": fp.dump(manifest).encode()}
    checksummed = dict(entries, **{"export.py": Path(__file__).read_bytes()})
    entries["SHA256SUMS"] = "".join(f"{sha(v)}  {k}\n" for k, v in sorted(checksummed.items())).encode()
    for name, data in entries.items():
        target = HERE / name
        assert not target.exists() or target.read_bytes() == data, f"Refusing to overwrite {target}"
    for name, data in entries.items():
        (HERE / name).write_bytes(data)
    print(f"{sha(payload)}  {HERE / path.name}")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="boot-colour-runtime-", dir="/tmp/opencode") as folder:
        main(Path(folder))
