"""Replay the exact GLB; match source triangles, wall geometry and gameplay rays."""
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import BASE, FIT, GLB, HERE, STEM, Z_UP, diag, digest, fitted, kind, parts, prior
from audit import Shape

diag.HERE = HERE
diag.STEM = {"control": BASE, "ankle": STEM}
ROWS = diag.ROWS
TICKS = (0, 196, 258, 309, 314, 315, 316, 317, 318, 319, 320, 358, 359, 360, 436, 525,
         529, 550, 584, 604, 605, 606, 607, 608, 609, 610, 626, 627, 628, 629, 630,
         465, 648, 675, 679, 715, 733, 752, 842, 870, 936, 1033, 1092, 1189)
SIDE = {i: "L" if i in (465, 626, 627, 628, 629, 630, 733, 870) else "R" for i in TICKS}
TO_B = np.array(Z_UP)
TO_G = np.array(Z_UP.inverted())


def verification(boots, topo):
    ctrl = prior.locked()
    rig, meshes = diag.rig_snapshot(), diag.mesh_snapshot()
    baseline = diag.Replay("control", topo)
    diag.load("ankle")
    diag.check_bind(boots)
    manifest = json.loads(STEM.with_suffix(".json").read_text())
    for ext, sha in manifest["sha"].items():
        assert digest(STEM.with_suffix(ext).read_bytes()) == sha
    new = diag.mesh_snapshot()
    assert diag.rig_snapshot() == rig and new.keys() == meshes.keys()
    assert diag.topology(parts()) == topo
    changed = manifest["changed"]
    for name, before in meshes.items():
        expected = changed.get(name, [])
        after = new[name]
        for k, arr in before.items():
            if k not in {"positions", "weights"} or not expected:
                assert arr == after[k], (name, k)
                continue
            mk = "position" if k == "positions" else k
            by_id = {r["vertex"]: (r["before"][mk], r["after"][mk]) for r in expected}
            for i, (a, b) in enumerate(zip(arr, after[k], strict=True)):
                f = tuple if k == "positions" else dict
                if i in by_id:
                    assert (a, b) == tuple(map(f, by_id[i])), (name, k, i)
                else:
                    assert a == b, (name, k, i)
        if expected:
            first = FIT[kind(name)][0]
            assert {r["vertex"] for r in expected} == set(range(first, first+16))
    ankle = diag.Replay("ankle", topo)
    assert np.array_equal(baseline.poses, ankle.poses)
    assert baseline.runtime.doc == ankle.runtime.doc
    rebuilt = GLB(ctrl[".glb"])
    for name, records in changed.items():
        o = bpy.data.objects[name]
        slots, _ = ankle.runtime.match(o)
        prim = ankle.runtime.group(o)["attributes"]
        for r in records:
            i = r["vertex"]
            assert r["glb_rows"] == slots[i]
            for attr, access in r["attrs"].items():
                assert access == prim[attr] and attr in {"POSITION", "JOINTS_0", "WEIGHTS_0"}
                rebuilt.access(access)[slots[i]] = ankle.runtime.access(access)[slots[i]]
    assert rebuilt.serialize() == STEM.with_suffix(".glb").read_bytes()
    return baseline, ankle


def predict(ctrl, tick, boots, fit):
    """In-memory posed endpoint check, prior to artifact acceptance."""
    pts = ctrl.points(tick)
    alt = dict(pts)
    for s,b in boots.items():
        foot = ctrl.poses[tick, ctrl.index["foot."+s]]
        for k in ("skin", "sock"):
            n = b.body[k]
            first = fit[k][0]
            xyz = ctrl.data[n][0]
            p = fitted(n, (xyz @ TO_B.T)[:, :3], fit)
            alt[n] = pts[n].copy()
            alt[n][first:] = (np.c_[p, np.ones(len(p))] @ TO_G.T @ foot.T)[first:, :3]
    return pts, alt


