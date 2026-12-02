"""Pack and verify this isolation packet; the prior packer's entry point is not run."""
import importlib.util
import json
from pathlib import Path
import shutil
import sys

import numpy as np
from PIL import Image

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
A = HERE.parents[1]
MEDIA = A / "review/rough-cast-elbow-isolation/media"
JPEG = A.parents[2] / "concept art/minnow-rod/angler-minnow-cast-disjointed-arm-gameplay.jpg"
JPEG_PIN = "62e1ffaf23edc2cbdba7e69cc75e664c27e340f8bc2ea0659afd913e460a115d"
CAST = tuple(range(1, 62))
FRAMES = (36, 41, 42, 43, 48, 50, 52)
ROLES = ("stock", "skin", "sleeve", "both")
LABELS = dict(zip(ROLES, ("Stock R elbow + sleeve", "Skin only — test candidate",
                         "Sleeve only — diagnostic", "Both — prior diagnostic")))
COLORS = {"stock": "#f1f4f8", "skin": "#8de5d0", "sleeve": "#d3dbe6", "both": "#d3dbe6"}
BG = "#18202a"
HEADER = 32
GUTTER = 8
GAME = (704, 572)
# Prior review's gameplay crop; retain exactly the same native game pixels.
CROP = (269, 303, 470, 456)
ELBOW = (303, 336, 389, 413)

