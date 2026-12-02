"""Compare the approved rough source with a separately reopened styled file.

blender -b --factory-startup -t 4 --python-exit-code 1 --python check.py

No writes to either .blend. Any mismatch is fatal. This is a parity test,
not a new collision/fitness test or a runtime/GLB certification.
"""
import argparse
from array import array
import hashlib
import json
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ATLAS, BASE, BASE_SHA, CLAY, EQUIPPED, FILAMENT, GOLD, HERE, OUT, SOLO, UV, WIRE, sha

REVIEW = HERE.parents[1] / "review/styled-v1"
V4 = HERE.parents[3] / "characters/angler-v4/source/angler-v4.blend"
CHAR = "Character • illustrated colour"
RODS = {SOLO: "Minnow | editable components", EQUIPPED: "Minnow | shared component data, static fit"}
FLOOR = "Rough | ground registration"
PREVIEW_LIGHT = "Minnow styling | "
FRAMES = tuple(range(1,304)) + (
    30.5, 30.75, 31.25, 31.5, 41.5, 42.5, 80.75, 81.25,
    116.5, 116.75, 117.25, 117.5, 152.75, 153.25, 188.75, 189.25,
    224.75, 225.25, 251.5, 252.5, 253.5, 254.5, 261.5,
    274.5, 286.5, 287.5, 288.5, 289.5, 291.5,
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stable(value):
    if isinstance(value, bpy.types.ID):
        return (value.bl_rna.identifier, value.name)
    if value is None or isinstance(value, (str, int, float)):
        return value
    try:
        return tuple(stable(e) for e in value)
    except TypeError:
        return None  # handled separately for RNA nested structs and collections


def props(x, skip=()):
    if not x:
        return None
    return {p.identifier: stable(getattr(x, p.identifier)) for p in x.bl_rna.properties
            if p.identifier not in {"rna_type", *skip} and not p.is_readonly
            and p.type != "COLLECTION"}


def props_id(x):
    return {k: stable(v) for k, v in x.items()}


def buf(items, field, typecode, arity):
    data = array(typecode, [0]) * (len(items)*arity)
    items.foreach_get(field, data)
    return data


def base_mesh(m):
    return {
        "v": digest(buf(m.vertices,"co","f",3).tobytes()),
        "e": digest(buf(m.edges,"vertices","i",2).tobytes()),
        "loops": digest(buf(m.loops,"vertex_index","i",1).tobytes()),
        "starts": digest(buf(m.polygons,"loop_start","i",1).tobytes()),
        "sizes": digest(buf(m.polygons,"loop_total","i",1).tobytes()),
        "slot_indices": digest(buf(m.polygons,"material_index","i",1).tobytes()),
        "smooth": [p.use_smooth for p in m.polygons],
        "weights": digest(repr([[(g.group,g.weight) for g in v.groups] for v in m.vertices]).encode()),
        "UVs_preexisting": [(u.name, u.active_render, digest(buf(u.data,"uv","f",2).tobytes()))
                            for u in m.uv_layers if u.name != UV],
        "keys": [(k.name, k.relative_key.name, k.slider_min,k.slider_max,
                  digest(buf(k.data,"co","f",3).tobytes()))
                 for k in m.shape_keys.key_blocks] if m.shape_keys else None,
    }


def curve(c):
    return (c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u, c.use_fill_caps,
            c.fill_mode, c.bevel_mode, c.extrude,
            [(s.type, s.use_cyclic_u, s.resolution_u,
              [(p.co[:],p.radius,p.tilt) for p in s.points],
              [(p.co[:],p.handle_left[:],p.handle_right[:],p.radius,p.tilt)
               for p in s.bezier_points]) for s in c.splines])


def fcurve(c):
    return (c.data_path,c.array_index,c.extrapolation,c.mute,
            [(props(k), k.co[:], k.handle_left[:], k.handle_right[:])
             for k in c.keyframe_points],
            [props(m) for m in c.modifiers])


def action(a):
    return (a.frame_range[:], props_id(a),
            [(slot.identifier,slot.target_id_type) for slot in a.slots],
            [(layer.name, [(s.type, [(bag.slot.handle, [fcurve(f) for f in bag.fcurves])
                                     for bag in s.channelbags]) for s in layer.strips])
             for layer in a.layers])


def anim(a):
    if a is None:
        return None
    return (props(a),
            [(fcurve(f), props(f.driver),
              [(props(v),[props(t) for t in v.targets]) for v in f.driver.variables])
             for f in a.drivers],
            [(props(t),[props(s) for s in t.strips]) for t in a.nla_tracks])


def constraints(cs):
    return [(props(c), [(props(t)) for t in getattr(c, "targets", ())]) for c in cs]


def material(m):
    nt = m.node_tree
    imgs = []
    nodes = []
    for n in nt.nodes:
        nodes.append((n.name,props(n),[(s.identifier,stable(getattr(s,"default_value",None))) for s in n.inputs],
                      [(s.identifier,stable(getattr(s,"default_value",None))) for s in n.outputs]))
        if n.type == "VALTORGB":
            r = n.color_ramp
            nodes.append((r.interpolation,[(e.position,e.color[:]) for e in r.elements]))
        if n.type == "TEX_IMAGE":
            i = n.image
            imgs.append((i.name, tuple(i.size), i.colorspace_settings.name, digest(i.packed_file.data)))
    return digest(repr((props(m),nodes,
                        [(l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier)
                         for l in nt.links])).encode()), imgs


def object_record(o, rod, s):
    d = o.data
    b = {
        "type": o.type,
        "data": d.name if d is not None else None,
        "parent": stable(o.parent),
        "parent_bone": o.parent_bone,
        "parent_type": o.parent_type,
        "parent_inverse": stable(o.matrix_parent_inverse),
        "basis": stable(o.matrix_basis),
        "rotation_mode": o.rotation_mode,
        "color": o.color[:],
        "labels": props_id(o),
        "hide_render": o.hide_render,
        "hide_viewport": o.hide_viewport,
        "collections": sorted(c.name for c in o.users_collection),
        "animation": anim(o.animation_data),
        "constraints": constraints(o.constraints),
        "modifiers": [props(m) for m in o.modifiers],
        "vertex_groups": [(g.name, g.lock_weight) for g in o.vertex_groups],
    }
    if o.type in {"MESH", "CURVE"}:
        b["slots"] = [slot.link for slot in o.material_slots] if o.name != FLOOR else []
        if not rod and o.name != FLOOR:
            b["slot_materials"] = [slot.material.name if slot.material else None for slot in o.material_slots]
    if o.type == "MESH":
        b["mesh"] = base_mesh(d)
        b["shape_animation"] = anim(d.shape_keys.animation_data) if d.shape_keys else None
    if o.type == "CURVE":
        b["curve"] = curve(d)
        b["data_animation"] = anim(d.animation_data)
    if o.type == "CAMERA":
        b["camera"] = props(d)
    if o.type == "ARMATURE":
        b["bones"] = [(pb.name, stable(pb.bone.matrix_local), props(pb.bone),
                       stable(pb.matrix_basis), pb.rotation_mode, constraints(pb.constraints))
                      for pb in o.pose.bones]
    return b


def set_scene(s, f):
    bpy.context.window.scene = s
    s.frame_set(int(f), subframe=f % 1)
    return bpy.context.evaluated_depsgraph_get()


def evaluated(objects, dg, triangle_stats=False):
    data, stats = {}, {}
    for o in objects:
        eo = o.evaluated_get(dg)
        vals = [stable(eo.matrix_world), bool(eo.hide_render), bool(eo.hide_viewport),
                bool(eo.hide_get()), stable(eo.parent)]
        if eo.type in {"MESH","CURVE"}:
            m = eo.to_mesh()
            m.calc_loop_triangles()
            vals.append(digest(buf(m.vertices, "co", "f", 3).tobytes()
                               + buf(m.loop_triangles, "vertices", "i", 3).tobytes()))
            if triangle_stats:
                stats[o.name] = {"evaluated_vertices": len(m.vertices),
                                 "evaluated_triangles": len(m.loop_triangles)}
            eo.to_mesh_clear()
        elif eo.type == "ARMATURE":
            vals.append([(p.name, stable(p.matrix), p.head[:], p.tail[:]) for p in eo.pose.bones])
        data[o.name] = vals
    return data, stats


def snapshot(path, baseline=None):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    info = {}
    stage = {n: material(bpy.data.materials[n]) for n in (CHAR,)}
    if baseline:
        assert stage == baseline["material"]
    info["material"] = stage
    actions = {a.name: digest(repr(action(a)).encode()) for a in bpy.data.actions}
    if baseline:
        assert actions == baseline["actions"]
    info["actions"] = actions
    info["scenes"] = scenes = {}
    for name, collection in RODS.items():
        s = bpy.data.scenes[name]
        expected = baseline["scenes"][name] if baseline else None
        objects = sorted([o for o in s.objects if not o.name.startswith(PREVIEW_LIGHT)], key=lambda o: o.name)
        rod = s.collection.children[collection].objects
        dg = set_scene(s,1)
        overview = {
            "objects": {o.name: digest(repr(object_record(o, o.name in rod, s)).encode()) for o in objects},
            "scene": (s.frame_start,s.frame_end,s.frame_preview_start,s.frame_preview_end,s.use_preview_range,
                      s.render.fps,s.render.fps_base,s.camera.name,s.render.resolution_x,s.render.resolution_y,
                      [(m.name,m.frame) for m in s.timeline_markers]),
            "collections": [(c.name,c.hide_render,c.hide_viewport) for c in s.collection.children
                            if not c.name.startswith(PREVIEW_LIGHT)],
            "rod_parts": {},
            "frame_digests": {},
        }
        if expected:
            for k in ("scene","collections"):
                assert overview[k] == expected[k], (name,k)
            assert set(overview["objects"]) == set(expected["objects"]), name
            for o in overview["objects"]:
                assert overview["objects"][o] == expected["objects"][o], (name,o,"source contract")
            assert s.render.engine == "BLENDER_EEVEE_NEXT"
        _, tri = evaluated([o for o in rod if o.type in {"MESH","CURVE"}],dg,True)
        for o in rod:
            if o.name not in tri:
                continue
            mat, = o.data.materials
            uv = None
            if expected:
                assert mat.name in (ATLAS, WIRE, GOLD, FILAMENT)
                if o.type == "MESH":
                    assert mat.name == ATLAS and o.data.uv_layers.get(UV) is not None
                    uv = digest(buf(o.data.uv_layers[UV].data, "uv", "f", 2).tobytes())
                assert o.data.users == expected["rod_parts"][o.name]["data_users"]
                assert tri[o.name] == {k:v for k,v in expected["rod_parts"][o.name].items()
                                       if k.startswith("evaluated_")}
            else:
                assert mat.name == CLAY
            overview["rod_parts"][o.name] = {**tri[o.name], "material": mat.name,
                                              "data_users": o.data.users, "type": o.type}
            if uv:
                overview["rod_parts"][o.name]["styled_uv_signature"] = uv

        for f in (1,) if name == SOLO else FRAMES:
            dg = set_scene(s,f)
            e, _ = evaluated(objects, dg)
            h = {k:digest(repr(v).encode()) for k,v in e.items()}
            if expected:
                for k, val in h.items():
                    assert expected["frame_digests"][f][k] == val, (name,k,f,"evaluated parity")
            overview["frame_digests"][f] = h
        scenes[name] = overview
    return info


def main(candidate, report):
    assert sha(BASE) == BASE_SHA
    old = snapshot(BASE)
    new = snapshot(candidate, old)
    tex = bpy.data.images["Minnow v1 | pigments (sRGB)"]
    assert tex.packed_file and digest(tex.packed_file.data) == sha(HERE / "minnow-pigments.png")
    style = {n: material(bpy.data.materials[n]) for n in (ATLAS,WIRE,GOLD,FILAMENT)}
    for n in new["scenes"]:
        assert {p["material"] for p in new["scenes"][n]["rod_parts"].values()} == set(style)
    document = {
        "source_sha256": BASE_SHA, "candidate_sha256": sha(candidate),
        "blender": bpy.app.version_string,
        "comparison": "Exact digests of local/evaluated coordinates and topology; identical matrices, pose bones, visibility, constraints, camera framing, actions and NLA; character and UV preservation.",
        "equipped_frames_compared": FRAMES,
        "equipped_source_object_count_including_cameras_controls": len(new["scenes"][EQUIPPED]["objects"]),
        "standalone_scene": SOLO, "equipped_scene": EQUIPPED,
        "rod_material_count": 4, "rod_texture_count": 1,
        "rod_material_signatures": {n: s[0] for n,s in style.items()},
        "rod_texture": {"size": list(tex.size), "space": tex.colorspace_settings.name,
                        "packed_sha256": digest(tex.packed_file.data), "uv": UV, "opacity": "opaque"},
        "angler_accepted_material": CHAR, "angler_material_graph_signature": new["material"][CHAR][0],
        "angler_accepted_packed_atlas": new["material"][CHAR][1],
        "action_signatures": new["actions"],
        "scenes": {},
    }
    for n, raw in new["scenes"].items():
        p = raw["rod_parts"]
        document["scenes"][n] = {
            "parts": p,
            "evaluated_frame": 1,
            "evaluated_rod_triangles": sum(p[k]["evaluated_triangles"] for k in p),
            "evaluated_mesh_triangles": sum(p[k]["evaluated_triangles"] for k in p
                                            if p[k]["type"] == "MESH"),
            "evaluated_curve_triangles": sum(p[k]["evaluated_triangles"] for k in p
                                             if p[k]["type"] == "CURVE"),
            "camera_and_clock": raw["scene"],
            "evaluated_object_signature": digest(repr(raw["frame_digests"]).encode()),
        }
    bpy.ops.wm.open_mainfile(filepath=str(V4), load_ui=False)
    v4_char = material(bpy.data.materials[CHAR])
    assert v4_char == new["material"][CHAR], "Accepted V4 illustrated material/atlas diverged"
    document["angler_source_v4_sha256"] = sha(V4)
    assert sha(BASE) == BASE_SHA
    REVIEW.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(document,indent=2,ensure_ascii=False)+"\n")
    print("PASS — source and reopened candidate exact parity", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, default=OUT)
    parser.add_argument("--report", type=Path, default=REVIEW / "checks.json")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    main(args.candidate.resolve(), args.report.resolve())
