"""Build and check the separate equipped Tideglass variant in Blender 4.5.

blender -b -t 4 --python-exit-code 1 --python assets/props/tideglass-rod/source/equip-tideglass.py -- --rod path/to/tideglass.blend
blender -b -t 4 --python-exit-code 1 --python assets/props/tideglass-rod/source/equip-tideglass.py -- --dummy --output-root /tmp/opencode/tideglass-fit
"""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree


ASSET = Path(__file__).resolve().parents[1]
V4 = ASSET.parents[1] / "characters" / "angler-v4"
HERO = "Angler | skeleton"
HAND = "hand.R"
SOCKET = "Rod | grip socket"
ROD_RIG = "Rod | casting rig"
ROD_MESH = "Rod and reel | skinned"
HERO_MAT = "Character • illustrated colour"
ROD_BONES = {"grip", "flex.1", "flex.2", "flex.3", "flex.4", "crank"}
FRONT_VIEW = (.16, -1, .13)
V = Vector


def settings():
    parser = argparse.ArgumentParser(description=__doc__)
    rod = parser.add_mutually_exclusive_group(required=True)
    rod.add_argument("--rod", type=Path, help="Authored standalone Blender file")
    rod.add_argument("--dummy", action="store_true", help="Fit-test the accepted V4 rod")
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    args.output_root = (args.output_root or ASSET).resolve()
    if args.dummy and args.output_root == ASSET:
        parser.error("the dummy must be built outside the delivery directory")
    if args.rod and (not args.rod.is_file() or args.rod.suffix != ".blend"):
        parser.error("--rod must be an existing .blend")
    return args


def deselect():
    bpy.ops.object.select_all(action="DESELECT")


def rest_rotation(bone):
    return bone.bone.matrix_local.to_quaternion()


def set_world_rotation(bone, rotation):
    inherited = bone.parent.matrix.to_quaternion() @ rest_rotation(bone.parent).inverted()
    bone.rotation_mode = "QUATERNION"
    bone.rotation_quaternion = rest_rotation(bone).inverted() @ inherited.inverted() @ rotation
    bpy.context.view_layer.update()


def aim_bone(rig, name, direction):
    bone = rig.pose.bones[name]
    original = bone.matrix.to_quaternion()
    swing = (original @ V((0, 1, 0))).rotation_difference(V(direction).normalized())
    set_world_rotation(bone, swing @ original)


def frame_basis(x, z):
    """Right-handed frame, with x projected perpendicular to z."""
    z = V(z).normalized()
    x = (V(x) - z * V(x).dot(z)).normalized()
    return Matrix((x, z.cross(x), z)).transposed()


