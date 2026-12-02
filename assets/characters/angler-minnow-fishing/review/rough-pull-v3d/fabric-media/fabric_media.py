"""Render and verify the frozen Pull fabric comparison. Never save a blend."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

sys.dont_write_bytecode = True
REVIEW = Path(__file__).resolve().parent
ASSET = REVIEW.parents[2]
PREVIEW = ASSET / "preview/rough-pull-v3d/fabric-decision"
SOURCES = {
    "wrist-base": ("Wrist base", "source/rough-pull-v3d/wrist-corrected-base.blend",
                   "f843ef3677de28b2472814941bbc3c1b345215dcc47fccd1915d4671c49e4db3"),
    "pressure-study": ("Pressure study", "source/rough-pull-sleeve-pressure/pull-sleeve-pressure-study.blend",
                       "815f2e4c7fa07bca14bb5fea0f34ac54a20d50eb8988559ffd9558fcd0f0b11e"),
}
FIRST, LAST, FPS = 245, 303, 24
FRAMES = range(FIRST, LAST + 1)
VIEWS = {
    "gameplay": ("V3 • Gameplay", (704, 572), "V3 Gameplay | Saved camera, uncropped"),
    "front-shoulder": ("V3 • Front", (960, 960), "V3 Front | Widened shoulder detail"),
}
FRONT_SCALE, FRONT_OFFSET = 2.24, (.075, 0, .2033)
FLOOR = "Rough | ground registration"
DETAIL = ("Sleeve • folded cotton", "Hood • rolled throat", "Face • cheek and jaw loops",
          "Fingerless palm", "Glove • squared gauntlet", "Digit", "Thumb", "Reel housing",
          "Spool", "External bail arch", "Crank", "Single winding knob")
STILLS = (250, 259, 270, 287, 289, 294)
BG, TEXT, MUTED = "#18202a", "#ffffff", "#c0cfdb"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_sources():
    for _, path, digest in SOURCES.values():
        if sha(ASSET / path) != digest:
            raise SystemExit(f"Source SHA-256 mismatch: {path}")


def render(scratch, role):
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    sys.path.insert(0, str(ASSET / "source/rough-pull-wrap-study"))
    from render_wrap import OFFSET, PALM, SCENE, SLEEVE, TIP

    _, source, digest = SOURCES[role]
    assert Path(bpy.data.filepath).resolve() == ASSET / source
    assert sha(ASSET / source) == digest
    scene = bpy.data.scenes[SCENE]
    bpy.context.window.scene = scene
    scene.frame_set(1)
    assert scene.render.fps == FPS and scene.render.fps_base == 1
    assert scene.render.pixel_aspect_x == scene.render.pixel_aspect_y == 1
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.resolution_percentage = 100
    assert not scene.render.use_border
    scene.display.render_aa = "8"
    shade = scene.display.shading
    shade.color_type, shade.show_cavity, shade.background_type = "OBJECT", True, "WORLD"
    rod_children = set(scene.objects[OFFSET].children_recursive)
    for obj in scene.objects:
        if obj.type not in {"MESH", "CURVE"}:
            continue
        value = .65
        if obj in rod_children:
            value = .18 if obj.name.startswith(("Blank", "Line", "Single winding knob")) else .31
        if obj.name in (*SLEEVE, PALM):
            value = .37
        if obj.name in TIP:
            value = .81
        obj.color = (value, value, value, 1)
    # Only the registration floor is suppressed for a matched neutral plate.
    # All original character/gear visibility and depth occlusion are preserved.
    scene.objects[FLOOR].hide_render = True
    inputs = {"source_sha256": digest, "blender": bpy.app.version_string,
              "blender_build": bpy.app.build_hash.decode(), "frames": {}}
    for view, (name, size, _) in VIEWS.items():
        scene.frame_set(1)
        camera = scene.objects[name]
        assert camera.data.type == "ORTHO" and camera.parent is None
        assert camera.animation_data is None and camera.data.animation_data is None
        if view == "front-shoulder":
            # Render-process-only reframe, with the original front direction.
            camera.data.ortho_scale = FRONT_SCALE
            camera.location += Vector(FRONT_OFFSET)
        scene.camera = camera
        scene.render.resolution_x, scene.render.resolution_y = size
        bpy.context.view_layer.update()
        meta = inputs["frames"][view] = {
            "camera": name,
            "camera_matrix_world": [list(row) for row in camera.matrix_world],
            "camera_ortho_scale_bu": camera.data.ortho_scale,
            "camera_shift": [camera.data.shift_x, camera.data.shift_y],
            "per_panel_resolution_px": list(size),
            "scenes_rendered_in_order": [],
        }
        dest = scratch / role / view
        dest.mkdir(parents=True, exist_ok=True)
        detail = [obj for obj in scene.objects if obj.type == "MESH" and obj.name.startswith(DETAIL)]
        assert detail
        bounds = [1., 1., 0., 0.]
        for frame in FRAMES:
            scene.frame_set(frame)
            if view == "front-shoulder":
                deps = bpy.context.evaluated_depsgraph_get()
                for obj in detail:
                    assert not obj.hide_render and not obj.evaluated_get(deps).hide_render, (obj.name, frame)
                    ev = obj.evaluated_get(deps)
                    mesh = ev.to_mesh()
                    for vert in mesh.vertices:
                        x, y, z = world_to_camera_view(scene, camera, ev.matrix_world @ vert.co)
                        assert .01 < x < .99 and .01 < y < .99 and z > 0, (obj.name, frame, x, y, z)
                        bounds = [min(bounds[0], x), min(bounds[1], y), max(bounds[2], x), max(bounds[3], y)]
                    ev.to_mesh_clear()
            output = dest / f"{frame:04d}.png"
            scene.render.filepath = str(output)
            bpy.ops.render.render(write_still=True)
            assert output.stat().st_size > 0, f"Empty render output: {output}"
            meta["scenes_rendered_in_order"].append(frame)
        if view == "front-shoulder":
            inputs["front_detail_bounds_xyxy_normalized_y_up"] = bounds
    (scratch / role / "render.json").write_text(json.dumps(inputs, indent=2) + "\n")


def pack(scratch):
    from PIL import Image, ImageDraw

    # The existing v3c reviewer encoder already normalizes MP4 timestamp
    # metadata, verifies the 24 fps/2.458333333 s clock and counts decoded frames.
    video = runpy.run_path(str(ASSET / "review/rough-pull-v3c/media/pack_media.py"))
    encode, font = video["encode"], video["font"]
    assert (FIRST, LAST) == (video["FIRST"], video["LAST"])
    render_info, plates = {}, {}
    for role, (_, _, digest) in SOURCES.items():
        inputs = json.loads((scratch / role / "render.json").read_text())
        assert inputs["source_sha256"] == digest
        for view, (_, size, _) in VIEWS.items():
            assert inputs["frames"][view]["scenes_rendered_in_order"] == list(FRAMES)
            path = scratch / role / view
            assert sorted(p.name for p in path.glob("*.png")) == [f"{f:04d}.png" for f in FRAMES]
            for f in FRAMES:
                with Image.open(path / f"{f:04d}.png") as raw:
                    assert raw.size == size and raw.mode == "RGBA", (role, view, f, raw.size, raw.mode)
                    plate = Image.new("RGBA", raw.size, "#3e3e3e")
                    plate.alpha_composite(raw)
                    plates[role, view, f] = plate.convert("RGB")
        render_info[role] = inputs
    a, b = render_info.values()
    assert a["frames"] == b["frames"], "camera, dimensions, or scene traversal mismatch"
    assert (a["blender"], a["blender_build"]) == (b["blender"], b["blender_build"])

    clips = {}
    for view, (_, (w, h), note) in VIEWS.items():
        sequence = scratch / f"matched-{view}"
        sequence.mkdir(exist_ok=True)
        header = 68
        for f in FRAMES:
            image = Image.new("RGB", (w * 2, h + header), BG)
            draw = ImageDraw.Draw(image)
            for i, (role, (label, _, _)) in enumerate(SOURCES.items()):
                x = i * w
                image.paste(plates[role, view, f], (x, header))
                draw.text((x + 14, 10), label, font=font(25, True), fill=TEXT)
                draw.text((x + w - 14, 23), f"f{f}  |  1×", font=font(19), fill=MUTED, anchor="rm")
                draw.text((x + 14, 43), note, font=font(16), fill=MUTED)
            draw.line((w, 0, w, header - 1), fill=MUTED)
            image.save(sequence / f"{f - FIRST:04d}.png", compress_level=3)
        name = f"pull-v3d-fabric-matched-{view}.mp4"
        clips[name] = dict(encode(sequence, scratch / name), view=view,
                           dimensions_px=[2 * w, h + header], camera_note=note)

    sheet_name = "matched-front-shoulder-phases.png"
    w, h, label_w, gap, header = 640, 640, 131, 8, 75
    block = 2 * (h + gap) + 29
    sheet = Image.new("RGB", (label_w + 3 * (w + gap), header + 2 * block), BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((13, 9), "Pull | Front shoulder detail", font=font(25, True), fill=TEXT)
    draw.text((13, 42), "Same front angle and framing | Seam remains visible under load and at release",
              font=font(17), fill=MUTED)
    phases = ("Entry splice", "Early load", "Loaded hold", "Late hold", "Release", "Exit splice")
    for i, f in enumerate(STILLS):
        x, y = label_w + i % 3 * (w + gap), header + i // 3 * block
        draw.text((x, y + 3), f"f{f}  |  {phases[i]}", font=font(18, True), fill=MUTED)
        for j, (role, (label, _, _)) in enumerate(SOURCES.items()):
            top = y + 29 + j * (h + gap)
            if i % 3 == 0:
                draw.multiline_text((13, top + 6), label.replace(" ", "\n"),
                                    font=font(17, True), fill=TEXT, spacing=4)
            sheet.paste(plates[role, "front-shoulder", f].resize((w, h), Image.Resampling.LANCZOS), (x, top))
    sheet.save(scratch / sheet_name, compress_level=7)
    check_sources()
    manifest = {
        "scope": "render-only decision evidence; not a clearance pass or accepted revision",
        "sources": {role: {"label": label, "asset_path": path, "sha256": digest}
                    for role, (label, path, digest) in SOURCES.items()},
        "source_hashes_verified_before_and_after": True,
        "panel_order_left_to_right_and_sheet_top_to_bottom": [entry[0] for entry in SOURCES.values()],
        "encoding": "H.264/MP4 yuv420p, 24 fps, no audio",
        "speed": 1,
        "clips": clips,
        "review_sheet": {"asset_path": str((REVIEW / sheet_name).relative_to(ASSET)),
                         "sha256": sha(scratch / sheet_name),
                         "dimensions_px": list(sheet.size), "scene_frames": list(STILLS)},
        "render": render_info,
    }
    PREVIEW.mkdir(parents=True, exist_ok=True)
    for name in clips:
        (PREVIEW / name).write_bytes((scratch / name).read_bytes())
    (REVIEW / sheet_name).write_bytes((scratch / sheet_name).read_bytes())
    (PREVIEW / "playback.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--render", choices=SOURCES, help=argparse.SUPPRESS)
    mode.add_argument("--pack-only", action="store_true", help="re-encode previously rendered scratch frames")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)
    scratch = args.scratch.resolve()
    check_sources()
    if args.render:
        render(scratch, args.render)
    else:
        if not args.pack_only:
            for role, (_, path, _) in SOURCES.items():
                subprocess.run(["blender", "-b", "--factory-startup", "--disable-autoexec",
                                str(ASSET / path), "-t", "3", "--python-exit-code", "1",
                                "--python", str(Path(__file__).resolve()), "--", str(scratch),
                                "--render", role], check=True)
        pack(scratch)
