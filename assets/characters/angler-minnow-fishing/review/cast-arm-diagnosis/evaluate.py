"""Read-only Blender diagnostic: render frozen candidate, sample evaluated arm geometry.

blender -b --factory-startup path/to/rough-v1.blend -t 4 --python-exit-code 1 \
  --python evaluate.py -- /private/scratch
"""
import gzip
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = Path(__file__).resolve().parent
SOURCE = OUT.parents[1] / "source/rough-v1"
PIN = "093110226fe2cf658678428ccb2d597c6d6d3a2e4097eeeed8b63720d88af4e4"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE))
from build_rough import OBLIQUE, OFFSET, SCENE, selected_scene

PARTS = dict(arm="Arm • bending loops", sleeve="Sleeve • folded cotton",
             cuff="Glove • squared gauntlet", palm="Fingerless palm")
JOINTS = ("upper_arm", "forearm", "hand")
DIGITS = [f"Digit {i} • {p}" for i in range(4) for p in ("glove sleeve", "tip")] + ["Thumb • exposed tip"]
TORSO = {"shirt": "Undershirt • fitted linen", "vest_R": "Vest • right leaf",
         "vest_L": "Vest • left leaf", "hood_R": "Hood • rolled throat -1",
         "hood_L": "Hood • rolled throat 1", "hood_back": "Hood • draped back",
         "hood_cowl": "Hood • overlapping back cowl"}
GEAR = {"cork": "Cork profile proxy.001", "reel": "Reel housing.001",
        "spool": "Spool | stepped flange.001", "knob": "Single winding knob.001"}
W, H = 704, 572
PIXEL_BOX = (239, 294, 490, 463)
IDS = ["other", "vest_and_shirt", "hood", "rod"] + [
    f"{p}_{side}" for side in "RL" for p in ("sleeve", "arm", "cuff", "hand")
]


def src_hash():
    return hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()


def set_frame(s, f):
    s.frame_set(int(f), subframe=f % 1)


def norm(a, **kwargs):
    return np.linalg.norm(a, **kwargs)


def angle(a, b):
    return float(math.degrees(math.acos(np.clip(np.dot(a, b) / (norm(a)*norm(b)), -1, 1))))


def length_stats(values):
    return list(map(float, (min(values), np.median(values), max(values))))


class Surface:
    def __init__(self, obj, dg):
        ev = obj.evaluated_get(dg)
        m = ev.to_mesh()
        try:
            self.points = np.array([ev.matrix_world @ v.co for v in m.vertices])
            self.faces = [tuple(p.vertices) for p in m.polygons]
            m.calc_loop_triangles()
            self.tris = np.array([tuple(t.vertices) for t in m.loop_triangles])
        finally:
            ev.to_mesh_clear()
        edges = Counter(tuple(sorted((a, b))) for p in self.faces for a, b in zip(p, p[1:] + p[:1]))
        self.closed = bool(edges) and all(c == 2 for c in edges.values())
        self.bvh = BVHTree.FromPolygons(self.points, self.tris, all_triangles=True)

    def signed_nearest(self, points):
        # Exact nearest triangle distance for each sample; sign comes from
        # absolute winding number, not from interpolated or mirrored normals.
        assert self.closed
        a, b, c = (self.points[self.tris[:, i]][None, :, :] - points[:, None, :] for i in range(3))
        dot = lambda p, q: np.einsum("ijk,ijk->ij", p, q)
        na, nb, nc = (norm(p, axis=-1) for p in (a, b, c))
        w = np.abs(np.arctan2(dot(a, np.cross(b, c)),
                    na*nb*nc + dot(a, b)*nc + dot(b, c)*na + dot(c, a)*nb).sum(axis=1)) / (2*math.pi)
        distances = np.array([self.bvh.find_nearest(p)[3] for p in points])
        return np.where(w > .5, -distances, distances)

    def rings(self):
        # Verified against frozen loft topology (two 12-gon end caps and
        # 12 same-index longitudinal edges between every successive ring).
        assert self.closed and len(self.points) % 12 == 0
        n = len(self.points)
        assert {frozenset(p) for p in self.faces if len(p) == 12} == {
            frozenset(range(12)), frozenset(range(n-12, n))}
        edges = {frozenset((a, b)) for p in self.faces for a, b in zip(p, p[1:] + p[:1])}
        assert all(frozenset((i, i+12)) in edges for i in range(n-12))
        return self.points.reshape(-1, 12, 3)

    def crossings(self, other):
        return len(self.bvh.overlap(other.bvh))