def geometry(pts, boots, topo, row, ctrl, lock=None):
    near = []
    for s,b in boots.items():
        if lock is not None:
            for n in [*b.boot.values(), *b.trim, b.body["roll"]]:
                assert np.array_equal(lock[n], pts[n]), (row["tick"], s, n)
            for k in ("sock", "skin"):
                n = b.body[k]
                first = FIT[k][0]
                assert np.array_equal(lock[n][:first], pts[n][:first]), (row["tick"], s, n, "protected top")
        mat = ctrl.poses[row["tick"], ctrl.index["foot."+s]] @ TO_G
        near += b.candidates(pts, mat)
    vis = diag.visible(row, pts, topo, near)
    confirmed = diag.strict_witnesses(vis, boots, pts, topo)
    cells = {}
    for s,b in boots.items():
        for part in b.body:
            for shell in ("upper","collar"):
                def select(xs):
                    return [r for r in xs if (r["side"],r["part"],r["boot"]) == (s,part,shell)]
                raw, seen, strict = map(select, (near,vis,confirmed))
                crossings = diag.wall_crossings(b,part,shell,pts,topo)
                if not raw and not crossings:
                    continue
                cells[f"{s}/{part}/{shell}"] = dict(
                    wall_pairs=len(crossings), crossing_triangles=sorted({t for t,_ in crossings}),
                    raw_outside_max=max((p["outside_by"] for p in raw),default=0.),
                    raw_samples=len(raw), visible_samples=len(seen),
                    strict_samples=len(strict), strict_px_proxy=sum(p["pixels"] for p in strict),
                    strict_max_excess=max((p["outside_by"] for p in strict),default=0.),
                    witness=max(strict,key=lambda p:p["pixels"],default=None))
    return cells


def ray_bvh(pts, topo):
    points, faces, labels, local_ids = [], [], [], []
    for n, p in pts.items():
        off = len(points)
        points.extend(p)
        f = topo[n][0]
        faces.extend(tuple(a+off for a in tr) for tr in f)
        labels.extend([n]*len(f))
        local_ids.extend(range(len(f)))
    return BVHTree.FromPolygons(points, faces, all_triangles=True), labels, local_ids


def ray_pair(origin, rays, caches):
    return [ray_faces(origin, rays, cache) for cache in caches]


def ray_faces(origin, rays, cache):
    bvh, names, ids = cache
    out = []
    for ray in rays:
        p, _, i, _ = bvh.ray_cast(origin, Vector(ray))
        out.append((None, None, None) if i is None else (names[i], ids[i], p))
    return out


