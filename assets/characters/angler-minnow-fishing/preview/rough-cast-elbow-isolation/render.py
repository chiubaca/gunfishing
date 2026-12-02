"""Render only: reopen the four frozen inputs, never save a Blender scene."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
INPUTS = {
    "stock": ("source/rough-cast-elbow-isolation/left-only.blend",
              "55f0740ea79b96f42c3ed86fa47d2d81dc758efebf6f5dbf5610149b41df6374", (False, False)),
    "skin": ("source/rough-cast-elbow-isolation/skin-only.blend",
             "20ad15aed327f84eae22340e60dd86e34d4c35299b414a61a5460622c2d086a8", (True, False)),
    "sleeve": ("source/rough-cast-elbow-isolation/sleeve-only.blend",
               "6efd80f1f650f0917da0aeeaf34a1b1cc4f92c202aa8296e400ae6812a9e848b", (False, True)),
    "both": ("source/rough-cast-elbow-local/cast-elbow-local.blend",
             "8e2a7844c56bea2c6652283d7dfa7016c888b090846b2cc88baa632d16017032", (True, True)),
}
CAST = tuple(range(1, 62))
CORRECTIVES = {"Arm • bending loops": "Right elbow — round follow-through",
               "Sleeve • folded cotton": "Right sleeve hem — follow elbow"}


def hashes():
    return {role: hashlib.sha256((A / path).read_bytes()).hexdigest()
            for role, (path, _, _) in INPUTS.items()}


def camera_record(cam):
    return {"name": cam.name, "type": cam.data.type, "ortho_scale": cam.data.ortho_scale,
            "shift_xy": [cam.data.shift_x, cam.data.shift_y],
            "clip_start_end": [cam.data.clip_start, cam.data.clip_end],
            "world_matrix": [list(row) for row in cam.matrix_world]}


def settings(scene):
    display, r = scene.display, scene.render
    sh, vs = display.shading, scene.view_settings
    return {
        "engine": r.engine, "fps": [r.fps, r.fps_base], "scale_percent": r.resolution_percentage,
        "pixel_aspect": [r.pixel_aspect_x, r.pixel_aspect_y],
        "format": r.image_settings.file_format, "transparent": r.film_transparent,
        "aa": display.render_aa, "light": [sh.light, sh.studio_light, list(display.light_direction)],
        "object_colors": [sh.color_type, {o.name: list(o.color) for o in scene.objects
                                         if o.type in ("MESH", "CURVE")}],
        "cavity": [sh.show_cavity, sh.cavity_type, sh.curvature_ridge_factor, sh.curvature_valley_factor,
                   sh.cavity_ridge_factor, sh.cavity_valley_factor],
        "shadows": [sh.show_shadows, display.shadow_shift, display.shadow_focus],
        "outline": [sh.show_object_outline, list(sh.object_outline_color)],
        "specular": sh.show_specular_highlight,
        "background": [sh.background_type, list(sh.background_color)],
        "color_management": [scene.display_settings.display_device, vs.view_transform, vs.look,
                             vs.exposure, vs.gamma],
    }


def motion_digest(rig, offset):
    """Observe sampled pose/placement; no mesh, animation or visibility overrides."""
    dg = bpy.context.evaluated_depsgraph_get()
    er = rig.evaluated_get(dg)
    h = hashlib.sha256(np.asarray(er.matrix_world, dtype="<f4").tobytes())
    for b in sorted(er.pose.bones, key=lambda x: x.name):
        h.update(b.name.encode())
        h.update(np.asarray(b.matrix, dtype="<f4").tobytes())
    for o in sorted((offset, *offset.children_recursive), key=lambda x: x.name):
        ev = o.evaluated_get(dg)
        h.update(o.name.encode())
        h.update(np.asarray(ev.matrix_world, dtype="<f4").tobytes())
        h.update(bytes((ev.hide_render, ev.hide_viewport)))
    return h.hexdigest()


def main(scratch):
    spec = importlib.util.spec_from_file_location(
        "previous_camera_factory", A / "review/rough-cast-arms-v2/render.py")
    ref = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ref)  # Only imports the previous camera/settings helpers.
    from evaluate import DIGITS, GEAR, IDS, OFFSET, PARTS, PIXEL_BOX, TORSO, projection

    before = hashes()
    assert before == {k: pin for k, (_, pin, _) in INPUTS.items()}, before
    scene = ref.open_scene(A / INPUTS["stock"][0])
    ref.set_frame(scene, 42)
    rig = scene.objects[ref.RIG]
    r, l = [[rig.matrix_world @ rig.pose.bones[f"{n}.{side}"].head for n in ref.JOINTS] for side in "RL"]
    V = ref.Vector
    side = l[0] - r[0]
    side.z = 0
    side.normalize()
    forward = V((side.y, -side.x, 0))
    detail = (sum(r, V())/3 + V((0, -.09, -.04)), -side-forward*.30+V((0, 0, .12)), 1.7)

    scratch.mkdir(parents=True, exist_ok=False)
    scenes, cameras, motion, shaped, visibility, frames = {}, {}, {}, {}, {}, {}
    for role, (path, _, active) in INPUTS.items():
        scene = ref.open_scene(A / path)
        ref.set_neutral(scene)
        ref.set_frame(scene, 42)
        rig, offset = scene.objects[ref.RIG], scene.objects[OFFSET]
        cast, = [strip for track in rig.animation_data.nla_tracks
                 for strip in track.strips if strip.name == "Cast"]
        clock = [cast.frame_start, cast.frame_end, cast.action_frame_start, cast.action_frame_end,
                 cast.scale, cast.repeat]
        assert clock == [1, 61, 1, 61, 1, 1], (role, clock)
        scenes[role] = settings(scene)
        assert scenes[role]["fps"] == [24, 1] and scenes[role]["engine"] == "BLENDER_WORKBENCH"
        assert scenes[role]["scale_percent"] == 100 and scenes[role]["pixel_aspect"] == [1, 1]
        assert scenes[role]["format"] == "PNG"
        game = scene.objects[ref.OBLIQUE]
        assert scene.camera == game
        right = ref.camera(scene, "Review | fixed right", *detail)
        cameras[role] = {}
        shaped[role] = {}
        for (name, key_name), expected in zip(CORRECTIVES.items(), active):
            obj = scene.objects[name]
            assert obj.vertex_groups and all(g.name.endswith(".R") for g in obj.vertex_groups)
            key = obj.data.shape_keys
            assert (key is not None) == expected, (role, name)
            if key:
                assert len(key.key_blocks) == 2 and key.key_blocks[key_name].value == 1
            shaped[role][name] = key_name if key else None

        motion[role] = []
        frames[role] = {}
        for view, cam, size, requested in (
            ("game", game, (ref.W, ref.H), CAST if role in ("stock", "skin") else (42,)),
            ("right", right, (650, 560), (42,)),
        ):
            folder = scratch / role / view
            folder.mkdir(parents=True)
            scene.camera = cam
            scene.render.resolution_x, scene.render.resolution_y = size
            cameras[role][view] = {**camera_record(cam), "native_px": size}
            frames[role][view] = requested
            assert cam.data.type == "ORTHO"
            for f in CAST if view == "game" else requested:
                ref.set_frame(scene, f)
                assert scene.frame_current == f and scene.frame_subframe == 0
                assert cameras[role][view] == {**camera_record(cam), "native_px": size}
                if view == "game":
                    motion[role].append(motion_digest(rig, offset))
                    if f == 42:
                        objects = {
                            f"{k}_{side}": scene.objects[n + (".001" if side == "L" else "")]
                            for side in "RL" for k, n in (*PARTS.items(), *((n, n) for n in DIGITS))
                        } | {k: scene.objects[n] for k, n in (TORSO | GEAR).items()}
                        game_diagnostic = projection(scene, cam, objects, folder, f, f)
                        visibility[role] = {k: game_diagnostic["parts"][k]
                                            for k in ("arm_R", "sleeve_R", "arm_L", "sleeve_L")}
                if f in requested:
                    scene.render.filepath = str(folder / f"{f:04d}.png")
                    bpy.ops.render.render(write_still=True)

    after = hashes()
    assert before == after
    for checks in (cameras, scenes, motion):
        assert all(value == checks["stock"] for value in checks.values()), list(checks)
    (scratch / "render.json").write_text(json.dumps({
        "blender": bpy.app.version_string,
        "neutral_reference": "review/cast-arm-diagnosis/evaluate.py:set_neutral",
        "source_files": {role: {"asset_relative_path": path, "sha256_before_render": before[role],
                                "sha256_after_render": after[role]}
                         for role, (path, _, _) in INPUTS.items()},
        "right_correctives_active_at_f42": shaped,
        "neutral_settings_matched": scenes["stock"],
        "cameras_matched": cameras["stock"],
        "rendered_scene_frames": frames,
        "cast_clock": {"frame_bounds_inclusive": clock[:2], "action_bounds_inclusive": clock[2:4],
                       "strip_scale": clock[4], "strip_repeat": clock[5], "scene_fps": 24},
        "cast_motion_sampled": {
            "integer_frames_matched_in_all_sources": len(CAST),
            "scope": "All evaluated Angler pose bones, rig matrix, rod offset/children matrices and hide flags",
            "combined_float_matrix_and_rod_visibility_digest": hashlib.sha256(
                "".join(motion["stock"]).encode()).hexdigest(),
        },
        "diagnostic_pixel_ownership_f42": {
            "pixel_box_native_ltrb": PIXEL_BOX, "owner_index": [*IDS, "background"],
            "method": "Nearest evaluated triangle at each native gameplay pixel center; "
                      "not Workbench RGB; no antialiasing or shadows.",
            "parts": visibility,
        },
    }, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--")+1]).resolve())