def pose(rig, socket, dummy=False):
    p = rig.pose.bones
    rot = lambda axis, degrees: Quaternion(axis, math.radians(degrees))
    # Keep the root, hips and feet in the accepted stance. Turn the chest
    # over the casting side and keep the gaze on the water, not the camera.
    set_world_rotation(p["spine"], rot((0, 0, 1), 8) @ rot((0, 1, 0), -4)
                       @ rest_rotation(p["spine"]))
    set_world_rotation(p["chest"], rot((0, 0, 1), 15) @ rot((0, 1, 0), -5)
                       @ rest_rotation(p["chest"]))
    set_world_rotation(p["head"], rot((0, 0, 1), -15) @ rot((1, 0, 0), 2)
                       @ rest_rotation(p["head"]))

    aim_bone(rig, "upper_arm.R", (-.46, .12, -.88))
    aim_bone(rig, "forearm.R", (-.33, -.94, -.08))
    pole_direction = (-.71, -.25, .66)
    hand_rotation = (frame_basis(p["forearm.R"].tail - p["forearm.R"].head, pole_direction)
                     @ frame_basis((-1, 0, 0), (0, -1, 0)).transposed()).to_quaternion()
    set_world_rotation(p[HAND], hand_rotation @ rest_rotation(p[HAND]))

    # The accepted fingers have one joint each; stagger the curl rather
    # than trying to emulate a multi-phalange rig or editing their weights.
    for j, degrees in enumerate((78, 84, 82, 78), 1):
        bone = p[f"digit{j}.R"]
        set_world_rotation(bone, hand_rotation @ rot((0, -1, 0), degrees)
                           @ rest_rotation(bone))
    thumb = p["thumb.R"]
    thumb_swing = (thumb.bone.tail_local - thumb.bone.head_local).rotation_difference(
        V((-.19, .055, -.060 if dummy else -.040)))
    set_world_rotation(thumb, hand_rotation @ thumb_swing @ rest_rotation(thumb))

    # One-handed light tackle: the spare hand stays low and relaxed,
    # slightly outboard of the pouch rather than crossing the reel.
    aim_bone(rig, "upper_arm.L", (.55, .05, -.83))
    aim_bone(rig, "forearm.L", (.53, -.53, -.66))
    aim_bone(rig, "hand.L", (.05, -.45, -.89))
    for j, degrees in enumerate((16, 25, 32, 39), 1):
        bone = p[f"digit{j}.L"]
        bone.rotation_mode = "QUATERNION"
        bone.rotation_quaternion = rot(rest_rotation(bone).inverted() @ V((0, 1, 0)), degrees)
    bpy.context.view_layer.update()

    # Fit authored in the hero's unchanged bind space. Socket +Z runs
    # across the palm toward the thumb. The Tideglass roll brings the
    # crank-side face forward; the short axial slide clears the knuckles.
    hand_fit = frame_basis((0, 0, 1), (0, -1, 0)).to_4x4()
    hand_fit.translation = V((-1.439, -.031, 2.495))
    if not dummy:
        hand_fit = (hand_fit @ Matrix.Translation((0, 0, .038))
                    @ rot((0, 0, 1), 221).to_matrix().to_4x4())
    desired_world = rig.matrix_world @ p[HAND].matrix @ p[HAND].bone.matrix_local.inverted() @ hand_fit
    socket.parent = rig
    socket.parent_type = "BONE"
    socket.parent_bone = HAND
    socket.matrix_parent_inverse = Matrix.Identity(4)
    bpy.context.view_layer.update()
    socket.matrix_world = desired_world
    bpy.context.view_layer.update()


def load_assembly(args):
    bpy.ops.wm.open_mainfile(filepath=str(V4 / "source" / "angler-v4.blend"))
    scene = bpy.context.scene
    scene.frame_set(1)
    rig = bpy.data.objects[HERO]
    eq = bpy.data.collections["08 • Detachable equipment"]
    eq.hide_viewport = eq.hide_render = False
    if args.dummy:
        discard = ("Net | grip socket", "Back net | complete")
    else:
        discard = tuple(o.name for o in eq.objects)
    for name in discard:
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    if not args.dummy:
        with bpy.data.libraries.load(str(args.rod.resolve()), link=False) as (source, target):
            assert {SOCKET, ROD_RIG, ROD_MESH}.issubset(source.objects), source.objects
            target.objects = [SOCKET, ROD_RIG, ROD_MESH]
        for obj in target.objects:
            eq.objects.link(obj)
    socket = bpy.data.objects[SOCKET]
    rod_rig = bpy.data.objects[ROD_RIG]
    rod_mesh = bpy.data.objects[ROD_MESH]
    assert socket.type == "EMPTY" and socket.parent is None
    assert rod_rig.parent == socket and rod_mesh.parent == rod_rig
    assert set(rod_rig.data.bones.keys()) == ROD_BONES
    assert not rod_rig.animation_data or not rod_rig.animation_data.action
    assert len(rig.data.bones) == 30 and rig.matrix_world == Matrix.Identity(4)
    for o in [socket, rod_rig, rod_mesh]:
        o.hide_viewport = o.hide_render = False
        o.hide_set(False)
    hero_meshes = [o for o in rig.children if o.type == "MESH"]
    pose(rig, socket, args.dummy)
    return rig, socket, rod_rig, rod_mesh, hero_meshes


