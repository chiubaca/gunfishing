"""Exact-GLB geometry + surface witness survey on the locked 60 Hz Riverside trace.

Blender 4.5 --factory-startup --python-exit-code 1 --python probe.py -- control A B
Add --details after browser captures to render the same posed, mapped GLB triangles.
"""
from collections import Counter
import gzip
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from delta import BASE, GLB, HERE, REVIEW, Z_UP, digest, locked, parts

DIAG = REVIEW / "rough-02/boot-diagnosis"
sys.path.insert(0, str(DIAG))
from probe import Boot, camera, region, visible, strict_witnesses, wall_crossings

STEM = {"control": BASE, "A": HERE/"trial-A", "A2": HERE/"trial-A2", "B": HERE/"trial-B", "stage": HERE/"angler-garment-01"}
SAMPLES = REVIEW / "rough-01/gameplay/candidate-samples.jsonl"
ROWS = list(map(json.loads, SAMPLES.read_text().splitlines()))
TICKS = (0, 196, 258, 309, 314, 315, 316, 317, 318, 319, 320, 358, 359, 360, 436, 525, 550,
         584, 605, 606, 607, 608, 609, 610, 627, 628, 629, 648, 679, 715, 752, 842, 870, 936, 1033, 1092, 1189)
DETAILS = ((0, "R", "sock"), (314, "R", "sock"), (316, "R", "sock"), (318, "R", "sock"),
           (359, "R", "roll"), (606, "R", "sock"), (608, "R", "roll"), (610, "R", "roll"),
           (628, "L", "roll"), (870, "L", "sock"))


def topology(objects):
    topo = {}
    for o in objects:
        o.data.calc_loop_triangles()
        topo[o.name] = ([tuple(t.vertices) for t in o.data.loop_triangles],
                        set(Counter(k for p in o.data.polygons for k in p.edge_keys).values()) == {2})
    return topo


def rig_snapshot():
    a = bpy.data.objects["Angler | skeleton"]
    def vec(x):
        return tuple(x)
    def mat(x):
        return tuple(map(tuple, x))
    def transform(o):
        return (mat(o.matrix_basis), mat(o.matrix_parent_inverse), o.rotation_mode)
    bones = {b.name: (mat(b.matrix_local), b.parent.name if b.parent else None, b.use_deform,
                      vec(b.head_local), vec(b.tail_local)) for b in a.data.bones}
    tracks = [(n.name, n.mute, [(s.name, s.action.name, s.frame_start, s.frame_end, s.action_frame_start,
                     s.action_frame_end, s.blend_type, s.influence, s.scale, s.repeat) for s in n.strips])
              for n in a.animation_data.nla_tracks]
    actions = {}
    for action in bpy.data.actions:
        actions[action.name] = [(slot.identifier, [(f.data_path, f.array_index, f.extrapolation,
            [(vec(k.co), vec(k.handle_left), vec(k.handle_right), k.handle_left_type, k.handle_right_type,
              k.interpolation, k.easing) for k in f.keyframe_points]) for lay in action.layers for strip in lay.strips
            if (bag := strip.channelbag(slot, ensure=False)) for f in bag.fcurves]) for slot in action.slots]
    objects = {o.name: (o.type, o.parent.name if o.parent else None, transform(o)) for o in bpy.context.scene.objects}
    packed = {im.name: (tuple(im.size),im.colorspace_settings.name,digest(im.packed_file.data))
              for im in bpy.data.images if im.packed_file}
    return bones, tracks, actions, objects, packed


def mesh_snapshot():
    result = {}
    for o in bpy.context.scene.objects:
        if o.type != "MESH":
            continue
        d = o.data
        result[o.name] = dict(positions=[tuple(v.co) for v in d.vertices],
             weights=[{o.vertex_groups[g.group].name: g.weight for g in v.groups} for v in d.vertices],
             polys=[(tuple(p.vertices), p.use_smooth, p.material_index) for p in d.polygons],
             edges=[(tuple(e.vertices),e.use_edge_sharp) for e in d.edges],
             uv=[(u.name, [tuple(i.uv) for i in u.data]) for u in d.uv_layers],
             materials=[m.name if m else None for m in d.materials])
    return result


