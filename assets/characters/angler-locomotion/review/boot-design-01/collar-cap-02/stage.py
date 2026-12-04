"""Coordinate-only cleanup of the four added meshes in the pinned Collar + Cap 01."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "collar-cap-01"
BASE = PRIOR / "angler-boot-collar-cap-01.blend"
NEW = HERE / "angler-boot-collar-cap-02.blend"
LOCK = "c22cfcec3f1ed3953b034d25428b270b21f00e3b8204a7fe2a7bdbd213b22b17"
SCRIPT_LOCK = "d9ce9b8b6288a4cefd24db1eb315f029aa2846bcf5dce60ddcbfa32144505a92"
NET = "Back net | complete"
FADE = .105
EDGE = .0018


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def setup_blender():
    global bpy, np, Vector, pri, old, review, cc
    import bpy
    import bmesh
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    assert digest(BASE) == LOCK
    assert digest(PRIOR / "stage.py") == SCRIPT_LOCK
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(HERE.parent / n) for n in ("primary-shape-01", "blockout")]
    # Use explicit module identity: the first two passes are both called stage.py.
    spec = importlib.util.spec_from_file_location("collar_cap_01", PRIOR / "stage.py")
    cc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cc)
    import stage as pri
    import check as old
    import review
    pri.bpy = cc.bpy = bpy
    pri.bmesh = cc.bmesh = bmesh
    pri.np = cc.np = np
    pri.Vector = cc.Vector = Vector
    pri.BVHTree = cc.BVHTree = BVHTree
    cc.pri, cc.old, cc.review = pri, old, review


def cap_source(host, side):
    """Recover the exact attachment points used by 01, in saved vertex order."""
    mesh = host.data
    mesh.calc_loop_triangles()
    shin = host.vertex_groups[f"shin.{side}"].index
    source = [(v.co.copy(), v.normal.copy(),
               next((g.weight for g in v.groups if g.group == shin), 0.),
               v.co.y + .22*(v.co.z-.162) + .423) for v in mesh.vertices]
    result = {}
    for tri in mesh.loop_triangles:
        if tri.polygon_index >= 4*32:
            continue
        poly = [source[i] for i in tri.vertices]
        for part in (cc.cut(poly, -.012, True), cc.cut(cc.cut(poly, -.012, False), 0., True)):
            if len(part) >= 3:
                for item in part:
                    result.setdefault(tuple(round(x, 7) for x in item[0]), item)
    return list(result.values())


def build():
    coordinates = {}
    for side in cc.SIDES:
        host = bpy.data.objects[pri.UPPER + side]
        co = host.data.vertices
        collar = bpy.data.objects[cc.COLLAR + side].data
        source, *_ = cc.collar(host, side)
        assert all((v.co - Vector(p)).length < 1e-7 for v, p in zip(collar.vertices, source))
        center = Vector((.429 if side == "L" else -.429, .143, .680))
        # Lower the bottom bevel; stand the main face up vertically and
        # lower the crown. Land the inner bevel near-tangent to the existing
        # inner facing, not on top of it as a separate rolled bead. Keep the
        # inner-lip radius (ring 7); tuck ring 9 into the existing crown.
        profile = ((-.027,-.091), (.014,-.091), (.022,-.083), (.022,.007),
                   (.018,.013), (.011,.016), (.000,.013),
                   (-.009,.009), (-.0115,.0065), (-.012,.005))
        for i in range(32):
            rim = co[8*32+i].co
            radial = Vector((rim.x-center.x,rim.y-center.y,0)).normalized()
            for j, (dr, dz) in enumerate(profile):
                collar.vertices[j*32+i].co = rim + radial*dr + Vector((0,0,dz))
        collar.update()

        cap = bpy.data.objects[cc.CAP + side].data
        source = cap_source(host, side)
        front = []
        assert len(cap.vertices) == 2*len(source)
        for i, (p, n, _, key) in enumerate(source):
            old_t = max(0., min(1., -key/.012))
            thick = .008 + old_t*(.006+.010*max(0.,n.z))
            assert (cap.vertices[i].co - (p + n*thick)).length < 1e-7
            assert (cap.vertices[i+len(source)].co - (p - n*.008)).length < 1e-7
            if key <= -FADE:
                front.append(i)
                continue
            t = max(0., -key/FADE)
            smooth = t*t*(3-2*t)
            full = .014 + .010*max(0.,n.z)
            cap.vertices[i].co = p + n*(EDGE + (full-EDGE)*smooth)
        cap.update()
        coordinates[side] = dict(cap_front_exact_indices=front,
                                 cap_backing_exact_indices=list(range(len(source),2*len(source))))
    bpy.context.view_layer.update()
    return coordinates


def addition_locks():
    """All non-coordinate data sampled on the four edited meshes."""
    state = cc.new_meshes()
    return {n:(meta, geo[:6]+geo[7:], tags) for n,(meta,geo,tags) in state.items()}


def collar_witnesses(d, garment):
    v,t,_,ob = d
    tags = np.array([i.value for i in ob.data.attributes["fit_role"].data])
    # Include segment midpoints and triangle centroids; not a continuous bound.
    edge = np.array([tuple(e.vertices) for e in ob.data.edges])
    distances = lambda p: min(garment[2].find_nearest(q)[3] for q in p)
    return dict(by_ring_vertex_BU=[distances(v[tags==i]) for i in range(10)],
                minimum_surface_sample_BU=distances(np.concatenate((v,v[edge].mean(1),v[t].mean(1)))))


def side_crown(upper, cap):
    # Max projected Z of the shell and bare upper along the left or right
    # side-view image Y axis. Sample at 1 mm/BU rather than count raster pixels.
    y = np.linspace(-.56,-.36,201)
    envelope = []
    for d in (upper,cap):
        v,t,_,_ = d
        q = v[t][:,:,[1,2]]
        r = q[:,[1,2,0],:]
        lo = np.minimum(q[:,:,0],r[:,:,0])
        hi = np.maximum(q[:,:,0],r[:,:,0])
        line = []
        for yy in y:
            keep = (lo <= yy) & (yy < hi)
            a,b = q[keep],r[keep]
            line.append(float((a[:,1]+(b[:,1]-a[:,1])*(yy-a[:,0])/(b[:,0]-a[:,0])).max())
                        if len(a) else None)
        envelope.append(line)
    with_cap = [max(a,b) if b is not None else a for a,b in zip(*envelope)]
    return dict(Y_BU=y.tolist(), bare_Z_BU=envelope[0], with_cap_Z_BU=with_cap,
                worst_rearward_drop_per_sample_BU=min(0.,float(np.diff(with_cap).min())))


def extra_sample():
    # Keep the legacy hidden-collection probe for comparison with 01's
    # measurements. This is not the visible, placed instance (see measure_net).
    pri.bind()
    dg = bpy.context.evaluated_depsgraph_get()
    assert not bpy.data.objects[NET].hide_render
    net = cc.data(NET,dg)
    out = {}
    for side in cc.SIDES:
        u,s,c,p = (cc.data(name+side,dg) for name in (pri.UPPER,pri.SOLE,cc.COLLAR,cc.CAP))
        hits = c[2].overlap(net[2])
        out[side] = dict(
            collar_clearances={key:collar_witnesses(c,cc.data(gn,dg))
                               for key,gn in zip(("sock","leg"),cc.garment_names(side))},
            hidden_source_net_probe=dict(
                pairs={key:cc.count(part,net) for key,part in zip(
                    ("upper","sole","collar","cap"),(u,s,c,p))},
                net_triangle_indices=sorted({j for _,j in hits}),
                collar_hit_region_XYZ_BU=pri.bounds(c[0][c[1][sorted({i for i,_ in hits})]].reshape(-1,3))
                    if hits else None),
            side_crown=side_crown(u,p),
        )
    return out


def show_net():
    net = bpy.data.objects[NET]
    for collection in net.users_collection:
        collection.hide_render = False
        collection.hide_viewport = False
    net.hide_render = False
    bpy.context.view_layer.update()
    assert net.visible_get()


def measure_net():
    """Evaluate the real world transform with the detachable collection enabled."""
    out = {}
    for label,path in (("before",BASE),("after",NEW)):
        old.load(path)
        pri.bind()
        net = bpy.data.objects[NET]
        saved = {c.name:[c.hide_viewport,c.hide_render] for c in net.users_collection}
        show_net()
        dg = bpy.context.evaluated_depsgraph_get()
        data = cc.data(NET,dg)
        out[label] = dict(saved_collection_viewport_render_hidden=saved,
                          world_bounds_BU=pri.bounds(data[0]),
                          world_vertices_sha256=sha256(data[0].tobytes()).hexdigest(),
                          boot_contacts={name:cc.count(cc.data(name,dg),data) for name in pri.SHAPES+cc.ADDED})
    return out


def fit_checks(before, after, extra0, extra1):
    changed_contacts = {}
    for pose, item in after.items():
        changed_contacts[pose] = {}
        for side, boot in item.items():
            boot0 = before[pose][side]
            assert {k:v for k,v in boot.items() if k!="additions"} == {
                k:v for k,v in boot0.items() if k!="additions"}, (pose,side)
            for name,d in boot["additions"].items():
                a = boot0["additions"][name]
                assert d["self_crossing_non_neighbor_pairs"] == 0, (pose,name,"self-crossing")
                assert not any(d["opposite_boot_contacts"].values()) and not d["same_boot_other_addition"], (pose,name)
                is_cap = name.startswith(cc.CAP)
                new_targets = sorted(k for k,v in d["contacts_with_garments"].items()
                                     if v and not a["contacts_with_garments"][k])
                new_targets += sorted(set(d["other_visible_contacts"])-set(a["other_visible_contacts"]))
                if new_targets:
                    changed_contacts[pose][name] = new_targets
                upper, sole = d["upper_sole_contacts"].values()
                assert upper and bool(sole) == is_cap, (pose,name,"attachment")
                if is_cap:
                    assert not any(d["contacts_with_garments"].values()) and not d["other_visible_contacts"], (pose,name)
                    fit = d["bind_seating" if pose=="Bind" else "posed_seating"]
                    assert (fit["exposed_shell_to_upper_BU"][0] > 0 and
                            fit["backing_to_upper_BU"][1] < 0 and
                            fit["bottom_shell_rim_to_sole_BU"][1] < 0), (pose,name,fit)
                else:
                    sock,leg = cc.garment_names(side)[:2]
                    assert not d["contacts_with_garments"][sock] and not d["contacts_with_garments"][leg], (pose,name)
                if pose == "Bind":
                    assert not any(d["contacts_with_garments"].values()), name
                    assert not (set(d["other_visible_contacts"])-{NET}), name
                    top = d["bind_topology"]
                    assert top["components"]==1 and top["watertight_contiguous"] and top["signed_volume_BU3"]>0, name
                    assert top["minimum_triangle_area_BU2"]>1e-10 and top["maximum_weight_sum_error"]<1e-6, name
                    if not is_cap:
                        assert np.allclose(d["bind_opening"]["inner_lip_width_length_BU"],
                                           a["bind_opening"]["inner_lip_width_length_BU"], atol=1e-7,rtol=0), name
                        assert d["bind_bounds"]["size"][2] > a["bind_bounds"]["size"][2], name
                        assert d["bind_seating"]["0"]["upper_signed_distance_BU"][1] < 0, name
                        assert d["bind_seating"]["9"]["upper_signed_distance_BU"][1] < 0, name
                        assert all(x<=y+1e-7 for x,y in zip(d["bind_bounds"]["max"][:2],a["bind_bounds"]["max"][:2])), name
                        assert all(x>=y-1e-7 for x,y in zip(d["bind_bounds"]["min"][:2],a["bind_bounds"]["min"][:2])), name
                        for key,v in extra1[side]["collar_clearances"].items():
                            ref = extra0[side]["collar_clearances"][key]
                            assert v["minimum_surface_sample_BU"] >= ref["minimum_surface_sample_BU"]-1e-6, (
                                side,key,"bind clearance",ref,v)
    return {key:v for key,v in changed_contacts.items() if v}


def stage():
    old.load(BASE)
    locked = cc.frozen()
    add_locks = addition_locks()
    geo0 = cc.new_meshes()
    before,eval0 = cc.sample(True)
    extra0 = extra_sample()
    old.load(BASE)
    index = build()
    rebuilt = cc.new_meshes()
    assert addition_locks() == add_locks, "Non-coordinate addition data changed"
    for side in cc.SIDES:
        name = cc.CAP + side
        indices = index[side]["cap_front_exact_indices"] + index[side]["cap_backing_exact_indices"]
        assert all(geo0[name][1][6][i] == rebuilt[name][1][6][i] for i in indices), name
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(NEW),compress=True)
    old.load(NEW)
    assert cc.frozen() == locked, "Protected source state changed"
    assert cc.new_meshes() == rebuilt, "Saved mesh did not match build"
    after,eval1 = cc.sample(True)
    extra1 = extra_sample()
    assert eval0 == eval1, "Protected pose matrices or upper/sole world vertices moved"
    old.load(BASE)
    build()
    assert cc.new_meshes() == rebuilt, "Rebuild did not match the saved coordinates"
    payload = dict(control_sha256=LOCK, candidate_sha256=digest(NEW), script_sha256=digest(Path(__file__)),
                   blender=bpy.app.version_string, saved_verified=True, rebuild_matches_saved=True,
                   protected_snapshot_sha256=pri.content_hash(locked),
                   additions_mesh_snapshot_sha256=pri.content_hash(rebuilt),
                   snapshots_equal=["all protected scene objects and mesh data using the 01 snapshot",
                                    "checked rig/rest/actions/NLA/materials/atlas/sockets/scene settings",
                                    "added object metadata and all non-coordinate added mesh data",
                                    "posed bones and all evaluated upper/sole world vertices in all samples"],
                   exact_unchanged_cap_vertices=index, pose_samples=list(after),
                   count_notes="BVH triangle overlap pairs; not penetration depths/volumes or playback. "
                   "Net data in legacy pose rows use a hidden collection and may lack the object transform. "
                   "The visible_bind_net rows explicitly enable the collection before probing.",
                   visible_bind_net=measure_net(),
                   before=before, after=after, bind_profile_before=extra0, bind_profile_after=extra1)
    file = HERE / "measurements.json"
    payload["fit_checks_passed"] = False
    try:
        payload["newly_crossed_objects_vs_01"] = fit_checks(before,after,extra0,extra1)
    except AssertionError as error:
        payload["first_failed_check"] = str(error)
        raise
    finally:
        payload["fit_checks_passed"] = "newly_crossed_objects_vs_01" in payload
        file.write_text(json.dumps(payload,indent=2)+"\n")
    print(payload["candidate_sha256"])


def render(directory, diagnostic=False):
    recorded = json.loads((HERE/"measurements.json").read_text())
    assert recorded["fit_checks_passed"] != diagnostic
    assert digest(NEW) == recorded["candidate_sha256"]
    assert digest(Path(__file__)) == recorded["script_sha256"]
    directory.mkdir(parents=True,exist_ok=True)
    # Use exactly the same neutral cameras as 01, and fixed native pose centres.
    old.load(BASE)
    centres = review.control_centres()
    for label,path in (("01",BASE),("02",NEW)):
        for view,(p,d,(w,h),span) in (pri.VIEWS | cc.DETAILS).items():
            old.load(path)
            pri.hide_decor()
            pri.bind()
            s,cam = review.setup()
            if view in ("side","top","opening","rim","seam"):
                visible = {pri.UPPER+"L",pri.SOLE+"L",cc.COLLAR+"L",cc.CAP+"L"}
                if view == "rim":
                    visible.update(cc.garment_names("L")[:2])
                for o in s.objects:
                    if o.type == "MESH" and o.name not in visible:
                        o.hide_render = True
            if view == "top":
                d = (0,.00001,7)
            review.render(s,cam,directory/f"{label}-{view}.png",p,d,w,h,span)
        old.load(path)
        pri.bind()
        pri.hide_decor()
        s,cam = review.setup()
        show_net()
        s.display.shading.color_type = "OBJECT"
        for o in s.objects:
            if o.type == "MESH":
                o.color = (.83,.32,.24,1.) if o.name == NET else (.65,.65,.65,1.)
        review.render(s,cam,directory/f"{label}-net.png",(0,.04,1.83),(4,9,1.4),600,470,5.12)

        old.load(path)
        pri.hide_decor()
        s,cam = review.setup()
        bpy.data.objects[pri.RIG].data.pose_position = "POSE"
        for action,frame,side in cc.MARKS:
            review.pose(action,frame)
            review.render(s,cam,directory/f"{label}-{action}{frame:g}.png",centres[action,frame],
                          (7 if side=="L" else -7,-2 if action=="Run" else 3,.9),500,440,1.56)


def sheets(directory):
    from PIL import Image, ImageDraw, ImageFont
    blocked = not json.loads((HERE/"measurements.json").read_text())["fit_checks_passed"]

    def font(size,bold=False):
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"
                                  +("-Bold" if bold else "")+".ttf",size)

    def sheet(file,title,sub,rows,width):
        im = Image.new("RGB",(2*width+54,sum(h+32 for _,_,h in rows)+117),"#1e282b")
        d = ImageDraw.Draw(im)

        def text(x,y,label,size,bold=False):
            d.text((x,y),label,font=font(size,bold),fill="#f1f3ec" if bold else "#c3d0d1")

        text(20,12,title,25,True)
        text(20,48,sub,15)
        text(20,80,"COLLAR + CAP 01  /  CONTROL",15,True)
        text(width+34,80,"COLLAR + CAP 02  /  BLOCKED DIAGNOSTIC" if blocked
             else "COLLAR + CAP 02  /  NEUTRAL CANDIDATE",15,True)
        y=106
        for view,label,pix in rows:
            text(20,y,label,15,True)
            for i,mode in enumerate(("01","02")):
                with Image.open(directory/f"{mode}-{view}.png") as src:
                    src = src.convert("RGB")
                    src.thumbnail((width,pix),Image.Resampling.LANCZOS)
                    im.paste(src,(20+i*(width+14)+(width-src.width)//2,y+21))
            y += pix+32
        im.save(HERE/file,optimize=True)

    sheet("neutral-orthos.png","Angler boots / collar and cap cleanup",
          "Bind pose · exact matched Blender clay cameras",
          (("front","Front / both boots with leg context",333),
           ("side","Outer side / L boot isolated, toe left",333),
           ("top","Top / L boot isolated, toe up",448),
           ("three-quarter","Front three-quarter / both boots",352)),500)
    sheet("neutral-gameplay.png","Angler boots / whole-character fit",
          "Bind pose · 41° camera approximation, not game capture",
          (("gameplay","Matched front oblique",445),),572)
    sheet("neutral-details.png","Angler boots / wall and seam",
          "Bind pose · left boot · original trim hidden",
          (("rim","Rim / sock and leg visible",354),
           ("opening","Open throat / sock and leg hidden",354),
           ("seam","Toe seam and sole seat / garments hidden",354),
           ("net","Rear three-quarter / net visible and tinted for inspection",354)),500)
    for action, marks in (("Run",((3,"R"),(4,"R"),(11,"L"),(12,"L"))),
                          ("Sprint",((4,"R"),(4.25,"R"),(10,"L"),(10.25,"L")))):
        sheet(f"bent-{action.lower()}.png",f"Angler boots / {action} regression screen",
              "Fixed native clip poses · not playback or movement signoff",
              [(f"{action}{f:g}",f"{action} f{f:g} / {side} boot — matched outer oblique",350)
               for f,side in marks],430)


if __name__ == "__main__":
    if sys.argv[1:2] == ["sheets"]:
        sheets(Path(sys.argv[2]))
    else:
        setup_blender()
        args = sys.argv[sys.argv.index("--")+1:]
        if args == ["stage"]:
            stage()
        elif len(args)==2 and args[0]=="render":
            render(Path(args[1]))
        elif len(args)==2 and args[0]=="render-diagnostic":
            render(Path(args[1]),diagnostic=True)
        elif args==["measure-visible-net"]:
            file = HERE/"measurements.json"
            recorded = json.loads(file.read_text())
            assert digest(NEW) == recorded["candidate_sha256"]
            recorded["visible_bind_net"] = measure_net()
            # Upgrade the label of the stored 01-style, hidden-collection probe.
            for state in ("before","after"):
                for boot in recorded[f"bind_profile_{state}"].values():
                    if "visible_bind_net" in boot:
                        boot["hidden_source_net_probe"] = boot.pop("visible_bind_net")
            recorded["script_sha256"] = digest(Path(__file__))
            recorded["count_notes"] = ("BVH triangle overlap pairs; not penetration depths/volumes or playback. "
                "Net data in legacy pose rows use a hidden collection and may lack the object transform. "
                "The visible_bind_net rows explicitly enable the collection before probing.")
            file.write_text(json.dumps(recorded,indent=2)+"\n")
        else:
            raise SystemExit("Expected -- stage, -- render DIRECTORY, -- render-diagnostic DIRECTORY, or -- measure-visible-net")