def coverage(row, before, after, caches, boot, ctrl):
    """Pixel-center first-surface changes, independent of the wall sampling grid."""
    sock = boot.body["sock"]
    bounds = {sock: np.concatenate((before[sock],after[sock]))}
    origin, crop, dirs = diag.patch_rays(row, bounds, boot)
    refs, outs = ray_pair(origin, dirs, caches)
    s = boot.side
    skin = boot.body["skin"]
    names = {sock: "sock", skin: "skin", boot.boot["collar"]: "cuff", boot.boot["upper"]: "upper",
             boot.body["roll"]: "roll", None: "no_lower_geometry"}
    inv = np.linalg.inv(ctrl.poses[row["tick"], ctrl.index["foot."+s]] @ TO_G)
    hist = Counter()
    triangles = defaultdict(Counter)
    first = {}
    lost = []
    width, height = crop[2]-crop[0], crop[3]-crop[1]
    for i, ((a, at, p), (b, bt, q)) in enumerate(zip(refs, outs)):
        if a == b or (a not in (sock,skin) and b not in (sock,skin)):
            continue
        key = f"{names.get(a,'other')}>{names.get(b,'other')}"
        if a == sock or b == skin:
            local = lambda v: (inv @ np.array([*v,1.]))[:3]
            v = local(q if b == skin else p)
            if leak := boot.side_exit(Vector(v)):
                key += f"/outside_{leak[0]}"
            else:
                key += "/other"
        hist[key] += 1
        triangles[key][f"{at}:{bt}"] += 1
        first.setdefault(key, [crop[0] + i % width,crop[1] + i//width])
        if a == sock and b is None:
            lost.append(i)
    enclosed = []
    if lost:
        # Distinguish an outline recession from a new opening bounded by lower geometry.
        empty = np.array([n is None for n,_,_ in outs]).reshape(height,width)
        seed = {(y,x) for y in range(height) for x in (0,width-1) if empty[y,x]}
        seed |= {(y,x) for x in range(width) for y in (0,height-1) if empty[y,x]}
        outside = set(seed)
        todo = list(seed)
        while todo:
            y,x = todo.pop()
            for yy,xx in ((y+1,x),(y-1,x),(y,x+1),(y,x-1)):
                if 0 <= yy < height and 0 <= xx < width and empty[yy,xx] and (yy,xx) not in outside:
                    outside.add((yy,xx))
                    todo.append((yy,xx))
        enclosed = [[crop[0]+i%width,crop[1]+i//width] for i in lost if divmod(i,width) not in outside]
    return {"crop": crop, "ownership_delta_px": dict(hist),
            "triangle_pairs": {k: dict(v) for k,v in triangles.items()}, "example_pixel": first,
            "sock_removed_to_enclosed_empty_lower_rays": enclosed}


def prior_witnesses(ctrl, ankle, boots, topo):
    """Locate the rejected A1 witness on the source mesh and follow the same material point."""
    archived = json.loads((prior.REVIEW/"garment-01/candidate/metrics-control-A-A2-B-stage.json").read_text())
    b = boots["R"]
    n = b.body["skin"]
    results = {}
    for i,shell in ((316,"collar"),(606,"upper")):
        w = archived["selected"]["A"][str(i)][f"R/skin/{shell}"]["witness"]
        ids = topo[n][0][w["tri"]]
        old, new = (m.points(i) for m in (ctrl, ankle))
        p = np.array(w["pos"])
        bary, *_ = np.linalg.lstsq(np.r_[old[n][list(ids)].T, np.ones((1,3))], [*p,1.], rcond=None)
        assert np.linalg.norm(bary @ old[n][list(ids)] - p) < 1e-7
        pj = bary @ new[n][list(ids)]
        inv = np.linalg.inv(ankle.poses[i, ankle.index["foot.R"]] @ TO_G)
        q = (inv @ np.array([*pj,1.]))[:3]
        boot_inside = [k for k, core in b.core.items() if core.contains(Vector(q))]
        sock_model = Shape(new[b.body["sock"]], *topo[b.body["sock"]])
        clearance = sock_model.bvh.find_nearest(Vector(pj))[-1]
        results[i] = {"A1_witness": w, "source_triangle_vertices": ids, "barycentric": bary.tolist(),
                      "candidate_same_material_point_boot_local": q.tolist(), "candidate_inside_boot_volumes": boot_inside,
                      "candidate_inside_sock": bool(sock_model.contains(Vector(pj))),
                      "candidate_distance_to_sock_surface": clearance}
    return results


def insertion_geometry(ankle, boots, topo):
    out = {}
    for i in (0,316,318,606,608,628,870):
        s = SIDE[i]
        b = boots[s]
        pts = ankle.points(i)
        inv = np.linalg.inv(ankle.poses[i,ankle.index["foot."+s]] @ TO_G)
        sock_shape = Shape(pts[b.body["sock"]], *topo[b.body["sock"]])
        entry = {}
        for k,n in ((k,b.body[k]) for k in ("skin","sock")):
            first = FIT[k][0]
            end = [Vector(p) for p in pts[n][first:]]
            local = [Vector((inv @ [*p,1.])[:3]) for p in end]
            pinned = [(j,[float(x) for x in p],leak[0],leak[1]) for j in range(first-16,first)
                      if (leak := b.side_exit(p := Vector((inv @ [*pts[n][j],1.])[:3]))) is not None]
            entry[k] = {"distal_in_cuff":sum(b.core["collar"].contains(p) for p in local),
                        "distal_in_upper":sum(b.core["upper"].contains(p) for p in local),
                        "closed_source":topo[n][1], "pinned_ring_beyond_boot_wall":pinned}
            if k=="skin":
                entry[k]["distal_vertices_inside_sock"] = sum(sock_shape.contains(p) for p in end)
                entry[k]["min_distal_distance_to_sock_surface"] = min(sock_shape.bvh.find_nearest(p)[-1] for p in end)
        out[i] = entry
    return out


def selected(quick=False, only=None, fit=FIT):
    prior.locked()
    diag.load("control")
    objs = parts()
    topo = diag.topology(objs)
    boots = {s: diag.Boot(objs,s,topo) for s in "LR"}
    diag.check_bind(boots)
    if quick:
        ctrl, ankle = diag.Replay("control", topo), None
    else:
        ctrl, ankle = verification(boots, topo)
    survey = {"control": {}, "ankle": {}}
    owner = {}
    max_error = 0.
    for row in ROWS:
        i = row["tick"]
        if row["model"] != "locomotion" or (only is not None and i not in only):
            continue
        a,b = predict(ctrl,i,boots,fit) if quick else (ctrl.points(i), ankle.points(i))
        survey["control"][i] = geometry(a, boots, topo, row, ctrl)
        survey["ankle"][i] = geometry(b, boots, topo, row, ctrl, lock=a)
        # Pixel-center coverage throughout the trace, not only the visibly marked side.
        ca, cb = ray_bvh(a, topo), ray_bvh(b, topo)
        owner[i] = {s: coverage(row,a,b,(ca,cb),boot,ctrl) for s,boot in boots.items()}
        for s,boot in boots.items():
            low = min(float(a[n][mask,2].min()) for n in (*boot.boot.values(), *boot.trim)
                      if (mask := ctrl.data[n][0][:,1]<=.18).any())
            max_error = max(max_error, abs(low-row["feet"][s]["low"][1]))
        if quick:
            s = SIDE[i]
            print(i, s, [[(k.split("/",1)[1], v["wall_pairs"],round(v["strict_px_proxy"],1)) for k,v in ss[i].items()
                          if k.startswith(s) and "roll" not in k] for ss in survey.values()],
                  owner[i][s]["ownership_delta_px"], flush=True)
        elif i % 120 == 0:
            print("Posed survey t", i, flush=True)
    assert max_error < .00003
    key = "preflight" if quick else "selected" if only else "full"
    if not only:
        (HERE / "survey.json.gz").write_bytes(gzip.compress(json.dumps({"geometry": survey, "coverage": owner},
                                                                       separators=(",", ":")).encode(),mtime=0))
    keep = set(TICKS if only is None else only)
    agg = {}
    for s in "LR":
        count = Counter()
        peak = {}
        contained = {}
        for i,v in owner.items():
            for n,w in v[s]["ownership_delta_px"].items():
                count[n] += w
                if w > peak.get(n, (0,None))[0]:
                    peak[n] = (w,i)
            if empty := v[s]["sock_removed_to_enclosed_empty_lower_rays"]:
                contained[i] = len(empty)
        agg[s] = {"sum_px":dict(count),"peak_px_tick":peak,"enclosed_gap_px_by_tick":contained}
    output = dict(locomotion_ticks=len(owner), max_reconstructed_browser_low_sole_error_u=max_error,
                  exact_source_GLb_checks=not quick, geometry_summary=diag.summary(survey), coverage_summary=agg,
                  geometry={m:{i:c for i,c in q.items() if i in keep} for m,q in survey.items()},
                  coverage={i:c for i,c in owner.items() if i in keep})
    if not quick:
        output["A1_skin_witness_transport"] = prior_witnesses(ctrl,ankle,boots,topo)
        output["insertion_geometry"] = insertion_geometry(ankle, boots, topo)
    (HERE / f"results-{key}.json").write_text(json.dumps(output, indent=2) + "\n")


def render():
    diag.load("control")
    objs = parts()
    topo = diag.topology(objs)
    boots = {s: diag.Boot(objs,s,topo) for s in "LR"}
    control, ankle = verification(boots, topo)
    diag.DETAILS = tuple((i,SIDE[i],"roll" if i == 608 else "sock")
                         for i in (0,314,316,318,320,465,604,606,608,610,626,628,630,675,733,870))
    diag.witnesses = lambda replay, boots, topo, row: (
        geometry(replay.points(row["tick"]),boots,topo,row,replay), replay.points(row["tick"]))
    diag.details({"control": control, "ankle": ankle}, boots, topo)


def fit_only(exact=False):
    """Check screen-independent distal containment across the locked replay."""
    diag.load("control")
    topo = diag.topology(parts())
    boots = {s: diag.Boot(parts(),s,topo) for s in "LR"}
    ctrl, ankle = verification(boots,topo) if exact else (diag.Replay("control", topo), None)
    minimum = 1.
    fail = []
    boot_fail = []
    tested = 0
    for row in ROWS:
        if row["model"] != "locomotion":
            continue
        i = row["tick"]
        pts = ankle.points(i) if exact else predict(ctrl,i,boots,FIT)[1]
        for s,b in boots.items():
            shape = Shape(pts[b.body["sock"]],*topo[b.body["sock"]])
            inv = np.linalg.inv(ctrl.poses[i,ctrl.index["foot."+s]] @ TO_G)
            for j,p in enumerate(pts[b.body["skin"]][96:],96):
                tested += 1
                p = Vector(p)
                minimum = min(minimum, shape.bvh.find_nearest(p)[-1])
                if not shape.contains(p):
                    fail.append((i,s,j))
            for k in ("skin","sock"):
                for j,p in enumerate(pts[b.body[k]][FIT[k][0]:],FIT[k][0]):
                    if not b.core["collar"].contains(Vector((inv @ [*p,1.])[:3])):
                        boot_fail.append((i,s,k,j))
    print("Fit minimum distal surface clearance", minimum, "misses", len(fail), "first", fail[:20])
    (HERE/("fit-exact.json" if exact else "fit-preflight.json")).write_text(json.dumps(
        {"skin_vertices_tested":tested,"min_distal_clearance":minimum,
         "skin_outside_sock":fail,"distal_outside_boot_cuff":boot_fail},indent=2)+"\n")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--")+1:]
    if args == ["details"]:
        render()
    elif args in (["fit"],["fit-exact"]):
        fit_only(args[0] == "fit-exact")
    elif args and args[0] == "preflight":
        if len(args) == 7:
            x,y,z,a,b,c = map(float,args[1:])
            trial = {"sock":(32,x,y,z),"skin":(96,a,b,c)}
        else:
            trial = FIT
        selected(True, (0,314,315,316,317,318,319,320,604,605,606,607,608,609,610,626,627,628,629,630,870),trial)
    else:
        selected(only=TICKS if args == ["selected"] else None)