class Replay:
    def __init__(self, mode, topo):
        path = STEM[mode]
        runtime = self.runtime = GLB(path.with_suffix(".glb").read_bytes())
        self.index = runtime.index
        self.data = {}
        for o in parts():
            slots, actual = runtime.match(o)
            assert Counter(tuple(sorted(t)) for t in actual) == Counter(tuple(sorted(t)) for t in topo[o.name][0]), o.name
            a = runtime.group(o)["attributes"]
            p, j, w = (runtime.access(a[n]) for n in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
            for ids in slots:
                for ar in (p, j, w):
                    assert np.all(ar[ids] == ar[ids[0]])
            ids = [ii[0] for ii in slots]
            self.data[o.name] = np.c_[p[ids], np.ones(len(ids))], j[ids], w[ids]
        node = os.environ.get("NODE", shutil.which("node") or str(Path.home()/".nvm/versions/node/v22.21.1/bin/node"))
        poses = subprocess.check_output([node, str(DIAG/"replay-pose.mjs"), str(path.with_suffix(".glb")), str(SAMPLES)])
        self.poses = np.frombuffer(poses,dtype=np.float64).reshape(-1,len(self.index),4,4).transpose(0,1,3,2)

    def points(self, i, names=None):
        mats = self.poses[i]
        return {n: np.einsum("vk,vkij,vj->vi", w, mats[j], p)[:, :3]
                for n in (self.data if names is None else names) for p, j, w in (self.data[n],)}


def load(mode):
    bpy.ops.wm.open_mainfile(filepath=str(STEM[mode].with_suffix(".blend")), load_ui=False)


def check_bind(boots):
    pts = {o.name: np.array([o.matrix_world @ v.co for v in o.data.vertices]) for o in parts()}
    assert not any(b.candidates(pts, np.eye(4)) for b in boots.values()), "New bind exterior"


def setup(modes):
    controls = locked()
    load("control")
    objs = parts()
    topo = topology(objs)
    boots = {s: Boot(objs, s, topo) for s in "LR"}
    rig, meshes = rig_snapshot(), mesh_snapshot()
    ctrl = Replay("control", topo)
    check_bind(boots)
    out, source = {"control": ctrl}, {}
    for mode in modes:
        if mode == "control":
            continue
        load(mode)
        check_bind(boots)
        manifest = json.loads(STEM[mode].with_suffix(".json").read_text())
        for ext, sha in manifest["sha"].items():
            assert digest(STEM[mode].with_suffix(ext).read_bytes()) == sha
        assert rig_snapshot() == rig, (mode, "object, rig or motion change")
        mw = mesh_snapshot()
        allowed = manifest["changed"]
        source[mode] = {}
        assert mw.keys() == meshes.keys()
        for name,before in meshes.items():
            if name not in allowed:
                assert mw[name] == before, name
                continue
            changed = allowed[name]
            key = "weights" if name.startswith("Sock •") else "positions"
            n = bpy.data.objects[name]
            after = mw[name]
            for k in before.keys() - {key}:
                assert before[k] == after[k], (mode, name, k)
            assert {i for i, (p, q) in enumerate(zip(before[key], after[key])) if p != q} == {r["vertex"] for r in changed}
            for r in changed:
                a, b = r["before"], r["after"]
                if key == "positions":
                    a, b = tuple(a), tuple(b)
                assert (a,b) == (before[key][r["vertex"]], after[key][r["vertex"]])
            source[mode][name] = {key: len(changed), "topology_UV_materials_unchanged": True,
                                  "all_other_vertices_unchanged": True,
                                  "vertex_group_names": [g.name for g in n.vertex_groups]}
        current = Replay(mode, topo)
        assert np.array_equal(current.poses, ctrl.poses), (mode, "mixer pose change")
        assert ctrl.runtime.doc == current.runtime.doc, (mode, "GLB JSON change")
        for n in ctrl.data:
            if n not in allowed:
                assert all(np.array_equal(p, q) for p,q in zip(current.data[n], ctrl.data[n])), (mode,n)
        # Read back the exact saved GLB bytes and check changed rows against its source manifest.
        reconstructed = GLB(controls[".glb"])
        used = set()
        for name, changed in allowed.items():
            o = bpy.data.objects[name]
            a = current.runtime.group(o)["attributes"]
            for attr in (("JOINTS_0","WEIGHTS_0") if name.startswith("Sock •") else ("POSITION",)):
                access = a[attr]
                ids = [i for r in changed for i in r["glb_rows"]]
                assert not any((access,i) in used for i in ids)
                used.update((access,i) for i in ids)
                reconstructed.access(access)[ids] = current.runtime.access(access)[ids]
        assert reconstructed.serialize() == STEM[mode].with_suffix(".glb").read_bytes(), (mode, "unscoped GLB byte diff")
        out[mode] = current
    return out, boots, topo, source


def witnesses(replay, bones, topo, row, control_pts=None):
    i = row["tick"]
    pts = replay.points(i)
    near = []
    for side,b in bones.items():
        if control_pts is not None:
            for n in [*b.boot.values(), *b.trim, b.body["skin"]]:
                assert np.array_equal(control_pts[n], pts[n]), (i, side, n)
            sock = b.body["sock"]
            assert np.array_equal(control_pts[sock][:32],pts[sock][:32]), (i,side,"sock top/shoulder")
        mat = replay.poses[i, replay.index["foot."+side]] @ np.array(Z_UP.inverted())
        near += b.candidates(pts, mat)
    vis = visible(row, pts, topo, near)
    confirmed = strict_witnesses(vis, bones, pts, topo)
    cells = {}
    for s,b in bones.items():
        for part in b.body:
            for shell in ("upper","collar"):
                def select(xs):
                    return [r for r in xs if (r["side"],r["part"],r["boot"]) == (s,part,shell)]
                rs, vs, cs = map(select, (near,vis,confirmed))
                crossings = wall_crossings(b,part,shell,pts,topo)
                if not rs and not crossings:
                    continue
                cells[f"{s}/{part}/{shell}"] = {
                    "wall_pairs": len(crossings),
                    "crossing_cloth_triangles": sorted({t for t,_ in crossings}),
                    "raw_outside_max": max((r["outside_by"] for r in rs),default=0.),
                    "visible_px_proxy": sum(r["pixels"] for r in vs),
                    "visible_samples": len(vs),
                    "strict_px_proxy": sum(r["pixels"] for r in cs),
                    "strict_max_excess": max((r["outside_by"] for r in cs),default=0.),
                    "strict_samples": len(cs),
                    "witness": max(cs, key=lambda p:p["pixels"],default=None),
                }
    return cells, pts


def leverage(replays, boots, topo):
    """Geometric weight leverage (not an acceptance pass).

    At fixed control pose, interpolate only insertion-ring positions between
    evaluated shin and foot endpoints. At t316/t606 compare exact pixel-centre
    garment/skin face ownership over the affected region to bound a second trial.
    """
    output = {}
    for tick in (315,316,317,318,605,606,607,608,628):
        limb = "L" if tick == 628 else "R"
        boot = boots[limb]
        sock = boot.body["sock"]
        row = ROWS[tick]
        p0,p1 = [replays[m].points(tick) for m in ("control","A")]
        assert np.array_equal(p0[sock][:32],p1[sock][:32])
        origin,axes,rays = patch_rays(row, p0, boot)
        base = owners(origin,rays,p0,topo)
        out = {}
        # Left topology mirrors by X, but arc index 0 is front on both.
        ss = -1 if limb == "R" else 1
        for arc in ("full","outside","rear"):
            for pct in (10,20,30,40,50,60,70,80,90,100):
                sector = np.arange(16) * np.pi / 8
                w = np.ones(len(sector)) if arc == "full" else (
                    np.clip(.5 + ss*np.sin(sector), 0, 1) if arc=="outside" else np.clip(.5-np.cos(sector), 0, 1))
                p = p0.copy()
                p[sock] = p0[sock].copy()
                p[sock][32:] += pct*.01*w[:,None]*(p1[sock][32:]-p0[sock][32:])
                now = owners(origin,rays,p,topo)
                skin,upper,collar,roll = (boot.body["skin"],boot.boot["upper"],boot.boot["collar"],boot.body["roll"])
                out[f"{arc}-{pct}"] = dict(sock_to_boot=int(np.sum((base==sock)&np.isin(now,[upper,collar]))),
                     new_skin=int(np.sum((base!=skin)&(now==skin))), new_roll=int(np.sum((base!=roll)&(now==roll))),
                     lost_outline=int(np.sum((base!="")&(now==""))), gained_outline=int(np.sum((base=="")&(now!=""))))
        output[tick] = {"crop":axes,"bounds":out}
        print("Native ray leverage at", tick, flush=True)
    (HERE/"sock-leverage.json").write_text(json.dumps(output,indent=2)+"\n")


def patch_rays(row, pts, b):
    """Native pixel centres in the aimed lower area, no colour classifier or subsampling."""
    cam, _, _ = camera(row)
    inv = cam.inverted()
    pixel = 450/math.tan(math.radians(row["camera"]["fov"])/2)
    pr = np.asarray([inv@Vector(v) for v in pts[b.body["sock"]]])
    proj = pr[:,:2] * (pixel / -pr[:,2,None]) * np.array([1,-1]) + [720,450]
    x0,y0 = np.floor(proj.min(axis=0)-4).astype(int)
    x1,y1 = np.ceil(proj.max(axis=0)+4).astype(int)
    x,y = np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5)
    ray = np.c_[(x.ravel()-720)/pixel,(450-y.ravel())/pixel,np.full(x.size,-1.)]
    return cam.translation, [int(x0),int(y0),int(x1),int(y1)], ray @ np.array(cam.to_3x3()).T


