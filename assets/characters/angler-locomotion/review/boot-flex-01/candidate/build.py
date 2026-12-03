"""Weight-only flex of the Rough 01 boot assembly; GLB delta on mapped split rows."""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REVIEW = HERE.parents[1]
sys.path.insert(0, str(REVIEW / "garment-01/candidate"))
from delta import BASE, GLB, SHA, digest, locked, parts, side

STEM = HERE / "angler-boot-flex-01"
TRIAL_A = "--trial-a" in sys.argv
LANDMARKS = ({"foot_lock_z": .285, "upper_shin_z": .649, "toe_y": -.220, "vamp_y": -.088}
             if TRIAL_A else
             {"foot_lock_z": .265, "upper_shin_z": .613, "toe_y": -.220, "vamp_y": -.111})


def smooth(a, b, s):
    t = max(0., min(1., (s-a)/(b-a)))
    return t*t*(3.-2.*t)


def weight(p):
    """One spatial field on both overlapping shells, not independent ring offsets.

    Fade toward the pinned vamp and, more gently, toward the low heel counter.
    Full shin at the rim keeps the sock insertion and collar aperture in register.
    """
    _, y, z = p
    if not TRIAL_A and y<=LANDMARKS["toe_y"]:
        return 0.
    shift = 0. if TRIAL_A else .110*smooth(.395,.56,z)
    forward = smooth(LANDMARKS["toe_y"]-shift, LANDMARKS["vamp_y"]-shift, y)
    heel = smooth(.24, .46, y)
    bottom = LANDMARKS["foot_lock_z"] + (.035 if TRIAL_A else .052) * heel
    return forward * smooth(bottom, LANDMARKS["upper_shin_z"], z)


def stage():
    ctrl = locked()
    bpy.ops.wm.open_mainfile(filepath=str(BASE.with_suffix(".blend")), load_ui=False)
    bpy.context.preferences.filepaths.save_version = 0
    before, result = [GLB(ctrl[".glb"]) for _ in range(2)]
    rig = bpy.data.objects["Angler | skeleton"]
    changes, touched, diagnosis = {}, {}, {}
    for s in "LR":
        foot, shin = (rig.data.bones[k+"."+s] for k in ("foot", "shin"))
        assert foot.parent == shin and (foot.head_local-shin.tail_local).length < 1e-6
        boots = [o for o in parts() if side(o)==s and o.name.startswith(("Boot Cuff ", "Boot upper", "Boot collar"))]
        collar, = [o for o in boots if o.name.startswith("Boot Cuff ")]
        upper, = [o for o in boots if o.name.startswith("Boot upper")]
        pc = [collar.matrix_world@v.co for v in collar.data.vertices]
        collar.data.calc_loop_triangles()
        tc = [tuple(t.vertices) for t in collar.data.loop_triangles]
        bvh = BVHTree.FromPolygons(pc, tc, all_triangles=True)
        wc = [weight(v) for v in pc]
        diagnosis[s] = {"pivot_foot_head_shin_tail": tuple(foot.head_local),
                        "collar_24_point_rings_z_ranges": [[min(v.z for v in pc[i:i+24]),
                           max(v.z for v in pc[i:i+24])] for i in (0,24,48,72)],
                        "upper_19_point_sections_y": [float((upper.matrix_world@upper.data.vertices[i].co).y)
                                                        for i in range(0,len(upper.data.vertices),19)],
                        "parts_were_rigid_to": foot.name}
        for o in boots:
            positions = [o.matrix_world@v.co for v in o.data.vertices]
            slots, _ = before.match(o)
            assert [g.name for g in o.vertex_groups] == [foot.name]
            assert len(o.modifiers)==1 and o.modifiers[0].type=="ARMATURE"
            assert not o.modifiers[0].use_deform_preserve_volume
            assert all(len(v.groups)==1 and v.groups[0].group==0 and v.groups[0].weight==1.
                       for v in o.data.vertices)
            fg = o.vertex_groups[foot.name]
            sg = o.vertex_groups.new(name=shin.name)
            attrs = before.group(o)["attributes"]
            entries = changes[o.name] = []
            for i,p in enumerate(positions):
                attach = None
                if o == collar or o == upper:
                    w = weight(p)
                else:
                    # Attach both sides of the thin existing trims to the same
                    # field through the actual closest shell triangle; no loose rigid strips.
                    h, _, tid, dist = bvh.find_nearest(p)
                    tri = tc[tid]
                    uvw = barycentric_transform(h, *(pc[j] for j in tri),
                                               Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1)))
                    w = sum(float(q)*wc[j] for q,j in zip(uvw,tri))
                    attach = {"face": tid, "barycentric": tuple(uvw), "offset_u": dist}
                w = float(np.float32(max(0., min(1., w))))
                if w <= 1e-7:
                    continue
                fw = float(np.float32(1.-w))
                sg.add([i], w, "REPLACE")
                if fw:
                    fg.add([i],fw,"REPLACE")
                    # Preserve the existing foot joint in lane 0 whenever nonzero.
                    joints, weights = [before.index[foot.name],before.index[shin.name],0,0], [fw,w,0.,0.]
                else:
                    fg.remove([i])
                    joints, weights = [before.index[shin.name],0,0,0], [1.,0.,0.,0.]
                ids = slots[i]
                for k, value in (("JOINTS_0",joints),("WEIGHTS_0",weights)):
                    acc = attrs[k]
                    rows = result.access(acc)
                    if np.any(rows[ids] != value):
                        assert not touched.setdefault(acc,set()).intersection(ids)
                        touched[acc].update(ids)
                        rows[ids] = value
                entries.append({"vertex":i,"glb_rows":ids,"foot":fw,"shin":w,
                                **({"trim_parent":attach} if attach is not None else {})})
            o.data.update()
            assert entries
    spans = set()
    for i,ids in touched.items():
        b,r = before.access(i),result.access(i)
        assert set(np.flatnonzero(np.any(b!=r,axis=1)))==ids
        ac = before.doc["accessors"][i]
        assert not ({"min","max"} & ac.keys()), ac
        view = before.doc["bufferViews"][ac["bufferView"]]
        start = view.get("byteOffset",0)+ac.get("byteOffset",0)
        stride = r.dtype.itemsize*r.shape[1]
        spans.update(k for row in ids for k in range(start+row*stride,start+(row+1)*stride))
    diff = {i for i,(b,r) in enumerate(zip(before.buf,result.buf)) if b!=r}
    assert diff and diff<=spans and before.header==result.header
    if "--verify-rebuild" in sys.argv:
        raw = STEM.with_suffix(".glb").read_bytes()
        assert result.serialize()==raw
        print("Rebuilt GLB bit-identical:",digest(raw))
        return
    bpy.ops.wm.save_as_mainfile(filepath=str(STEM.with_suffix(".blend")), compress=True)
    STEM.with_suffix(".glb").write_bytes(result.serialize())
    manifest = {"locked":SHA, "sha":{ext:digest(STEM.with_suffix(ext).read_bytes()) for ext in SHA},
                "rest_diagnosis":diagnosis, "field":LANDMARKS, "changed":changes,
                "export_diff":{"changed_bin_bytes":len(diff), "header_identical":True,
                               "changed_accessor_rows":{i:sorted(ids) for i,ids in touched.items()}}}
    STEM.with_suffix(".json").write_text(json.dumps(manifest,indent=2)+"\n")


if __name__=="__main__":
    stage()
