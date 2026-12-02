"""Pack evidence only after native-frame, hash, and decoded playback checks."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
MEDIA = A / "review/rough-cast-elbow-local/media"
V1 = A / "preview/rough-v1/cast.mp4"
V1_PIN = "08737600ee02c3fdfbe7db4fcd6db9bfa8b2d61180799a25909223f222613999"
JPEG = A.parents[2] / "concept art/minnow-rod/angler-minnow-cast-disjointed-arm-gameplay.jpg"
JPEG_PIN = "62e1ffaf23edc2cbdba7e69cc75e664c27e340f8bc2ea0659afd913e460a115d"
FRAMES = (36, 41, 42, 43, 48)
CAST = tuple(range(1, 62))
GAME = (704, 572)
ROLES = ("source", "candidate")
LABELS = ("Source: Pull sleeve pressure", "Candidate: Cast elbow local")
BG, FG = "#18202a", "#f1f4f8"
# Left/top inclusive, right/bottom exclusive, on the native gameplay frame.
CROP, CROP_SCALE = (269, 303, 470, 456), 3
ELBOW_BOX, ELBOW_SCALE = (303, 336, 389, 413), 5
HEADER = 32


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    with Image.open(path) as src:
        return src.convert("RGB")


def render(root, role, view, frame):
    return load(root / role / view / f"{frame:04d}.png")


def text(dst, xy, s, size=16, color=FG):
    ImageDraw.Draw(dst).text(xy, s, font=ImageFont.truetype("DejaVuSans.ttf", size), fill=color)


def pair(panels, frame, suffix="", font_size=16):
    w, h = panels[0].size
    out = Image.new("RGB", (2*w, h+HEADER), BG)
    for i, p in enumerate(panels):
        assert p.size == (w, h)
        text(out, (i*w+10, 6), f"{LABELS[i]}  |  f{frame:02d}{suffix}", font_size)
        out.paste(p, (i*w, HEADER))
    return out


def enlarge(im, box, scale):
    crop = im.crop(box)
    return crop.resize((crop.width*scale, crop.height*scale), Image.Resampling.NEAREST)


def alternate(root, view, title):
    # Scene f42 gets full-size panels; the same four comparison poses
    # are packed below at half-size so each sheet fits on one screen.
    primary = [render(root, role, view, 42) for role in ROLES]
    w, h = primary[0].size
    row = pair(primary, 42, f"  ·  {title}")
    out = Image.new("RGB", (2*w, row.height+2*(h//2+HEADER)), BG)
    out.paste(row, (0, 0))
    for idx, f in enumerate(g for g in FRAMES if g != 42):
        tiles = [render(root, role, view, f).resize((w//2, h//2), Image.Resampling.LANCZOS)
                 for role in ROLES]
        out.paste(pair(tiles, f, font_size=13), ((idx % 2)*w, row.height+(idx//2)*(h//2+HEADER)))
    return out


def right_elbow(root):
    data = json.loads((root / "right-elbow-projection.json").read_text())
    x0, y0, x1, y1 = ELBOW_BOX
    k = ELBOW_SCALE
    w, h = (x1-x0)*k, (y1-y0)*k
    masks = {}
    for role, parts in data.items():
        masks[role] = {}
        for name, tris in parts.items():
            mask = Image.new("1", (w, h))
            d = ImageDraw.Draw(mask)
            for tri in tris:
                d.polygon([(round((x-x0)*k), round((y-y0)*k)) for x, y in tri], fill=1)
            masks[role][name] = mask
    skin, sleeve = "Arm • bending loops", "Sleeve • folded cotton"
    paper, cloth, arm = "#263240", "#a9c9e2", "#f1cb8d"
    out = Image.new("RGB", (3*w, h+115), BG)
    text(out, (10, 7), "f42  |  Right elbow and sleeve only  ·  gameplay projection at 5×", 19)
    text(out, (10, 34), "Supplement: no body, glove, or rod in this diagram; judge the read in the unaltered gameplay panels.", 14)
    for i, role in enumerate(ROLES):
        p = Image.new("RGB", (w, h), paper)
        p.paste(arm, (0, 0, w, h), masks[role][skin])
        p.paste(cloth, (0, 0, w, h), masks[role][sleeve])
        out.paste(p, (i*w, 76))
        text(out, (i*w+10, 54), LABELS[i], 15)
        text(out, (i*w+10, 87+h), "Sleeve (blue) shown over bare arm (tan)", 14)
    a, b = [np.asarray(masks[r][skin]) | np.asarray(masks[r][sleeve]) for r in ROLES]
    p = Image.new("RGB", (w, h), paper)
    for mask, color in ((a & b, "#596779"), (a & ~b, "#ffad77"), (b & ~a, "#64e1d0")):
        p.paste(color, (0, 0, w, h), Image.fromarray(mask))
    out.paste(p, (2*w, 76))
    text(out, (2*w+10, 54), "Outer contour difference (union)", 15)
    text(out, (2*w+10, 87+h), "Source only (orange) · Candidate only (teal)", 14)
    return out


def encode(frames, size, destination):
    w, h = size
    stage = destination.with_suffix(".faststart")
    with subprocess.Popen([
        "gst-launch-1.0", "-q", "fdsrc", "fd=0", "!", "rawvideoparse", "format=rgb",
        f"width={w}", f"height={h}", "framerate=24/1", "!",
        "videoconvert", "!", "video/x-raw,format=I420", "!",
        "x264enc", "speed-preset=fast", "pass=qual", "quantizer=17", "key-int-max=24", "!",
        "video/x-h264,profile=high", "!", "mp4mux", "faststart=true", f"faststart-file={stage}",
        "!", "filesink", f"location={destination}",
    ], stdin=subprocess.PIPE) as proc:
        with proc.stdin:
            for idx, im in enumerate(frames, 1):
                assert im.size == size and im.mode == "RGB"
                proc.stdin.write(im.tobytes())
        assert proc.wait() == 0 and idx == len(CAST)
    stage.unlink(missing_ok=True)


def luma_error(a, b):
    diff = np.asarray(a.convert("L"), dtype=np.float32)-np.asarray(b.convert("L"), dtype=np.float32)
    return {"mae": float(np.abs(diff).mean()), "rmse": float(np.sqrt(np.square(diff).mean()))}


def inspect_decode(path, size, expected):
    info = subprocess.run(["gst-discoverer-1.0", str(path)], text=True, capture_output=True, check=True).stdout
    w, h = size
    assert all(s in info for s in ("Frame rate: 24/1", "H.264", f"Width: {w}", f"Height: {h}")), info
    dur = next(s.split("Duration:", 1)[1].strip() for s in info.splitlines() if "Duration:" in s)
    hh, mm, ss = map(float, dur.split(":"))
    sec = 3600*hh+60*mm+ss
    assert abs(sec-61/24) < 1e-6, info
    assert w % 4 == 0  # GStreamer packed RGB rows are 4-byte aligned.
    nbytes = 3*w*h
    errors = []
    with subprocess.Popen([
        "gst-launch-1.0", "-q", "filesrc", f"location={path}", "!", "qtdemux", "!",
        "h264parse", "!", "avdec_h264", "!", "videoconvert", "!", "video/x-raw,format=RGB",
        "!", "fdsink", "fd=1", "sync=false",
    ], stdout=subprocess.PIPE) as proc:
        while raw := proc.stdout.read(nbytes):
            assert len(raw) == nbytes, len(raw)
            f = len(errors)+1
            assert f <= len(CAST), f
            errors.append({"scene_frame": f, **luma_error(Image.frombytes("RGB", size, raw), expected(f))})
        assert proc.wait() == 0 and len(errors) == len(CAST), len(errors)
    return {"sha256": sha(path), "size_px": size, "fps": 24, "decoded_frame_count": len(errors),
            "scene_frames_inclusive": [1, 61], "duration_s": sec, "decoder": "GStreamer avdec_h264",
            "f42_luma_error_vs_native_rgb": errors[41],
            "worst_luma_error_vs_native_rgb": max(errors, key=lambda e: e["rmse"])}


def main(root):
    stage = root.parent / "packet"
    stage.mkdir(exist_ok=False)
    manifest = json.loads((root / "render.json").read_text())
    for role, record in manifest["source_files"].items():
        assert record["sha256_before_render"] == record["sha256_after_render"] == sha(
            A / record["asset_relative_path"]), role
    assert sha(JPEG) == JPEG_PIN and sha(V1) == V1_PIN
    for role in ROLES:
        for view, info in manifest["camera_and_frame_matches"].items():
            paths = list((root / role / view).glob("*.png"))
            assert sorted(p.name for p in paths) == [f"{f:04d}.png" for f in info["scene_frames"]]
            for p in paths:
                with Image.open(p) as im:
                    assert im.size == tuple(info["native_px"])
    game = lambda f: [render(root, role, "game", f) for role in ROLES]
    paired = lambda f: pair(game(f), f, "  ·  original gameplay")
    candidate = lambda f: render(root, "candidate", "game", f)

    stills = {}

    def png(name, im):
        path = stage / name
        im.save(path, optimize=True)
        assert load(path).tobytes() == im.tobytes()
        stills[name] = {"size_px": im.size, "sha256": sha(path)}

    png("gameplay-f42-native.png", paired(42))
    for f in FRAMES:
        panels = [enlarge(im, CROP, CROP_SCALE) for im in game(f)]
        png(f"gameplay-f{f}-crop.png", pair(panels, f, "  ·  gameplay crop 3×"))
    png("reverse-detail.png", alternate(root, "reverse", "reverse view"))
    png("throwing-side-detail.png", alternate(root, "right", "throwing side"))
    png("f42-right-elbow-silhouette-supplement.png", right_elbow(root))

    clips = {}
    for name, size, compose in (("cast-matched-1x.mp4", (2*GAME[0], GAME[1]+HEADER), paired),
                                ("cast-candidate-1x.mp4", GAME, candidate)):
        dst = stage / name
        encode((compose(f) for f in CAST), size, dst)
        clips[name] = inspect_decode(dst, size, compose)
    original = inspect_decode(V1, GAME, lambda f: render(root, "source", "game", f))
    identical = []
    for f in CAST:
        source_im, candidate_im = game(f)
        if source_im.tobytes() == candidate_im.tobytes():
            identical.append(f)
    for role, record in manifest["source_files"].items():
        record["sha256_after_pack"] = sha(A / record["asset_relative_path"])
        assert record["sha256_before_render"] == record["sha256_after_pack"], role
    manifest.update({
        "panel_order": LABELS,
        "speed": "1×; one scene frame per video frame at 24 fps",
        "gameplay_crop_native_px_ltrb": CROP, "gameplay_crop_scale_nearest": CROP_SCALE,
        "right_elbow_supplement_native_px_ltrb": ELBOW_BOX,
        "right_elbow_supplement_scale": ELBOW_SCALE,
        "screenshot_registration": {
            "asset_relative_diagnosis": "review/cast-arm-diagnosis/README.md",
            "jpeg_sha256": JPEG_PIN, "scene_frame": 42, "decode_index_zero_based": 41,
            "published_rough_v1_framing_check_vs_pressure_source_rerender": original,
        },
        "identical_source_candidate_gameplay_rgb_scene_frames": identical,
        "clips": clips,
        "stills": stills,
        "scope": "Neutral image and playback evidence only. Not a pose, geometry, clearance, or export audit. "
                 "The supplement isolates projected silhouette only and does not model scene occlusion or depth.",
    })
    (stage / "playback.json").write_text(json.dumps(manifest, indent=2) + "\n")
    MEDIA.mkdir(parents=True, exist_ok=True)
    for name in (*stills, *clips, "playback.json"):
        shutil.move(stage / name, (MEDIA if name in stills else HERE) / name)
    print(f"Verified {len(stills)} stills and clips: {[(k, v['decoded_frame_count']) for k, v in clips.items()]}")
    print(f"Original framing f42 (rough-v1 decode vs pressure-source render): {original['f42_luma_error_vs_native_rgb']}")
    print(f"Bitwise identical native gameplay frames: {identical}")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