spec = importlib.util.spec_from_file_location("previous_pack_helpers", HERE.parent / "rough-cast-elbow-local/pack.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


def render(root, role, view, frame):
    return helper.load(root / role / view / f"{frame:04d}.png")


def panel(out, im, xy, role, label):
    x, y = xy
    helper.text(out, (x+9, y+6), label, 16, COLORS[role])
    out.paste(im, (x, y+HEADER))


def four(root, view, desc, zoom=False):
    imgs = [render(root, role, view, 42) for role in ROLES]
    if zoom:
        imgs = [helper.enlarge(im, CROP, 3) for im in imgs]
    w, h = imgs[0].size
    dh = h + HEADER
    out = Image.new("RGB", (2*w+GUTTER, 2*dh+GUTTER), BG)
    for i, (im, role) in enumerate(zip(imgs, ROLES)):
        assert im.size == (w, h)
        panel(out, im, ((i % 2)*(w+GUTTER), (i//2)*(dh+GUTTER)),
              role, f"{LABELS[role]}   |   f42 · {desc}")
    return out


def sequence(root):
    w, h = 2*(CROP[2]-CROP[0]), 2*(CROP[3]-CROP[1])
    block = 2*(HEADER+h)+GUTTER
    out = Image.new("RGB", (4*w+3*GUTTER, HEADER+2*block+GUTTER), BG)
    helper.text(out, (9, 6), "Cast follow-through   |   fixed gameplay crop at 2×   |   Stock above / Skin only below",
                17)
    for i, f in enumerate(FRAMES):
        x, y = (i % 4)*(w+GUTTER), HEADER+(i//4)*(block+GUTTER)
        for j, role in enumerate(ROLES[:2]):
            crop = helper.enlarge(render(root, role, "game", f), CROP, 2)
            label = "Stock R" if role == "stock" else "Skin only — test candidate"
            panel(out, crop, (x, y+j*(h+HEADER+GUTTER)), role, f"f{f:02d}   |   {label}")
    return out


def paired(root, f):
    out = Image.new("RGB", (2*GAME[0], GAME[1]+HEADER), BG)
    for i, role in enumerate(ROLES[:2]):
        panel(out, render(root, role, "game", f), (i*GAME[0], 0), role,
              f"{LABELS[role]}   |   f{f:02d} · gameplay · 1×")
    return out


def clear_mux_dates(path):
    """Remove wall-clock metadata from this small, single-track faststart MP4."""
    data = bytearray(path.read_bytes())
    cleared = []

    def walk(start, end):
        while start < end:
            size = int.from_bytes(data[start:start+4], "big")
            kind = bytes(data[start+4:start+8])
            assert 8 <= size <= end-start, (kind, size)
            payload, stop = start+8, start+size
            if kind in (b"moov", b"trak", b"mdia"):
                walk(payload, stop)
            elif kind in (b"mvhd", b"tkhd", b"mdhd"):
                assert data[payload] in (0, 1), kind
                length = 8 if data[payload] == 0 else 16  # creation + modification
                assert payload+4+length <= stop, kind
                data[payload+4:payload+4+length] = bytes(length)
                cleared.append(kind)
            start = stop

    walk(0, len(data))
    assert sorted(cleared) == [b"mdhd", b"mvhd", b"tkhd"], cleared
    path.write_bytes(data)


def rgb_delta(a, b):
    d = np.max(np.abs(a.astype(np.int16) - b.astype(np.int16)), axis=2)
    y, x = np.nonzero(d >= 4)
    return {
        "pixels_with_any_change": int(np.count_nonzero(d)),
        "pixels_with_max_channel_change_ge_4": len(x),
        "max_8bit_channel_change": int(d.max()),
        "native_box_ltrb_for_ge_4": None if not len(x) else
        [int(x.min()), int(y.min()), int(x.max()+1), int(y.max()+1)],
    }


def compare_f42(root, diagnostic):
    order = diagnostic["owner_index"]
    rgb = {r: np.asarray(render(root, r, "game", 42)) for r in ROLES}
    owners = {r: np.load(root / r / "game" / "matched-owner.npy", allow_pickle=False) for r in ROLES}
    result = {}
    x0, y0, x1, y1 = ELBOW
    for before, after in (("stock", "skin"), ("stock", "sleeve"), ("stock", "both"), ("sleeve", "both")):
        a, b = owners[before], owners[after]
        changes = {}
        for name in ("arm_R", "sleeve_R"):
            m, n = a == order.index(name), b == order.index(name)
            changes[name] = {"lost": int(np.count_nonzero(m & ~n)), "gained": int(np.count_nonzero(n & ~m))}
        result[f"{before}_to_{after}"] = {
            "native_gameplay_rgb_full": rgb_delta(rgb[before], rgb[after]),
            "native_gameplay_rgb_elbow_roi": rgb_delta(rgb[before][y0:y1, x0:x1], rgb[after][y0:y1, x0:x1]),
            "diagnostic_owner_pixel_changes": changes,
        }
        local = result[f"{before}_to_{after}"]["native_gameplay_rgb_elbow_roi"]
        if box := local["native_box_ltrb_for_ge_4"]:
            local["native_box_ltrb_for_ge_4"] = [box[0]+x0, box[1]+y0, box[2]+x0, box[3]+y0]
    return result


def main(root):
    stage = root.parent / "packet"
    stage.mkdir(exist_ok=False)
    manifest = json.loads((root / "render.json").read_text())
    for record in manifest["source_files"].values():
        assert record["sha256_before_render"] == record["sha256_after_render"] == helper.sha(
            A / record["asset_relative_path"])
    registration = A / "review/cast-arm-diagnosis/registration.json"
    assert helper.sha(JPEG) == JPEG_PIN
    assert json.loads(registration.read_text())["best_scene_frame"] == 42
    assert manifest["cast_clock"]["scene_fps"] == 24
    for role in ROLES:
        for view, frames in manifest["rendered_scene_frames"][role].items():
            expected = CAST if view == "game" and role in ROLES[:2] else (42,)
            assert tuple(frames) == expected
            paths = sorted((root / role / view).glob("*.png"))
            assert [p.name for p in paths] == [f"{f:04d}.png" for f in expected]
            for path in paths:
                with Image.open(path) as im:
                    assert im.size == tuple(manifest["cameras_matched"][view]["native_px"])

    stills = {}
    for name, im in (
        ("gameplay-f42-native-2x2.png", four(root, "game", "native gameplay")),
        ("gameplay-f42-crop-2x2.png", four(root, "game", "gameplay crop 3×", zoom=True)),
        ("gameplay-follow-through-strip.png", sequence(root)),
        ("throwing-side-f42-detail-2x2.png", four(root, "right", "throwing side")),
    ):
        path = stage / name
        im.save(path, optimize=True)
        assert helper.load(path).tobytes() == im.tobytes()
        stills[name] = {"size_px": im.size, "sha256": helper.sha(path)}

    clip = "cast-stock-vs-skin-1x.mp4"
    size = (2*GAME[0], GAME[1]+HEADER)
    dst = stage / clip
    helper.encode((paired(root, f) for f in CAST), size, dst)
    clear_mux_dates(dst)
    playback = helper.inspect_decode(dst, size, lambda f: paired(root, f))
    assert playback["worst_luma_error_vs_native_rgb"]["rmse"] < 4, playback
    identical = [f for f in CAST if render(root, "stock", "game", f).tobytes()
                 == render(root, "skin", "game", f).tobytes()]
    assert set(range(1, 33)) | set(range(52, 62)) <= set(identical)
    for record in manifest["source_files"].values():
        record["sha256_after_pack"] = helper.sha(A / record["asset_relative_path"])
        assert record["sha256_before_render"] == record["sha256_after_pack"]
    assert helper.sha(JPEG) == JPEG_PIN
    manifest.update({
        "candidate": "skin",
        "labels_2x2_reading_order": [LABELS[r] for r in ROLES],
        "speed": "1×; one scene frame per video frame at 24 fps",
        "gameplay_crop_native_ltrb": CROP,
        "gameplay_crop_scale_nearest": 3,
        "follow_through_scene_frames": FRAMES,
        "follow_through_crop_scale_nearest": 2,
        "right_elbow_roi_native_ltrb": ELBOW,
        "native_f42_deltas_and_diagnostic_ownership": compare_f42(root, manifest["diagnostic_pixel_ownership_f42"]),
        "reference_jpeg": {"sha256": JPEG_PIN, "scene_frame": 42, "decode_index_zero_based": 41,
                           "prior_registration": "review/cast-arm-diagnosis/registration.json",
                           "scope": "Frame identification only; not a comparator with retained L motion."},
        "identical_stock_skin_gameplay_rgb_scene_frames": identical,
        "clips": {clip: playback},
        "mp4_metadata": "Movie, track, and media creation/modification dates zeroed before decode check.",
        "stills": stills,
        "scope": "Neutral render evidence only. RGB difference includes shading; "
                 "diagnostic pixel ownership does not measure perceived contour improvement or clearance.",
    })
    (stage / "playback.json").write_text(json.dumps(manifest, indent=2) + "\n")
    MEDIA.mkdir(parents=True, exist_ok=True)
    for name in (*stills, clip, "playback.json"):
        shutil.move(stage / name, (MEDIA if name in stills else HERE) / name)
    print(f"Verified {len(stills)} stills and {clip}: {playback['decoded_frame_count']} decoded frames "
          f"at {playback['fps']} fps; {playback['duration_s']:.9f} s")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