def ring_stats(rings, rest):
    c = rings.mean(axis=1)
    radii = norm(rings - c[:, None, :], axis=-1)
    spans = norm(rings[:, :6, :] - rings[:, 6:, :], axis=-1)
    return {
        "centers_world_BU": c.tolist(),
        "ring_radial_min_median_max_BU": [length_stats(r) for r in radii],
        "opposite_vertex_span_min_median_max_BU": [length_stats(r) for r in spans],
        "neighbor_center_step_BU": norm(np.diff(c, axis=0), axis=-1).tolist(),
        "neighbor_edge_min_median_max_BU": [length_stats(r) for r in norm(np.diff(rings, axis=0), axis=-1)],
        "neighbor_edge_ratio_to_bind_min_median_max": [
            length_stats(r) for r in norm(np.diff(rings, axis=0), axis=-1) /
            norm(np.diff(rest, axis=0), axis=-1)
        ],
    }


def interface(a, b, a_id, b_id):
    # Bone/garment openings are independent capped lofts. Quantify nested
    # centerline, axial registration, and mesh contact separately.
    ra, rb = a.rings(), b.rings()
    r, s = ra[a_id], rb[b_id]
    ca, cb = r.mean(axis=0), s.mean(axis=0)
    next_s = rb[b_id+1 if b_id+1 < len(rb) else b_id-1].mean(axis=0)
    axis = next_s - cb if b_id+1 < len(rb) else cb - next_s
    axis /= norm(axis)
    return {
        "ring_center_distance_BU": float(norm(ca-cb)),
        "ring_center_axial_a_minus_b_BU": float(np.dot(ca-cb, axis)),
        "triangle_crossings": a.crossings(b),
        "a_ring_center_signed_to_b_BU": float(b.signed_nearest(ca[None, :])[0]),
        "b_ring_center_signed_to_a_BU": float(a.signed_nearest(cb[None, :])[0]),
        "a_ring_vertices_signed_to_b_min_median_max_BU": length_stats(b.signed_nearest(r)),
        "b_ring_vertices_signed_to_a_min_median_max_BU": length_stats(a.signed_nearest(s)),
    }


