"""Render playback and pose evidence from the runtime Angler fishing GLB.

Blender 4.5 plus Pillow in system Python and ffmpeg/libx264 on PATH (or --ffmpeg):
    blender -b --factory-startup -t 4 --python-exit-code 1 \
      --python assets/characters/angler-fishing/preview/render_fishing.py -- FISHING.glb

Use --reference with the static equipped GLB for camera/material calibration only.
Override sheet samples with --pose-times Cast=0:Ready,.25:Load,.5 (GLB seconds).
The input is read-only. --replace checkpoints existing outputs before publishing.
Use --resume WORK with the same input and settings to reuse complete PNGs.
"""

import argparse
from hashlib import sha256
import json
from math import ceil, floor, pi
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile


ASSET = Path(__file__).resolve().parents[1]
SCRATCH = Path("/tmp/opencode/fishing-preview")
CLIPS = ("Cast", "Reel", "Pull")
DEFAULT_BEATS = {
    "Cast": ((0, "Ready"), (8 / 54, "Load"), (19 / 54, "Backstop"),
             (25 / 54, "Release"), (31 / 54, "Rebound"), (50 / 54, "Ready"), (1, "End")),
    "Pull": ((0, "Ready"), (12 / 73, "Brace"), (24 / 73, "Under load"),
             (37 / 73, "High stop"), (56 / 73, "Lower"), (72 / 73, "Ready"), (1, "End")),
}
MAIN = (.72, -1, .24)
PROFILE = (-1, 0, .10)
WIDE = (844, 576)
INSET = (340, 308)
SHEET = (380, 274)
VIDEO = (1280, 720)
REPEATS = 3