def points(obj):
    ob = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [ob.matrix_world @ vertex.co for vertex in ob.data.vertices]


def bounds(pts):
    return tuple(f(p[i] for p in pts) for f in (min, max) for i in range(3))


def fit_probe(socket, rod, hero_meshes, dummy):
    """Sample signed radial distances to the grip surface in socket axes."""
    inv = socket.matrix_world.inverted()
    depsgraph = bpy.context.evaluated_depsgraph_get()

    def mesh_tris(obj):
        ob = obj.evaluated_get(depsgraph)
        to_socket = inv @ ob.matrix_world
        ob.data.calc_loop_triangles()
        return [to_socket @ v.co for v in ob.data.vertices], [
            tuple(f.vertices) for f in ob.data.loop_triangles]

    rod_points, rod_tris = mesh_tris(rod)
    tree = BVHTree.FromPolygons(rod_points, rod_tris, all_triangles=True)
    right_arm = [o for o in hero_meshes if
                 o.name.startswith(("Fingerless palm", "Digit ", "Thumb •", "Arm •", "Glove •", "Sleeve •"))
                 and sum(v.co.x for v in o.data.vertices) < 0]
    print("FIT: minimum signed radial distance to the grip surface "
          "(positive = clearance, negative = overlap), overlap sample %:")
    for ob in right_arm:
        if not ob.name.startswith(("Fingerless palm", "Digit ", "Thumb •")):
            continue
        vs, tris = mesh_tris(ob)
        clearances = []
        n = 5
        for a, b, c in tris:
            for i in range(n + 1):
                for j in range(n + 1 - i):
                    p = (vs[a] * i + vs[b] * j + vs[c] * (n-i-j)) / n
                    radial = V((p.x, p.y, 0))
                    if abs(p.z) >= .18 or radial.length < 1e-6:
                        continue
                    _, _, _, r = tree.ray_cast(V((0, 0, p.z)), radial.normalized(), .10)
                    if r is not None:
                        clearances.append(radial.length - r)
        if clearances:
            overlap = sum(c < -.012 for c in clearances) / len(clearances)
            near = min(clearances)
            print(f"FIT {ob.name}: {near:+.4f}, {overlap:.1%}")
            assert near <= .015 and overlap < .01, (ob.name, near, overlap)

    if dummy:
        return
    # Off-axis reel housing and crank: keep them separate from intentionally
    # contacting grip geometry when testing triangle intersections.
    off_axis = [t for t in rod_tris if all(.052 < rod_points[i].z < .342 for i in t)
                and any(rod_points[i].x > .065 for i in t)]
    assert off_axis
    reel = BVHTree.FromPolygons(rod_points, off_axis, all_triangles=True)
    hand_trees = [BVHTree.FromPolygons(*mesh_tris(o), all_triangles=True) for o in right_arm]
    assert not any(reel.overlap(h) for h in hand_trees), "reel intersects the right arm or hand"
    toward_cam = (inv.to_3x3() @ V(FRONT_VIEW)).normalized()
    assert toward_cam.dot(V((0, -1, 0))) > .9
    face_grid = [(x, -.115, z) for x, z in ((.141, .19), (.091, .19), (.191, .19), (.141, .14),
                                           (.141, .24), (.101, .15), (.101, .23), (.181, .15), (.181, .23))]
    crank = [(.185, -.142, .202), (.23, -.162, .221), (.235, -.214, .221)]
    assert not any(h.ray_cast(V(p), toward_cam, 5)[0] is not None
                   for p in face_grid + crank for h in hand_trees)
    print("FIT reel: no housing/crank triangle overlap with right arm; all 12 face/crank sightlines clear.")