def owners(origin, rays, points, topo):
    pp, tris, ids = [], [], []
    for n, vs in points.items():
        k = len(pp)
        pp.extend(vs)
        tris.extend(tuple(v+k for v in t) for t in topo[n][0])
        ids.extend([n]*len(topo[n][0]))
    bvh = BVHTree.FromPolygons(pp,tris,all_triangles=True)
    out = []
    for ray in rays:
        # The single exported material is double-sided, so count the nearest face of either orientation.
        _,_,k,_ = bvh.ray_cast(origin,Vector(ray))
        out.append("" if k is None else ids[k])
    return np.asarray(out)


def summary(survey):
    results = {}
    for mode,data in survey.items():
        for ti,cells in data.items():
            for k,v in cells.items():
                dst = results.setdefault(mode,{}).setdefault(k, {"crossing_ticks": 0, "summed_wall_pairs": 0,
                    "strict_ticks": 0,"summed_strict_px_proxy": 0.,"peak_strict_px_proxy": [0.,None],
                    "peak_strict_excess": [0.,None], "strict_ticks_by_segment": {}, "broad_visible_ticks": 0})
                dst["crossing_ticks"] += bool(v["wall_pairs"])
                dst["summed_wall_pairs"] += v["wall_pairs"]
                dst["broad_visible_ticks"] += bool(v["visible_samples"])
                if v["strict_samples"]:
                    dst["strict_ticks"] += 1
                    dst["summed_strict_px_proxy"] += v["strict_px_proxy"]
                    for measure, key in (("strict_px_proxy","peak_strict_px_proxy"),("strict_max_excess","peak_strict_excess")):
                        if v[measure] > dst[key][0]:
                            dst[key] = [v[measure],ti]
                    seg = region(ti)
                    dst["strict_ticks_by_segment"][seg] = dst["strict_ticks_by_segment"].get(seg,0) + 1
    return results