def options(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("glb", type=Path)
    p.add_argument("--reference", action="store_true", help="Static calibration only; publish nothing")
    p.add_argument("--scratch", type=Path, default=SCRATCH)
    p.add_argument("--resume", type=Path, metavar="WORK")
    p.add_argument("--output", type=Path, default=ASSET, help="Root for preview/ and review/")
    p.add_argument("--fps", type=int, default=24, help="Playback and imported Blender timebase")
    p.add_argument("--samples", type=int, default=12, help="EEVEE samples per frame")
    p.add_argument("--pose-times", action="append", default=[], metavar="CLIP=SECONDS[:LABEL],...")
    p.add_argument("--ffmpeg", default=shutil.which("ffmpeg") or "/usr/lib/jellyfin-ffmpeg/ffmpeg")
    p.add_argument("--replace", action="store_true")
    args = p.parse_args(argv)
    if not args.glb.is_file() or args.fps <= 0 or args.samples <= 0:
        p.error("pass an existing GLB and positive fps and render sample counts")
    overrides, labels = {}, {}
    for item in args.pose_times:
        name, _, raw = item.partition("=")
        try:
            specs = [s.partition(":") for s in raw.split(",")]
            values = [float(t) for t, _, _ in specs]
        except ValueError:
            p.error(f"invalid pose times: {item!r}")
        if name not in CLIPS or not 2 <= len(values) <= 8 or sorted(set(values)) != values:
            p.error("choose a known clip and 2–8 strictly increasing pose times")
        overrides[name] = values
        labels[name] = [label for _, _, label in specs]
    args.pose_times = overrides
    args.pose_labels = labels
    return args


def glb_clips(path):
    """Use GLB sampler times, independently of Blender's NLA strip placement."""
    with path.open("rb") as f:
        magic, version, _ = struct.unpack("<4sII", f.read(12))
        length, kind = struct.unpack("<I4s", f.read(8))
        if (magic, version, kind) != (b"glTF", 2, b"JSON"):
            raise ValueError(f"Not a GLB 2.0 file: {path}")
        data = json.loads(f.read(length))
    result = {}
    for anim in data.get("animations", []):
        name = anim.get("name")
        if name in result:
            raise ValueError(f"Duplicate runtime animation name: {name}")
        inputs = [data["accessors"][s["input"]] for s in anim["samplers"]]
        result[name] = (min(x["min"][0] for x in inputs), max(x["max"][0] for x in inputs))
    return result


def output_files():
    return ["preview/fishing-actions.mp4"] + [f"review/{c.lower()}-poses.jpg" for c in CLIPS]


class Shot:
    def __init__(self, direction):
        self.direction = V(direction).normalized()
        self.rot = (-self.direction).to_track_quat("-Z", "Y")
        self.axes = np.array(self.rot.to_matrix())

    def bounds(self, points):
        xy = points @ self.axes[:, :2]
        return xy.min(axis=0), xy.max(axis=0)

    def fit(self, bounds, size, padding=1.15):
        lo = np.min([b[0] for b in bounds], axis=0)
        hi = np.max([b[1] for b in bounds], axis=0)
        x, y = (lo + hi) / 2
        width, height = size
        dx, dy = hi - lo
        span = max(dx, dy * width / height) * padding
        margin = min(width - dx * width / span, height - dy * width / span) / 2
        return self.rot @ V((x, y, 0)), span, float(margin)

    def place(self, camera, center, span):
        camera.rotation_euler = self.rot.to_euler()
        camera.location = center + (12 - center.dot(self.direction)) * self.direction
        camera.data.ortho_scale = span


def mesh_points(meshes):
    graph = bpy.context.evaluated_depsgraph_get()
    result = []
    for o in meshes:
        eo = o.evaluated_get(graph)
        mesh = eo.to_mesh()
        try:
            co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
            mesh.vertices.foreach_get("co", co)
            m = np.array(eo.matrix_world)
            result.append(co.reshape((-1, 3)) @ m[:3, :3].T + m[:3, 3])
        finally:
            eo.to_mesh_clear()
    return np.concatenate(result)


def import_asset(path, fps):
    from io_scene_gltf2.blender.imp import scene as gltf_scene

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.render.fps_base = 1
    scene.frame_start = 0
    # Leave the runtime defaults untouched until we snapshot them. Blender 4.5
    # exposes this option via the importer animation hook, not the operator.
    dispatch = gltf_scene.import_user_extensions

    def disable_auto_play(hook, importer, *args):
        dispatch(hook, importer, *args)
        if hook == "gather_import_animations":
            args[1].restore_first_anim = False

    gltf_scene.import_user_extensions = disable_auto_play
    try:
        bpy.ops.import_scene.gltf(filepath=str(path), import_pack_images=True, disable_bone_shape=True)
    finally:
        gltf_scene.import_user_extensions = dispatch
    rig, = [o for o in scene.objects if o.type == "ARMATURE" and "hand.R" in o.pose.bones]
    rod, = [o for o in scene.objects if o.type == "ARMATURE" and "crank" in o.pose.bones]
    meshes = [o for o in scene.objects if o.type == "MESH"]
    owners = list(scene.objects)
    owners += [o.data.shape_keys for o in meshes if o.data.shape_keys]
    owners += list(bpy.data.materials)
    owners += [m.node_tree for m in bpy.data.materials if m.node_tree]
    return scene, rig, rod, meshes, [o for o in owners if o.animation_data]


def strip_curves(strip):
    return [fc for layer in strip.action.layers for s in layer.strips
            if (bag := s.channelbag(strip.action_slot)) for fc in bag.fcurves]


def runtime_defaults(owners):
    """Snapshot all animated RNA properties, including channels absent in another clip."""
    defaults = {}
    for owner in owners:
        paths = {curve.data_path for track in owner.animation_data.nla_tracks
                 for strip in track.strips for curve in strip_curves(strip)}
        defaults[owner] = {}
        for path in sorted(paths):
            parent, _, prop = path.rpartition(".")
            target = owner.path_resolve(parent) if parent else owner
            value = getattr(target, prop)
            try:
                value = tuple(value)
            except TypeError:
                pass
            defaults[owner][path] = value
    return defaults


def select_clip(defaults, rigs, clip, limits, fps):
    """Restore the exact strip action AND slot, never play the stashed NLA stack."""
    activated = {}
    for owner, values in defaults.items():
        ad = owner.animation_data
        ad.use_nla = False
        ad.action = None
        for path, value in values.items():
            parent, _, prop = path.rpartition(".")
            setattr(owner.path_resolve(parent) if parent else owner, prop, value)
        tracks = [t for t in ad.nla_tracks if t.name == clip]
        if not tracks:
            continue
        track, = tracks
        strip, = track.strips
        ad.action = strip.action
        ad.action_slot = strip.action_slot
        curves = strip_curves(strip)
        if not curves:
            raise RuntimeError(f"{clip}: empty slot {ad.action_slot.identifier} on {owner.name}")
        activated[owner] = (ad.action_slot.identifier, curves)
    for rig in rigs:
        if rig not in activated:
            raise RuntimeError(f"{clip}: missing synchronized track on {rig.name}")
        slot, curves = activated[rig]
        keys = [k.co.x for fc in curves for k in fc.keyframe_points]
        start, end = (x / fps for x in (min(keys), max(keys)))
        if start < limits[0] - 1e-4 or end > limits[1] + 1e-4:
            raise RuntimeError(f"{clip}: {rig.name} action span {start, end}; GLB {limits}")
        print(f"SLOT {clip} | {rig.name}: {slot}; {len(curves)} curves, {start:.6f}–{end:.6f}s", flush=True)


def set_time(scene, seconds):
    f = seconds * scene.render.fps
    scene.frame_set(floor(f), subframe=f - floor(f))


def crank_matrix(rod):
    return rod.matrix_world @ rod.pose.bones["crank"].matrix


def reel_poses(scene, rod, lo, hi):
    """Find first crossings of 25/50/75% of the measured crank rotation."""
    n = max(2, ceil((hi - lo) * 120) + 1)
    ts = np.linspace(lo, hi, n)
    angles, prev = [0.0], None
    for t in ts:
        set_time(scene, t)
        q = rod.pose.bones["crank"].matrix_basis.to_quaternion()
        if prev is not None:
            dq = prev.rotation_difference(q)
            dq.make_compatible(Q((1, 0, 0, 0)))
            angles.append(angles[-1] + dq.to_swing_twist("Y")[1])
        prev = q
    turn = angles[-1] * 180 / pi
    if abs(turn) < 270:
        print(f"WARNING Reel crank net twist {turn:.1f}°; using time quartiles", flush=True)
        return [float(t) for t in np.linspace(lo, hi, 5)], turn
    ratio = np.maximum.accumulate(np.array(angles) / angles[-1])
    return [float(t) for t in np.interp([0, .25, .50, .75, 1], ratio, ts)], turn


def stage(scene, samples):
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = samples
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 12
    scene.world = bpy.data.worlds.new("Preview | ambient")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get("Background").inputs[0].default_value = (.25, .35, .52, 1)
    scene.world.node_tree.nodes.get("Background").inputs[1].default_value = .55

    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -.018))
    floor_obj = bpy.context.object
    floor_obj.name = "Preview | slate floor"
    mat = bpy.data.materials.new(floor_obj.name)
    mat.use_nodes = True
    p = mat.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (.14, .185, .235, 1)
    p.inputs["Emission Color"].default_value = (.08, .11, .16, 1)
    p.inputs["Emission Strength"].default_value = .43
    p.inputs["Roughness"].default_value = .91
    floor_obj.data.materials.append(mat)

    def area(name, location, target, power, size, color):
        lamp = bpy.data.lights.new(f"Preview | {name}", "AREA")
        lamp.energy, lamp.size, lamp.color = power, size, color
        obj = bpy.data.objects.new(lamp.name, lamp)
        scene.collection.objects.link(obj)
        obj.location = location
        obj.rotation_euler = (V(target) - obj.location).to_track_quat("-Z", "Y").to_euler()

    area("key", (-3.5, -5, 7.5), (0, 0, 1.5), 1050, 6, (1, .92, .83))
    area("fill", (4.3, -4, 4.5), (0, 0, 2.0), 590, 7, (.77, .9, 1))
    area("rim", (0, 4.2, 6), (0, 0, 1.6), 770, 5, (.83, .93, 1))
    cam = bpy.data.objects.new("Preview | ortho", bpy.data.cameras.new("Preview | lens"))
    scene.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    scene.camera = cam
    return cam, floor_obj