def geometry(s, f, rest, objects, rig, game):
    dg = bpy.context.evaluated_depsgraph_get()
    er = rig.evaluated_get(dg)
    lookup = er.data.bones if f == "bind" else er.pose.bones
    verts = {k: Surface(obj, dg) for k, obj in objects.items()}
    proj = lambda p: project(s, game, p)
    report = {}
    for side in "RL":
        surf = {k: verts[k+"_"+side] for k in PARTS}
        bones = [lookup[j+"."+side] for j in JOINTS]
        chain = np.array([(er.matrix_world @ (b.head_local if f == "bind" else b.head),
                           er.matrix_world @ (b.tail_local if f == "bind" else b.tail)) for b in bones])
        v = chain[:,1]-chain[:,0]
        px = np.array([[proj(a), proj(b)] for a, b in chain])
        report[side] = {
            "chain_head_tail_world_BU": chain.tolist(),
            "chain_head_tail_gameplay_px_depth_BU": px.tolist(),
            "chain_segment_lengths_BU": norm(v, axis=-1).tolist(),
            "elbow_and_wrist_endpoint_gaps_BU": norm(chain[:-1,1]-chain[1:,0], axis=-1).tolist(),
            "elbow_bend_from_straight_deg": angle(v[0], v[1]),
            "wrist_bend_from_straight_deg": angle(v[1], v[2]),
            "shoulder_to_wrist_BU": float(norm(chain[0,0]-chain[2,0])),
            "segment_projected_lengths_px": norm(px[:,1,:2]-px[:,0,:2], axis=-1).tolist(),
            "rings": {k: ring_stats(m.rings(), rest[k+"_"+side]) for k, m in surf.items()},
            "interfaces": {
                "sleeve_hem_arm_at_elbow": interface(surf["sleeve"], surf["arm"], 7, 2),
                "gauntlet_proximal_arm": interface(surf["cuff"], surf["arm"], 0, 5),
                "gauntlet_distal_palm_base": interface(surf["cuff"], surf["palm"], 3, 0),
            },
            "torso_triangle_crossings": {
                k: {t: surf[k].crossings(verts[t]) for t in TORSO} for k in PARTS
            },
            "gear_triangle_crossings": {
                k: {t: surf[k].crossings(verts[t]) for t in GEAR} for k in PARTS
            },
        }
        if side == "L":
            # Garment intersections also occur outside this phase. Record
            # negative depths on limb surface samples if the garment is closed.
            report[side]["wardrobe_sample_min_signed_BU"] = {}
            for limb in ("cuff", "palm"):
                limb_mesh = surf[limb]
                tri = limb_mesh.points[limb_mesh.tris]
                samples = np.concatenate([limb_mesh.points, tri.mean(axis=1),
                                          (tri + np.roll(tri, 1, axis=1)).reshape(-1,3)/2])
                for garment in ("shirt", "vest_L"):
                    g = verts[garment]
                    report[side]["wardrobe_sample_min_signed_BU"][limb+"_"+garment] = (
                        float(g.signed_nearest(samples).min()) if g.closed else None)
    hands = [[verts[f"{part}_{side}"] for part in ("palm", "cuff", *DIGITS)] for side in "RL"]
    report["R_to_L_hand_triangle_crossings"] = sum(a.crossings(b) for a in hands[0] for b in hands[1])
    elbows = [report[side]["chain_head_tail_gameplay_px_depth_BU"][1][0][:2] for side in "RL"]
    report["R_vs_L_elbow_projected_distance_px"] = float(norm(np.subtract(*elbows)))
    return report


def project(s, cam, p, width=W, height=H):
    x, y, z = world_to_camera_view(s, cam, Vector(p))
    return (x*width, (1-y)*height, z)