def render_review(review, socket, rod, hero_meshes):
    s = bpy.context.scene
    cam = s.camera
    s.render.image_settings.file_format = "PNG"
    s.render.resolution_percentage = 100
    all_pts = [p for o in hero_meshes + [rod] for p in points(o)]

    def render(label, size, direction, center=None, ortho=None):
        s.render.resolution_x, s.render.resolution_y = size
        cam.rotation_euler = (-V(direction)).to_track_quat("-Z", "Y").to_euler()
        q = cam.rotation_euler.to_quaternion()
        if center is None:
            b = bounds([q.inverted() @ p for p in all_pts])
            center = q @ V([(b[i] + b[i+3]) / 2 for i in range(3)])
            ortho = max(b[3] - b[0], (b[4] - b[1]) * size[0] / size[1]) * 1.12
        cam.location = center + V(direction).normalized() * 11
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho
        s.render.filepath = str(review / f"equipped-{label}.png")
        bpy.ops.render.render(write_still=True)

    render("full", (1100, 1040), FRONT_VIEW)
    grip_center = socket.matrix_world @ V((.055, -.04, .055))
    render("grip", (1000, 850), FRONT_VIEW, grip_center, 1.04)
    reverse_view = (-.79, .73, .10)
    lamp = bpy.data.lights.new("Reverse grip fill", "AREA")
    lamp.energy, lamp.size = 52, 2.2
    fill = bpy.data.objects.new(lamp.name, lamp)
    s.collection.objects.link(fill)
    fill.location = grip_center + V((-.74, .60, .40)).normalized() * 2.4
    fill.rotation_euler = (grip_center - fill.location).to_track_quat("-Z", "Y").to_euler()
    render("grip-reverse", (1000, 850), reverse_view, grip_center, 1.09)
    bpy.data.objects.remove(fill, do_unlink=True)


def batch_hero(meshes):
    """Match the accepted runtime wardrobe grouping in finish_angler.py."""
    groups = {}
    for o in meshes:
        assert o.data.materials[0].name == HERO_MAT
        if o.data.shape_keys:
            continue
        category = o.users_collection[0].name[:2]
        n = o.name.lower()
        side = ".L" if sum(v.co.x for v in o.data.vertices) > 0 else ".R"
        if category == "01":
            key = "Eyes" if n.startswith("eye") else "Head"
        elif category == "02":
            key = "Hair"
        elif category == "03":
            key = "Cap"
        elif category == "04":
            key = "Shirt" if n.startswith(("undershirt", "shirt")) else "Hooded vest"
        elif category == "05":
            key = ("Shirt" if n.startswith("sleeve") else
                   "Skin" + side if n.startswith("arm") or "tip" in n else "Glove" + side)
        elif category == "06":
            key = ("Hip pouch" + side if n.startswith(("tackle", "utility sheath", "pouch")) else
                   "Belt cloth" if "hanging linen" in n else
                   "Shorts" if n.startswith(("denim", "turned cream")) else "Utility belt")
        elif category == "07":
            key = ("Leg" if n.startswith("leg") else "Sock" if n.startswith("sock") else "Boot") + side
        else:
            raise ValueError(o.name)
        groups.setdefault(key, []).append(o)
    for name, group in groups.items():
        deselect()
        for ob in group:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = group[0]
        if len(group) > 1:
            bpy.ops.object.join()
        group[0].name = name


def portable_materials(objects):
    for mat in {m for o in objects for m in o.data.materials}:
        if mat and mat.use_nodes:
            nt = mat.node_tree
            shader = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
            # Preserve a glTF-native shader graph as authored; this is the
            # V4 fallback for native Eevee ramps that the exporter cannot read.
            if shader and out:
                surface = out.inputs["Surface"]
                if mat.name == HERO_MAT or (surface.is_linked and any(
                        n.type == "SHADERTORGB" for n in nt.nodes)):
                    nt.links.new(shader.outputs[0], surface)


def glb_json(path):
    with path.open("rb") as f:
        assert f.read(4) == b"glTF"
        f.read(8)
        n = int.from_bytes(f.read(4), "little")
        assert f.read(4) == b"JSON"
        doc = json.loads(f.read(n))
        size = int.from_bytes(f.read(4), "little")
        assert f.read(4) == b"BIN\0"
        return doc, f.read(size)


