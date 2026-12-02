"""Render the two pinned Cast sources in memory; write only to private scratch."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
INPUTS = {
    "source": ("source/rough-pull-sleeve-pressure/pull-sleeve-pressure-study.blend",
               "815f2e4c7fa07bca14bb5fea0f34ac54a20d50eb8988559ffd9558fcd0f0b11e"),
    "candidate": ("source/rough-cast-elbow-local/cast-elbow-local.blend",
                  "8e2a7844c56bea2c6652283d7dfa7016c888b090846b2cc88baa632d16017032"),
}
FRAMES = (36, 41, 42, 43, 48)


def hashes():
    return {role: hashlib.sha256((A / path).read_bytes()).hexdigest()
            for role, (path, _) in INPUTS.items()}


def main(scratch):
    # Reuse the prior renderer's neutral settings and fixed detail camera factory;
    # the pinned inputs above and all destination paths are independent.
    spec = importlib.util.spec_from_file_location(
        "prior_cast_review_render", A / "review/rough-cast-arms-v2/render.py")
    ref = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ref)
    from evaluate import project

    before = hashes()
    assert before == {role: pin for role, (_, pin) in INPUTS.items()}, before
    scene = ref.open_scene(A / INPUTS["source"][0])
    ref.set_frame(scene, 42)
    rig = scene.objects[ref.RIG]
    r, l = [[rig.matrix_world @ rig.pose.bones[f"{n}.{side}"].head for n in ref.JOINTS]
            for side in "RL"]
    V = ref.Vector
    side = l[0] - r[0]
    side.z = 0
    side.normalize()
    forward = V((side.y, -side.x, 0))
    vertical = V((0, 0, .12))
    angles = {
        "reverse": (sum(r+l, V())/6 + V((.08, 0, -.03)), side+forward*.67+vertical, 2.35),
        "right": (sum(r, V())/3 + V((0, -.09, -.04)), -side-forward*.30+vertical, 1.7),
    }

    def camera_record(cam):
        return {"name": cam.name, "type": cam.data.type, "ortho_scale": cam.data.ortho_scale,
                "shift_xy": [cam.data.shift_x, cam.data.shift_y],
                "world_matrix": [list(row) for row in cam.matrix_world]}

    def right_elbow_projection(s, cam):
        # Isolate by projecting only two objects; no visibility or mesh edits.
        dg = bpy.context.evaluated_depsgraph_get()
        data = {}
        for name in ("Arm • bending loops", "Sleeve • folded cotton"):
            obj = s.objects[name]
            assert obj.vertex_groups and all(g.name.endswith(".R") for g in obj.vertex_groups)
            ev = obj.evaluated_get(dg)
            mesh = ev.to_mesh()
            try:
                vertices = [project(s, cam, ev.matrix_world @ v.co)[:2] for v in mesh.vertices]
                mesh.calc_loop_triangles()
                data[name] = [[vertices[i] for i in tri.vertices] for tri in mesh.loop_triangles]
            finally:
                ev.to_mesh_clear()
        return data

    records, elbow = {}, {}
    for role, (path, _) in INPUTS.items():
        scene = ref.open_scene(A / path)
        ref.set_neutral(scene)
        ref.set_frame(scene, 42)
        render = scene.render
        assert (render.fps, render.fps_base) == (24, 1)
        assert render.engine == "BLENDER_WORKBENCH" and render.resolution_percentage == 100
        assert render.pixel_aspect_x == render.pixel_aspect_y and render.image_settings.file_format == "PNG"
        records[role] = {}
        for view, (cam, size) in ref.cameras(scene, angles).items():
            folder = scratch / role / view
            folder.mkdir(parents=True, exist_ok=False)
            scene.camera = cam
            render.resolution_x, render.resolution_y = size
            frames = tuple(range(1, 62)) if view == "game" else FRAMES
            camera_samples = []
            for f in frames:
                ref.set_frame(scene, f)
                assert cam.data.type == "ORTHO"
                camera_samples.append(camera_record(cam))
                if view == "game" and f == 42:
                    elbow[role] = right_elbow_projection(scene, cam)
                render.filepath = str(folder / f"{f:04d}.png")
                bpy.ops.render.render(write_still=True)
            assert all(record == camera_samples[0] for record in camera_samples)
            records[role][view] = {**camera_samples[0], "native_px": size, "scene_frames": frames}
    after = hashes()
    assert before == after
    assert records["source"] == records["candidate"], records
    (scratch / "right-elbow-projection.json").write_text(json.dumps(elbow) + "\n")
    (scratch / "render.json").write_text(json.dumps({
        "blender": bpy.app.version_string, "render_engine": "BLENDER_WORKBENCH",
        "neutral_reference": "review/cast-arm-diagnosis/evaluate.py:set_neutral",
        "source_files": {role: {"asset_relative_path": path, "sha256_before_render": before[role],
                                "sha256_after_render": after[role]}
                         for role, (path, _) in INPUTS.items()},
        "scene_fps": 24, "camera_and_frame_matches": records["source"],
    }, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]).resolve())