def survey(replays, boots, topo, source, selected=False):
    all_rows = {m:{} for m in replays}
    max_low_error = (0, None)
    for row in ROWS:
        i = row["tick"]
        if row["model"] != "locomotion" or (selected and i not in TICKS):
            continue
        all_rows["control"][i], control = witnesses(replays["control"], boots, topo, row)
        for side,b in boots.items():
            low = min(float(np.min(control[n][mask,2])) for n in (*b.boot.values(),*b.trim)
                       if np.any(mask:=replays["control"].data[n][0][:,1]<=.18))
            err = abs(low-row["feet"][side]["low"][1])
            if err > max_low_error[0]:
                max_low_error = err, (i,side)
        for m in replays.keys() - {"control"}:
            all_rows[m][i], _ = witnesses(replays[m], boots, topo, row, control)
        if i % 120 == 0:
            print("Replay geometry t", i, flush=True)
    assert max_low_error[0] < .00003, max_low_error
    if "stage" in replays and not source["stage"]:
        assert all_rows["stage"] == all_rows["control"]
    few = {m:{i:table[i] for i in TICKS if i in table} for m,table in all_rows.items()}
    payload = {"processed_locomotion_ticks": len(all_rows["control"]), "scope": source,
        "all_31_joint_pose_matrices_exact": True, "both_boots_all_vertex_paths_exact": True,
        "both_upper_sock_rings_all_vertex_paths_exact": True,
        "bind_exterior_witnesses": 0,
        "max_reconstructed_browser_low_sole_error_u": max_low_error,
        "wall_scan": summary(all_rows), "selected": few}
    label = "-".join(replays) + ("-selected" if selected else "")
    (HERE/("metrics-"+label+".json")).write_text(json.dumps(payload,indent=2)+"\n")
    if not selected:
        (HERE/("survey-"+label+".json.gz")).write_bytes(gzip.compress(json.dumps(all_rows,separators=(",",":")).encode(),mtime=0))


