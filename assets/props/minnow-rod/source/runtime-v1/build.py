"""Build the separate Minnow runtime author file from the pinned styled BLEND."""
from collections import Counter
import hashlib
import importlib.util
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from geometry import build_eye, build_fin, build_loft, build_tube, tube_coordinates

SOURCE = HERE.parent / "styled-v1/minnow-styled-v1.blend"
SHA = "6da13c1cf60c28376510a844a83730c082b86d24bb0802609c4c6c9a1e31aa72"
SOLO = "01 | Minnow standalone"
EQ = "02 | Minnow rough motion"
SOLO_ROD = "Minnow | palm origin"
EQ_ROD = "Minnow | fit-v3 attachment offset"
RIG = "Angler | skeleton"
HANG = "Hanging set | tip departure.001"
FEED = "Line | spool to tip guide.001"


def sha(path):
    return hashlib.file_digest(path.open("rb"), "sha256").hexdigest()


def safe_output(path):
    path = Path(path).absolute()
    for p in (path, *path.parents):
        if p.is_symlink():
            raise ValueError(f"Refusing to write through link {p}")
    if path.exists():
        raise FileExistsError(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def frame(scene, f):
    return scene.frame_set(int(f), subframe=f%1)


def select_scene(name):
    bpy.context.window.scene = scene = bpy.data.scenes[name]
    frame(scene, 1)
    return scene


def style_module():
    spec = importlib.util.spec_from_file_location("styled",
                                                   SOURCE.with_name("build.py"))
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(SOURCE.parent))
    spec.loader.exec_module(m)
    return m


def retarget_driver(owner, path, expression, rig, prop, alias):
    driver = owner.driver_add(path).driver
    driver.type = "SCRIPTED"
    driver.expression = expression
    v = driver.variables.new()
    v.name, v.type = alias, "SINGLE_PROP"
    v.targets[0].id, v.targets[0].data_path = rig, f'["{prop}"]'


def replace_curve(o, mesh, rig):
    name = o.name
    o.name = name+" | source sweep"
    repl = bpy.data.objects.new(name, mesh)
    for col in o.users_collection:
        col.objects.link(repl)
    repl.parent, repl.parent_type = o.parent, o.parent_type
    repl.matrix_parent_inverse = o.matrix_parent_inverse
    repl.matrix_basis = o.matrix_basis
    if o.animation_data:
        assert rig and len(o.animation_data.drivers) == 2, name
        for f in o.animation_data.drivers:
            assert f.data_path in ("hide_render", "hide_viewport")
            retarget_driver(repl, f.data_path, "v < 0.5", rig, "Local lure visible", "v")
    bpy.data.objects.remove(o, do_unlink=True)
    return repl


def add_keys(o, bind, rig):
    for name, (positions, slider_max) in bind.items():
        k = o.shape_key_add(name=name, from_mix=False)
        k.slider_max = slider_max
        for v, pos in zip(k.data, positions):
            v.co = pos
        if name == "Basis":
            continue
        sign = "" if name.endswith("Load") else "-"
        retarget_driver(k, "value", f"max(0,{sign}b)", rig, "Blank load", "b")


FEED_GRID = tuple(i/8 for i in range(-8,17))


def feed_anchor_coords(o):
    """Re-evaluate the original POLY bevel at an independent grid of signed load."""
    ds = o.data.copy()
    ds.animation_data_clear()
    tmp = bpy.data.objects.new("Feed section bake scratch", ds)
    bpy.context.scene.collection.objects.link(tmp)
    ss, = ds.splines
    evs, = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.splines
    # At source f1 load == 0; driver coefficients are stored in its equations.
    base = [p.co.copy() for p in evs.points]
    for p, co in zip(ss.points, base):
        p.co = co
    motion = {}
    for i in range(1,5):
        for axis in (0,2):
            f, = [f for f in o.data.animation_data.drivers
                  if f.data_path.endswith(f"points[{i}].co") and f.array_index == axis]
            expected = "+b*" if axis == 0 else "-abs(b)*"
            motion[i,axis] = float(f.driver.expression.split(expected)[1]) * (1 if axis == 0 else -1)
    # tube recipe uses the object name, not the name of its data.
    o_name = o.name
    o.name = "Feed anchor source"
    tmp.name = o_name
    anchors = {}
    for load in FEED_GRID:
        for i in range(1,5):
            ss.points[i].co.x = base[i].x + motion[i,0]*load
            ss.points[i].co.z = base[i].z + motion[i,2]*abs(load)
        ds.update_tag()
        bpy.context.view_layer.update()
        anchors[load] = tube_coordinates(tmp, bpy.context.evaluated_depsgraph_get())[0]
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.curves.remove(ds)
    o.name = o_name
    return anchors


def add_feed_keys(o, anchors, rig):
    o.shape_key_add(name="Basis", from_mix=False)
    for load, verts in anchors.items():
        if not load:
            continue
        k = o.shape_key_add(name=f"Runtime feed | {load:+.3f}", from_mix=False)
        for v, pos in zip(k.data, verts):
            v.co = pos
        retarget_driver(k, "value", f"max(0,1-8*abs(b-({load})))", rig, "Blank load", "b")


def clean(scene, rod):
    keep = {rod, *rod.children_recursive}
    if scene.name == EQ:
        keep.update(o for o in scene.objects if o.type in {"MESH","ARMATURE","EMPTY"}
                    and any(c.name[:2] in {f"{i:02}" for i in range(9)}
                            for c in o.users_collection))
    for o in list(scene.objects):
        if o not in keep or o.type not in {"MESH","ARMATURE","EMPTY"}:
            bpy.data.objects.remove(o, do_unlink=True)
    scene.camera = None
    scene.render.filepath = "//"
    return keep


def main(out):
    assert sha(SOURCE) == SHA
    out = safe_output(out)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE), load_ui=False)
    style = style_module()
    result = {}
    for scene_name, root in ((SOLO,SOLO_ROD),(EQ,EQ_ROD)):
        s = select_scene(scene_name)
        rig = s.objects.get(RIG)
        parts = [o.name for o in s.objects[root].children_recursive if o.type in {"CURVE","MESH"}]
        assert len(parts) == 39
        for name in parts:
            o = s.objects[name]
            if o.type == "CURVE":
                anchors = feed_anchor_coords(o) if name == FEED else None
                mesh = build_tube(o, bpy.context.evaluated_depsgraph_get())
                o = replace_curve(o, mesh, rig)
                if anchors:
                    add_feed_keys(o, anchors, rig)
            else:
                bind = {}
                if name.startswith("Lure | eye proxy"):
                    mesh = build_eye(o, style)
                elif name.startswith(("Lure | forked tail","Lure | dorsal fin")):
                    mesh = build_fin(o)
                    o.modifiers.clear()
                else:
                    mesh, bind = build_loft(o, style)
                o.data = mesh
                if bind:
                    add_keys(o, bind, rig)
            mesh.calc_loop_triangles()
        clean(s, s.objects[root])
        result[scene_name] = Counter({name:len(s.objects[name].data.loop_triangles) for name in parts})
        print(scene_name, sum(result[scene_name].values()), dict(result[scene_name]), flush=True)
        assert 1200 <= sum(result[scene_name].values()) <= 2000
    select_scene(EQ)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, relative_remap=False)
    assert sha(SOURCE) == SHA
    print("Author SHA:", sha(out), flush=True)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--")+1])