def render_image(scene, camera, shot, frame, size, path):
    shot.place(camera, *frame)
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def run_blender(args):
    global bpy, V, Q, np
    import bpy
    from mathutils import Vector as V, Quaternion as Q
    import numpy as np

    limits = glb_clips(args.glb)
    if args.reference and limits:
        raise ValueError("--reference requires the static GLB")
    if not args.reference and set(limits) != set(CLIPS):
        raise ValueError(f"Expected exactly {CLIPS}; found {tuple(limits)}")
    destinations = [args.output / f for f in output_files()]
    if not args.reference and not args.replace and any(p.exists() for p in destinations):
        raise FileExistsError("Evidence exists; pass --replace to checkpoint it first")
    args.scratch.mkdir(parents=True, exist_ok=True)
    work = args.resume.resolve() if args.resume else Path(tempfile.mkdtemp(prefix="render-", dir=args.scratch))
    digest = sha256(args.glb.read_bytes()).hexdigest()
    settings = {"sha256": digest, "fps": args.fps, "samples": args.samples,
                "reference": args.reference, "pose_times": args.pose_times, "pose_labels": args.pose_labels,
                "wide": list(MAIN), "profile": list(PROFILE)}
    resume_settings = work / "render-settings.json"
    if args.resume and json.loads(resume_settings.read_text()) != settings:
        raise ValueError("Resume input or render settings differ; start a fresh render")
    resume_settings.write_text(json.dumps(settings, indent=2) + "\n")
    print(f"INPUT {args.glb.resolve()} sha256={digest}\nWORK {work}", flush=True)
    scene, rig, rod, meshes, owners = import_asset(args.glb.resolve(), args.fps)
    defaults = runtime_defaults(owners)
    camera, floor_obj = stage(scene, args.samples)
    wide, profile = Shot(MAIN), Shot(PROFILE)
    key_angles = {"wide": MAIN, "profile": PROFILE}
    clip_data = {}
    if args.reference:
        limits = {"Reference": (0, 0)}
    wide_bounds, profile_bounds = [], []
    for name, (lo, hi) in limits.items():
        turn = None
        if not args.reference:
            select_clip(defaults, (rig, rod), name, (lo, hi), args.fps)
        count = max(1, round((hi - lo) * args.fps))
        # Spread loop frames evenly so the seam has the same time step as
        # the rest; for one-shots sample at 24 Hz and include the exact end.
        if name == "Reel":
            frames = [lo + (hi - lo) * i / count for i in range(count)]
        else:
            frames = [lo + i / args.fps for i in range(ceil((hi - lo) * args.fps - 1e-8))] + [hi]
        if name == "Reel":
            poses, turn = reel_poses(scene, rod, lo, hi)
            labels = ("Seam start", "Quarter turn", "Half turn", "Three-quarter turn", "Seam end")
            if abs(turn) < 270:
                labels = ("Seam start", "25% time", "50% time", "75% time", "Seam end")
        else:
            beats = DEFAULT_BEATS.get(name, ((0, ""),))
            poses = [lo + (hi - lo) * u for u, _ in beats]
            labels = [label for _, label in beats]
        poses = args.pose_times.get(name, poses)
        labels = args.pose_labels.get(name, labels)
        if any(not lo - 1e-6 <= t <= hi + 1e-6 for t in poses):
            raise ValueError(f"{name}: pose times out of bounds ({lo:.4f}–{hi:.4f}s)")
        for t in sorted(set(frames + poses + [hi])):
            set_time(scene, t)
            points = mesh_points(meshes)
            wide_bounds.append(wide.bounds(points))
            profile_bounds.append(profile.bounds(points))
        clip_data[name] = {"limits": (lo, hi), "frames": frames, "poses": poses,
                           "pose_labels": labels, "crank_deg": turn}

    wm = wide.fit(wide_bounds, WIDE)
    ws = wide.fit(wide_bounds, SHEET)
    ps = profile.fit(profile_bounds, SHEET)
    fits = {"movie_wide": wm, "sheet_wide": ws, "sheet_profile": ps}
    for label, (_, span, margin) in fits.items():
        print(f"FIT {label} ortho {span:.3f}, min mesh padding {margin:.1f}px", flush=True)
    for name, data in clip_data.items():
        lo, hi = data["limits"]
        if not args.reference:
            select_clip(defaults, (rig, rod), name, (lo, hi), args.fps)
        show_reel = name in ("Reel", "Reference")
        if show_reel:
            set_time(scene, (lo + hi) / 2)
            face = (crank_matrix(rod).to_3x3() @ V((0, 1, 0))).normalized()
            face = (face + V((0, 0, .14))).normalized()
            # Keep both close angles fixed in world axes; follow only the axle position.
            oblique = face.copy()
            oblique.rotate(Q((0, 0, 1), -.83))
            oblique.z += .23
            detail, detail_alt = Shot(face), Shot(oblique)
            key_angles.update(dial=tuple(detail.direction), dial_alt=tuple(detail_alt.direction))

        def draw(t, filename, shot, framing, res):
            path = work / f"{name}-{filename}.png"
            if complete_png(path):
                return
            set_time(scene, t)
            render_image(scene, camera, shot, framing[:2], res, path)

        def close(t, filename, shot, res):
            path = work / f"{name}-{filename}.png"
            if complete_png(path):
                return
            set_time(scene, t)
            reel = crank_matrix(rod)
            grip = rod.matrix_world @ rod.pose.bones["grip"].head
            center = reel.translation.lerp(grip, .24)
            # The dial can face down. An axle-aligned camera then looks from
            # beneath the stage; omit the preview floor in detail renders only.
            floor_obj.hide_render = True
            try:
                render_image(scene, camera, shot, (center, 1.55), res, path)
            finally:
                floor_obj.hide_render = False

        for i, t in enumerate(data["poses"]):
            draw(t, f"pose-{i}-wide", wide, ws, SHEET)
            draw(t, f"pose-{i}-profile", profile, ps, SHEET)
            if show_reel:
                close(t, f"pose-{i}-dial", detail, SHEET)
                close(t, f"pose-{i}-alt", detail_alt, SHEET)
        for i, t in enumerate(data["frames"] if not args.reference else [0]):
            draw(t, f"movie-{i:04d}", wide, wm, WIDE)
            if show_reel:
                close(t, f"inset-{i:04d}", detail_alt, INSET)

    meta = {"sha256": digest, "glb": str(args.glb.resolve()), "fps": args.fps,
            "clips": clip_data, "views_from_subject": key_angles,
            "fit": {label: {"ortho_scale": span, "min_padding_px": margin}
                    for label, (_, span, margin) in fits.items()}}
    (work / "mapping.json").write_text(json.dumps(meta, indent=2) + "\n")
    subprocess.run(["python3", str(Path(__file__).resolve()), "--compose", str(work),
                    args.ffmpeg, "reference" if args.reference else "final"], check=True)
    if not args.reference:
        if sha256(args.glb.read_bytes()).hexdigest() != digest:
            raise RuntimeError("The input changed during rendering; evidence was not published")
        for rel, dest in zip(output_files(), destinations):
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                backup = work / "checkpoint" / rel
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, backup)
            with tempfile.NamedTemporaryFile(prefix=f".{dest.name}.", dir=dest.parent, delete=False) as tmp:
                temp_path = Path(tmp.name)
            try:
                shutil.copy2(work / rel, temp_path)
                temp_path.replace(dest)
            finally:
                temp_path.unlink(missing_ok=True)
    print(f"EVIDENCE {work}", flush=True)


