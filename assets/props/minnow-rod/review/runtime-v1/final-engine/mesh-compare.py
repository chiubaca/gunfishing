"""Compare Three.js evaluated surfaces to Blender at the diagnostic phases."""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "source/runtime-v1"))
from verify import (EQ, KNOB, PADS, SOURCE, frame, select_scene, sha, source_mesh, tree, cloud, hausdorff, np, bpy)

probe, output = map(Path, sys.argv[sys.argv.index("--") + 1:])
assert sha(SOURCE) == "6da13c1cf60c28376510a844a83730c082b86d24bb0802609c4c6c9a1e31aa72"
bpy.ops.wm.open_mainfile(filepath=str(SOURCE), load_ui=False)
scene = select_scene(EQ)
rod = "Blank | bowed taper.001"
results = {}
for file in sorted(probe.glob("*.json")):
    if file.name == "probe.json":
        continue
    clip, fs = file.stem.split("-")
    f = float(fs)
    frame(scene, f)
    deps = bpy.context.evaluated_depsgraph_get()
    data = json.loads(file.read_text())
    assert len(data) == 10, (file, data.keys())
    browser = {
        name: (mesh["vertices"],
               [tuple(mesh["triangles"][i:i+3]) for i in range(0, len(mesh["triangles"]), 3)])
        for name, mesh in data.items()
    }
    source = {name: source_mesh(scene.objects[name], deps) for name in browser}
    comparisons = {}
    for label, meshes in (("source", source), ("three", browser)):
        knob, blank = tree(meshes[KNOB]), tree(meshes[rod])
        comparisons[label] = {
            name: [bool(tree(meshes[name]).overlap(knob)), bool(tree(meshes[name]).overlap(blank))]
            for name in PADS
        }
        comparisons[label]["sleeve_vs_hood"] = bool(
            tree(meshes["Sleeve • folded cotton.001"]).overlap(tree(meshes["Hood • rolled throat 1"]))
        )
    # Compare the character vertex clouds; the rod surfaces intentionally have
    # different tessellation. BVH flags are sampled intersections, not depth.
    comparisons["character_cloud_delta_BU"] = {
        n: max(cloud(source[n][0], browser[n][0]), cloud(browser[n][0], source[n][0]))
        for n in browser if n not in {rod, KNOB, "Line | spool to tip guide.001"}
    }
    comparisons["optimized_surface_sample_delta_BU"] = {
        n: hausdorff(tuple(map(np.asarray, source[n])), tuple(map(np.asarray, browser[n])))
        for n in (rod, KNOB, "Line | spool to tip guide.001")
    }
    results[file.stem] = comparisons
output.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
print(f"Compared {len(results)} source and browser poses")