def validate_v4_payload(old_file, new_file):
    """Check the runtime character's bind/geometry/atlas data against V4."""
    old, new = old_file[0], new_file[0]

    def view(file, index):
        doc, data = file
        buf = doc["bufferViews"][index]
        assert buf["buffer"] == 0 and "byteStride" not in buf
        offset = buf.get("byteOffset", 0)
        return data[offset:offset + buf["byteLength"]]

    def accessor(file, index):
        a = file[0]["accessors"][index]
        assert a.get("byteOffset", 0) == 0 and "sparse" not in a
        return view(file, a["bufferView"])

    def skin(doc):
        return next((i, s) for i, s in enumerate(doc["skins"]) if len(s["joints"]) == 30)

    old_skin_i, old_skin = skin(old)
    new_skin_i, new_skin = skin(new)
    assert [old["nodes"][i]["name"] for i in old_skin["joints"]] == [
        new["nodes"][i]["name"] for i in new_skin["joints"]]
    assert accessor(old_file, old_skin["inverseBindMatrices"]) == accessor(
        new_file, new_skin["inverseBindMatrices"]), "hero bind changed"

    def meshes(doc, s):
        return {n["name"]: doc["meshes"][n["mesh"]] for n in doc["nodes"] if n.get("skin") == s}

    old_meshes, new_meshes = meshes(old, old_skin_i), meshes(new, new_skin_i)
    assert old_meshes.keys() == new_meshes.keys() and len(new_meshes) == 22
    for name, a in old_meshes.items():
        b = new_meshes[name]
        assert a.get("extras", {}).get("targetNames") == b.get("extras", {}).get("targetNames")
        assert len(a["primitives"]) == len(b["primitives"])
        for p, q in zip(a["primitives"], b["primitives"]):
            assert accessor(old_file, p["indices"]) == accessor(new_file, q["indices"]), name
            assert len(p.get("targets", [])) == len(q.get("targets", [])), name
            for attrs, new_attrs in zip([p["attributes"]] + p.get("targets", []),
                                        [q["attributes"]] + q.get("targets", [])):
                assert attrs.keys() == new_attrs.keys(), name
                for attr, ai in attrs.items():
                    assert accessor(old_file, ai) == accessor(new_file, new_attrs[attr]), (name, attr)

    def material(file):
        doc, _ = file
        mat = next(m for m in doc["materials"] if m["name"] == HERO_MAT)
        tex = mat["pbrMetallicRoughness"]["baseColorTexture"]
        img = doc["images"][doc["textures"][tex.pop("index")]["source"]]
        return mat, view(file, img["bufferView"])

    assert material(old_file) == material(new_file), "hero material or atlas changed"