def complete_png(path):
    # IEND is written last. Re-render missing or partially-written frames.
    if not path.exists() or path.stat().st_size < 12:
        return False
    with path.open("rb") as f:
        f.seek(-12, 2)
        return f.read() == b"\x00\x00\x00\x00IEND\xaeB`\x82"


def compose(work, ffmpeg, reference):
    from PIL import Image, ImageDraw, ImageFont

    meta = json.loads((work / "mapping.json").read_text())
    fps = meta["fps"]
    ink, panel, muted, ivory, mint = "#101e2b", "#1e3041", "#a9bbc9", "#f5efe0", "#9fddcc"
    notes = {
        "Cast": "Load back, release forward,\nthen let the tip settle.",
        "Reel": "Wind with the left hand.\nThe inset tracks the axle.",
        "Pull": "Brace, lift under bend,\nthen lower and recover.",
        "Reference": "Static equip reference.\nNo playback or pose claims.",
    }
    tags = {"Cast": "01 / ONE-SHOT", "Reel": "02 / LOOP × 3", "Pull": "03 / ONE-SHOT",
            "Reference": "STATIC / CALIBRATION"}
    fonts = {}

    def font(size, style):
        key = size, style
        if key not in fonts:
            face = {"regular": "DejaVuSans", "bold": "DejaVuSans-Bold", "mono": "DejaVuSansMono"}[style]
            fonts[key] = ImageFont.truetype(face + ".ttf", size)
        return fonts[key]

    def text(draw, pos, value, size, color=ivory, style="regular"):
        draw.multiline_text(pos, value, font=font(size, style), fill=color, spacing=7)

    def paste(canvas, xy, filename):
        with Image.open(work / filename) as source:
            canvas.paste(source, xy)

    def stamp(t):
        frame = t * fps
        f = str(round(frame)) if abs(frame - round(frame)) < .001 else f"{frame:.1f}"
        return f"{t:05.3f} s  /  f {f}"

    def video_frame(name, i, t, limits, repeat):
        im = Image.new("RGB", VIDEO, ink)
        d = ImageDraw.Draw(im)
        paste(im, (32, 73), f"{name}-movie-{i:04d}.png")
        d.rectangle((31, 72, 876, 649), outline="#587381")
        text(d, (32, 25), "GUNFISHING  /  ANGLER", 19, mint, "bold")
        text(d, (592, 29), "TIDEGLASS EQUIPMENT", 15, muted, "mono")
        d.rectangle((900, 73, 1247, 648), fill=panel)
        text(d, (918, 90), tags[name], 15, mint, "mono")
        text(d, (916, 116), name, 58 if name != "Reference" else 48, ivory, "bold")
        text(d, (918, 197), notes[name], 18, muted)
        if name in ("Reel", "Reference"):
            paste(im, (904, 280), f"{name}-inset-{i:04d}.png")
            text(d, (918, 253), "OBLIQUE CONTACT / AXLE TRACK", 13, mint, "mono")
        elif name in ("Cast", "Pull"):
            text(d, (918, 536), "FIXED CAMERA", 15, mint, "mono")
            text(d, (918, 568), "Tip and sole line in view.", 17, muted)
        text(d, (918, 607), stamp(t), 20, ivory, "mono")
        if name == "Reel":
            text(d, (1170, 612), f"LAP {repeat + 1}/{REPEATS}", 14, mint, "mono")
        lo, hi = limits
        frac = (t - lo) / (hi - lo) if hi > lo else 0
        d.rectangle((32, 666, 1247, 668), fill="#456372")
        d.rectangle((32, 666, 32 + round(1215 * frac), 668), fill=mint)
        text(d, (32, 680), f"EXPORTED GLB  /  {fps} FPS  /  FIXED FRONT THREE-QUARTER", 13, muted, "mono")
        text(d, (988, 680), f"SHA-256  {meta['sha256'][:16]}…", 13, muted, "mono")
        return im

    if reference:
        video_frame("Reference", 0, 0, (0, 0), 0).save(work / "reference-preview.png")
        return

    for name in CLIPS:
        poses = meta["clips"][name]["poses"]
        pose_labels = meta["clips"][name]["pose_labels"]
        rows = [("wide", "01 / FRONT THREE-QUARTER"), ("profile", "02 / CASTING-SIDE PROFILE")]
        if name == "Reel":
            rows += [("dial", "03 / WINDING SIDE · AXLE TRACK"), ("alt", "04 / OBLIQUE CONTACT · AXLE TRACK")]
        w, h = SHEET
        pad, gap, top, band, row_title = 24, 12, 116, 36, 24
        im = Image.new("RGB", (pad * 2 + (w + gap) * len(poses) - gap,
                               top + (h + band + gap + row_title) * len(rows) + 24), ink)
        d = ImageDraw.Draw(im)
        text(d, (pad, 18), f"{name} / Pose evidence", 41, ivory, "bold")
        turn = meta["clips"][name]["crank_deg"]
        suffix = f"   /   {abs(turn):.1f}° NET CRANK TWIST" if turn is not None else ""
        text(d, (pad, 77), f"ANGLER + TIDEGLASS   /   EXPORTED GLB   /   f = GLB SECONDS × {fps}{suffix}",
             17, muted, "mono")
        for row, (kind, label) in enumerate(rows):
            y = top + row * (h + band + gap + row_title)
            text(d, (pad, y), label, 13, mint, "mono")
            y += row_title
            for i, (t, event) in enumerate(zip(poses, pose_labels)):
                x = pad + i * (w + gap)
                d.rectangle((x, y, x + w - 1, y + band + h - 1), fill=panel)
                text(d, (x + 9, y + 10), stamp(t), 14, ivory, "mono")
                text(d, (x + 167, y + 10), event, 14, mint, "bold")
                paste(im, (x, y + band), f"{name}-pose-{i}-{kind}.png")
        text(d, (pad, im.height - 28), f"GLB SHA-256  {meta['sha256'][:16]}…", 12, muted, "mono")
        (work / "review").mkdir(exist_ok=True)
        im.save(work / f"review/{name.lower()}-poses.jpg", quality=94, subsampling=0)

    (work / "preview").mkdir(exist_ok=True)
    command = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{VIDEO[0]}x{VIDEO[1]}", "-framerate", str(fps), "-i", "-", "-an",
               "-c:v", "libx264", "-threads", "4", "-crf", "18", "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", str(work / "preview/fishing-actions.mp4")]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as enc:
        for name in CLIPS:
            data = meta["clips"][name]
            last = len(data["frames"]) - 1
            for repeat in range(REPEATS if name == "Reel" else 1):
                for i, t in enumerate(data["frames"]):
                    frame = video_frame(name, i, t, data["limits"], repeat).tobytes()
                    # Clearly separate one-shots, but never pause at the loop seam.
                    count = 1 if name == "Reel" else 1 + (fps // 3 if i in (0, last) else 0)
                    for _ in range(count):
                        enc.stdin.write(frame)
        enc.stdin.close()
        if enc.wait() != 0:
            raise RuntimeError("ffmpeg encode failed")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--compose":
        compose(Path(sys.argv[2]), sys.argv[3], sys.argv[4] == "reference")
    else:
        run_blender(options(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []))