def details(replays, boots, topo):
    """Use the UV/atlas from the control with posed coordinates from each exact export."""
    load("control")
    scene = bpy.context.scene
    for o in scene.objects:
        if o.type == "MESH":
            o.hide_render = o.name not in topo
    for o in parts():
        for m in o.modifiers:
            m.show_render = m.show_viewport = False
    mat = bpy.data.materials["Character • illustrated colour"]
    ns, ls = mat.node_tree.nodes, mat.node_tree.links
    emission = ns.new("ShaderNodeEmission")
    ls.new(next(n for n in ns if n.type == "TEX_IMAGE").outputs["Color"], emission.inputs["Color"])
    ls.new(emission.outputs[0], next(n for n in ns if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16
    scene.render.use_freestyle = False
    width, height = scene.render.resolution_x, scene.render.resolution_y = (480,344)
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value = (.17,.215,.25,1)
    cam = scene.camera
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1.85
    out = HERE/"side-stills"
    out.mkdir(exist_ok=True)
    info = {}
    ticks_a = {0,314,316,318,606,608,628,870}
    ticks_b = {0,359,608,610,628,870}
    for i,limb,part in DETAILS:
        row = ROWS[i]
        b = boots[limb]
        p0 = replays["control"].points(i)
        xyz = np.concatenate([p0[b.body["sock"]],p0[b.boot["upper"]],p0[b.body["roll"]],p0[b.boot["sole"]]])
        aim = Vector((xyz.max(axis=0)+xyz.min(axis=0))*.5)
        axis = camera(row)[0].translation - aim
        axis.z = 0
        if limb == "L":
            # Look at the far limb's outer edge instead of hiding it behind the near boot.
            axis.x = abs(axis.x)
        axis.normalize()
        axis.z = .18
        cam.location = aim + axis * 9
        cam.rotation_euler = (aim - cam.location).to_track_quat("-Z", "Y").to_euler()
        info[i] = {"side":limb,"target":part,"ortho_center":list(aim),"ortho_axis":list(axis),"modes":{}}
        for mode,replay in replays.items():
            if (mode in ("A","A2") and i not in ticks_a) or (mode=="B" and i not in ticks_b):
                continue
            cells, pts = witnesses(replay,boots,topo,row)
            for name,verts in pts.items():
                o = bpy.data.objects[name]
                inv = o.matrix_world.inverted()
                for v,p in zip(o.data.vertices,verts):
                    v.co = inv @ Vector(p)
                o.data.update()
            bpy.context.view_layer.update()
            opt = [r["witness"] for k,r in cells.items()
                   if k.split("/")[0] == limb and k.split("/")[1] == part and r["witness"] is not None]
            if opt:
                r = max(opt,key=lambda p:p["pixels"])
                pp = world_to_camera_view(scene,cam,Vector(r["pos"]))
                info[i]["modes"][mode] = {"gameplay_reticle":r["px"],"detail_projection":[pp.x*width,(1-pp.y)*height],
                                          "wall":r["boot"]}
            else:
                info[i]["modes"][mode] = None
            scene.render.filepath = str(out/f"{mode}-{i:04}.png")
            bpy.ops.render.render(write_still=True)
    (HERE/"side-stills.json").write_text(json.dumps(info,indent=2)+"\n")


def main():
    modes = sys.argv[sys.argv.index("--") + 1:]
    replays, boots, topo, src = setup([m for m in modes if m in STEM])
    if "--details" in modes:
        details(replays, boots, topo)
    elif "--leverage" in modes:
        leverage(replays, boots, topo)
    else:
        survey(replays, boots, topo, src, selected="--selected" in modes)


if __name__ == "__main__":
    main()