def projection(s, game, objects, scratch, f, matched):
    """Orthographic depth raster of evaluated geometry at native pixel centers.

    This is an independent binary visibility measurement, not a claimed
    Workbench silhouette match. No lighting, AA, backface culling or shadows.
    """
    x0, y0, x1, y1 = PIXEL_BOX
    depth = np.full((len(IDS), y1-y0, x1-x0), np.inf, dtype=np.float32)
    labels = {obj.name: k for k, obj in objects.items()}
    gear = {o.name for o in bpy.data.objects[OFFSET].children_recursive}
    dg = bpy.context.evaluated_depsgraph_get()
    origin = np.array(project(s, game, (0, 0, 0)))
    mat = np.array([np.array(project(s, game, p))-origin for p in np.eye(3)])
    for obj in s.objects:
        if obj.type not in ("MESH", "CURVE") or obj.hide_render:
            continue
        k = labels.get(obj.name, "")
        if k.startswith(("Digit ", "Thumb •", "palm_")):
            k = "hand_" + k[-1]
        elif k.startswith("hood"):
            k = "hood"
        elif k.startswith(("shirt", "vest")):
            k = "vest_and_shirt"
        elif obj.name in gear:
            k = "rod"
        dst = depth[IDS.index(k) if k in IDS else 0]
        ev = obj.evaluated_get(dg)
        m = ev.to_mesh()
        if m is None:
            continue
        try:
            if not len(m.vertices):
                continue
            p = np.array([ev.matrix_world @ v.co for v in m.vertices]) @ mat + origin
            if (p[:,0].min() >= x1 or p[:,1].min() >= y1 or
                p[:,0].max() <= x0 or p[:,1].max() <= y0):
                continue
            m.calc_loop_triangles()
            if not len(m.loop_triangles):
                continue
            t = p[np.array([tuple(t.vertices) for t in m.loop_triangles])]
        finally:
            ev.to_mesh_clear()
        # Each triangle visits only its clipped pixel bounding box.
        lo = np.ceil(t.min(axis=1)[:,:2]-.5).astype(int)
        hi = np.floor(t.max(axis=1)[:,:2]-.5).astype(int)+1
        lo = np.maximum(lo, [x0, y0])
        hi = np.minimum(hi, [x1, y1])
        for i in np.flatnonzero((hi > lo).all(axis=1)):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t[i]
            lx, ly = lo[i]
            hx, hy = hi[i]
            den = (bx-ax)*(cy-ay)-(by-ay)*(cx-ax)
            if abs(den) < 1e-12:
                continue
            yy, xx = np.ogrid[ly:hy, lx:hx]
            xx, yy = xx+.5-ax, yy+.5-ay
            u = (xx*(cy-ay)-yy*(cx-ax))/den
            v = (yy*(bx-ax)-xx*(by-ay))/den
            valid = (u >= 0) & (v >= 0) & (u+v <= 1)
            patch = dst[ly-y0:hy-y0, lx-x0:hx-x0]
            np.minimum(patch, np.where(valid, az+u*(bz-az)+v*(cz-az), np.inf), out=patch)
    owner = np.argmin(depth, axis=0)
    alive = np.isfinite(depth)
    owner[~alive.any(axis=0)] = len(IDS)
    counts = {}
    for i, name in enumerate(IDS):
        if name.endswith(("_R", "_L")):
            covered = owner[alive[i]]
            counts[name] = {
                "unoccluded_projection_px": int(len(covered)),
                "visible_px": int(np.count_nonzero(covered == i)),
                "nearer_other_owner_px": {IDS[k]: int(v) for k,v in sorted(Counter(covered).items()) if k != i},
            }
    r = np.isin(owner, range(4, 8))
    l = np.isin(owner, range(8, 12))
    if f == matched:
        np.save(scratch / "matched-owner.npy", owner.astype(np.uint8))
    return {
        "parts": counts,
        "R_and_L_unoccluded_limb_projection_overlap_px": int(np.count_nonzero(
            alive[4:8].any(axis=0) & alive[8:12].any(axis=0))),
        "visible_R_and_L_meet_4_connected_pixel_edges": int(
            (r[1:,:] & l[:-1,:]).sum() + (l[1:,:] & r[:-1,:]).sum() +
            (r[:,1:] & l[:,:-1]).sum() + (l[:,1:] & r[:,:-1]).sum()),
    }


def camera(s, name, center, direction, scale):
    data = bpy.data.cameras.new(name)
    data.type = "ORTHO"
    data.ortho_scale = scale
    cam = bpy.data.objects.new(name, data)
    s.collection.objects.link(cam)
    direction = Vector(direction).normalized()
    cam.location = Vector(center) + direction*10
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    return cam


def set_neutral(s):
    # Exactly the same in-memory neutral palette as render_rough.py.
    s.use_preview_range = False
    s.display.render_aa = "5"
    s.display.shading.color_type = "OBJECT"
    for a in s.objects:
        if a.type in ("MESH", "CURVE"):
            a.color = (.69, .69, .69, 1)
    bpy.data.objects["Rough | ground registration"].color = (.44, .44, .44, 1)
    for a in bpy.data.objects[OFFSET].children_recursive:
        if a.type in ("MESH", "CURVE"):
            value = (.16 if a.name.startswith(("Blank", "Single winding knob", "Crank lever")) else
                     .30 if a.name.startswith(("Cork", "Line")) else .47)
            a.color = (value, value, value, 1)