def validate(out, reference):
    file = glb_json(out)
    doc = file[0]
    nodes = doc["nodes"]
    index = {n["name"]: i for i, n in enumerate(nodes)}
    assert index[SOCKET] in nodes[index[HAND]]["children"]
    assert index[ROD_RIG] in nodes[index[SOCKET]]["children"]
    assert sorted(len(s["joints"]) for s in doc["skins"]) == [6, 30]
    assert not doc.get("animations"), "hold must be the default pose"
    validate_v4_payload(glb_json(V4 / "export" / "angler-v4.glb"), file)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(out))
    rig = bpy.data.objects[HERO]
    socket = bpy.data.objects[SOCKET]
    rr = bpy.data.objects[ROD_RIG]
    rod = bpy.data.objects[ROD_MESH]
    assert socket.parent == rig and socket.parent_bone == HAND
    assert rr.parent == socket
    assert set(rr.data.bones.keys()) == ROD_BONES and len(rig.data.bones) == 30
    heroes = [o for o in bpy.data.objects if o.type == "MESH" and any(
        m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
    assert len(heroes) == 22, [o.name for o in heroes]
    assert all(v.groups for o in heroes + [rod] for v in o.data.vertices)
    assert any(m.type == "ARMATURE" and m.object == rr for m in rod.modifiers)
    assert sum(len(f.vertices) - 2 for o in heroes for f in o.data.polygons) == 17507
    assert {k.name for o in heroes if o.data.shape_keys for k in o.data.shape_keys.key_blocks} >= {
        "Reel effort", "Victory grin"}
    assert {mat.name for o in heroes for mat in o.data.materials} == {HERO_MAT}
    assert any(i.packed_file and i.size[:] == (4096, 4096) for i in bpy.data.images)

    bpy.context.view_layer.update()
    imported = heroes + [rod]
    errors = {o.name: max(abs(a - b) for a, b in zip(reference[o.name], bounds(points(o))))
              for o in imported}
    assert max(errors.values()) < .001, errors
    bone = rig.pose.bones[HAND]

    def hand_relative(obj):
        return (rig.matrix_world @ bone.matrix).inverted() @ obj.matrix_world

    relative = hand_relative(socket)
    start = points(rod)
    bone.rotation_quaternion = bone.rotation_quaternion @ Quaternion((0, 1, 0), .33)
    bpy.context.view_layer.update()
    moved = points(rod)
    delta = max((a - b).length for a, b in zip(start, moved))
    assert delta > .05, delta
    assert max(abs(v) for row in (relative - hand_relative(socket)) for v in row) < 1e-5

    def exercise(name, axis, fixed, active):
        joint = rr.pose.bones[name]
        old_q = joint.rotation_quaternion.copy()
        joint.rotation_mode = "QUATERNION"
        joint.rotation_quaternion = old_q @ Quaternion(axis, .40)
        bpy.context.view_layer.update()
        shifts = [(a - b).length for a, b in zip(moved, points(rod))]
        joint.rotation_quaternion = old_q
        bpy.context.view_layer.update()
        assert max(shifts[i] for i in fixed) < 1e-5, name
        displacement = max(shifts[i] for i in active)
        assert displacement > .01, (name, displacement)
        return displacement

    weights = [{rod.vertex_groups[g.group].name for g in v.groups if g.weight > 1e-5}
               for v in rod.data.vertices]
    rigid = [i for i, groups in enumerate(weights) if groups == {"grip"}]
    flexed = [i for i, groups in enumerate(weights) if "flex.4" in groups]
    winding = [i for i, groups in enumerate(weights) if "crank" in groups]
    stationary = [i for i, groups in enumerate(weights) if "crank" not in groups]
    bend = exercise("flex.2", (1, 0, 0), rigid, flexed)
    turn = exercise("crank", (0, 1, 0), stationary, winding)
    print(f"VALIDATED: V4 hero geometry, inverse binds, material, 4K atlas and both morphs unchanged; "
          f"22 hero groups / 17507 tris, 30 + 6 bones; "
          f"default imported pose max bound error {max(errors.values()):.6f}; "
          f"articulated hand moved rod {delta:.3f} with constant socket transform; "
          f"bend and crank moved their targets {bend:.3f} and {turn:.3f} with fixed grip.")


def main():
    args = settings()
    review = args.output_root / "review"
    review.mkdir(parents=True, exist_ok=True)
    out = args.output_root / "export" / "angler-tideglass-equipped.glb"
    out.parent.mkdir(parents=True, exist_ok=True)
    rig, socket, rod_rig, rod, heroes = load_assembly(args)
    fit_probe(socket, rod, heroes, args.dummy)
    render_review(review, socket, rod, heroes)
    batch_hero(heroes)
    heroes = [o for o in rig.children if o.type == "MESH"]
    bpy.context.view_layer.update()
    meshes = heroes + [rod]
    reference = {o.name: bounds(points(o)) for o in meshes}
    portable_materials(meshes)
    deselect()
    for ob in [rig, socket, rod_rig] + meshes:
        ob.select_set(True)
    # Default joint transforms describe the hold; inverse binds are still
    # computed from the untouched V4 bone rest data. No autoplay required.
    bpy.ops.export_scene.gltf(filepath=str(out), use_selection=True, export_yup=True,
                             export_animations=False, export_rest_position_armature=False)
    validate(out, reference)


if __name__ == "__main__":
    main()