def render_views(s, scratch, f, game, rig):
    set_neutral(s)
    set_frame(s, f)
    right = [rig.matrix_world @ rig.pose.bones[j+".R"].head for j in JOINTS]
    left = [rig.matrix_world @ rig.pose.bones[j+".L"].head for j in JOINTS]
    cr = sum(right, Vector())/3 + Vector((0, -.09, -.04))
    cl = sum(left, Vector())/3 + Vector((0, -.09, -.04))
    side = left[0] - right[0]
    side.z = 0
    side.normalize()
    forward = Vector((side.y, -side.x, 0))
    vertical = Vector((0, 0, .12))
    cams = {
        "gameplay": (game, (W, H)),
        "right": (camera(s, "Diagnostic | R outer", cr, -side-forward*.30+vertical, 1.7), (650, 560)),
        "left": (camera(s, "Diagnostic | L outer", cl, side+forward*.27+vertical, 1.7), (650, 560)),
        "front": (camera(s, "Diagnostic | front", (cr+cl)/2, forward+vertical, 2.05), (650, 560)),
    }
    overlay = {}
    for g in sorted(set((f-1, f, f+1, 1, 38, 48))):
        set_frame(s, g)
        by_frame = overlay[str(g)] = {}
        for label, (cam, (width, height)) in cams.items():
            if label == "gameplay" and g != f:
                continue
            s.camera = cam
            s.render.resolution_x, s.render.resolution_y = width, height
            s.render.filepath = str(scratch / f"{label}-{g:02d}.png")
            bpy.ops.render.render(write_still=True)
            by_frame[label] = {
                side: [project(s, cam, rig.matrix_world @ p, width, height) for p in (
                    *(rig.pose.bones[j+"."+side].head for j in JOINTS),
                    rig.pose.bones["hand."+side].tail)]
                for side in "RL"
            }
    (scratch / "view-joints.json").write_text(json.dumps(overlay, indent=2) + "\n")


def main(scratch):
    assert src_hash() == PIN
    f = json.loads((OUT/"registration.json").read_text())["best_scene_frame"]
    s = selected_scene(SCENE)
    s.render.resolution_x, s.render.resolution_y = W, H
    all_objects = bpy.data.objects
    game = all_objects[OBLIQUE]
    rig = all_objects["Angler | skeleton"]
    objects = {
        f"{k}_{side}": all_objects[n + (".001" if side == "L" else "")]
        for side in "RL" for k, n in (list(PARTS.items()) + [(n, n) for n in DIGITS])
    } | {k: all_objects[n] for k, n in (TORSO | GEAR).items()}
    for side in "RL":
        for k in PARTS:
            o = objects[k+"_"+side]
            assert o.vertex_groups and all(g.name.endswith("."+side) for g in o.vertex_groups)
    set_frame(s, 1)
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    rest = {f"{k}_{side}": Surface(objects[f"{k}_{side}"], dg).rings() for side in "RL" for k in PARTS}
    bind = geometry(s, "bind", rest, objects, rig, game)
    rig.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    results, silhouettes = {}, {}
    for step in range(241):
        g = 1 + step/4
        set_frame(s, g)
        results[f"{g:g}"] = geometry(s, g, rest, objects, rig, game)
        if g % 1 == 0:
            silhouettes[f"{g:g}"] = projection(s, game, objects, scratch, g, f)
    data = {
        "source_sha256": PIN, "matched_frame": f, "camera": OBLIQUE,
        "resolution": [W, H], "quarter_frame_samples": len(results),
        "side_map": {"R": "unsuffixed, rod hand", "L": ".001, free hand"},
        "ring_order": "proximal to distal, index zero-based; 12 vertices per ring; skin r2/r3/r4 are elbow flex rings",
        "measurements": "BU world, except noted. Both endcaps of each anatomical loft checked and included. Negative signed distance = interior of the other closed mesh; sampled points only. Triangulated BVH crossings are pair counts, not depths.",
        "bind": bind, "cast": results,
    }
    (OUT/"geometry.json.gz").write_bytes(gzip.compress(
        (json.dumps(data, separators=(",", ":")) + "\n").encode(), mtime=0))
    (OUT/"silhouette.json").write_text(json.dumps({
        "source_sha256": PIN, "camera": OBLIQUE, "resolution": [W, H],
        "pixel_box": PIXEL_BOX, "ids": IDS,
        "method": "nearest evaluated triangle at each orthographic pixel center; no antialias, shadow or intensity thresholds",
        "cast_integer_frames": silhouettes,
    }, indent=2) + "\n")
    render_views(s, scratch, f, game, rig)
    assert src_hash() == PIN


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]).resolve())
