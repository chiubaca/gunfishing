"""Decode all 61 Cast frames and register the original screenshot, without source edits.

Run from any cwd with Python (NumPy/SciPy/Pillow), passing a private scratch dir.
Pixel boxes are half-open; reported shifts are in screenshot-content pixels.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
from scipy.optimize import least_squares

OUT = Path(__file__).resolve().parent
ASSET = OUT.parents[1]
ROOT = OUT.parents[4]
JPG = ROOT / "concept art/minnow-rod/angler-minnow-cast-disjointed-arm-gameplay.jpg"
PREVIEW = ASSET / "preview/rough-v1"
MOV = PREVIEW / "cast.mp4"
ROI = (280, 270, 725, 699)
ARM = (391, 432, 551, 552)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(scratch):
    scratch.mkdir(exist_ok=True, parents=True)
    meta = json.loads((PREVIEW / "playback.json").read_text())["clips"][MOV.name]
    assert sha(MOV) == meta["sha256"]
    assert sha(JPG) == "62e1ffaf23edc2cbdba7e69cc75e664c27e340f8bc2ea0659afd913e460a115d"
    assert not list(scratch.glob("decoded-*.png")), "Use fresh scratch for the decode"
    subprocess.run([
        "gst-launch-1.0", "-q", "filesrc", f"location={MOV}", "!", "qtdemux",
        "!", "h264parse", "!", "avdec_h264", "!", "videoconvert", "!",
        "video/x-raw,format=RGB", "!", "pngenc", "!", "multifilesink",
        f"location={scratch}/decoded-%02d.png",
    ], check=True)
    files = sorted(scratch.glob("decoded-*.png"))
    assert len(files) == meta["frame_count"] == 61
    jpg = Image.open(JPG).convert("RGB")
    luma = np.asarray(jpg.convert("L"), dtype=float)
    # The video reaches the screenshot's first and last rows; vertical
    # letterbox edges are robust to slight JPEG ringing in the black bars.
    cols = np.flatnonzero(np.median(luma, axis=0) > 64)
    x0, x1 = int(cols[0]), int(cols[-1]) + 1
    target = luma[:, x0:x1]
    frames = [np.asarray(Image.open(p).convert("L"), dtype=float) for p in files]
    h, w = target.shape
    vh, vw = frames[0].shape
    cy, cx = h / 2, w / 2
    sy, sx = h / vh, w / vw
    fit_y, fit_x = np.mgrid[ROI[1]:ROI[3]:3, ROI[0]:ROI[2]:3]
    fit_target = target[fit_y, fit_x]

    def sample(source, p, yy, xx):
        dx, dy, dsx, dsy = p
        ys = (yy + .5 - cy - dy) / (sy * (1 + dsy)) + vh / 2 - .5
        xs = (xx + .5 - cx - dx) / (sx * (1 + dsx)) + vw / 2 - .5
        return map_coordinates(source, (ys, xs), order=1, mode="nearest")

    def stats(source, p, region):
        left, top, right, bottom = region
        yy, xx = np.mgrid[top:bottom, left:right]
        err = sample(source, p, yy, xx) - target[yy, xx]
        return {"mae_luma_8bit": float(np.abs(err).mean()), "rmse_luma_8bit": float(np.sqrt(np.square(err).mean()))}

    results = []
    for f, source in enumerate(frames, start=1):
        fit = least_squares(
            lambda p: (sample(source, p, fit_y, fit_x) - fit_target).ravel(),
            [0, 0, 0, 0], bounds=([-8, -8, -.025, -.025], [8, 8, .025, .025]),
            x_scale=[1, 1, .01, .01], max_nfev=35,
        )
        results.append({"scene_frame": f, "decode_index": f - 1, "pts_s": (f - 1) / 24,
                        "fit_dx_dy_dsx_dsy": fit.x.tolist(),
                        "per_frame_fit_body": stats(source, fit.x, ROI)})
    key = lambda r: r["per_frame_fit_body"]["rmse_luma_8bit"]
    ranked = sorted(results, key=key)
    best = ranked[0]
    bf = best["scene_frame"]
    p = best["fit_dx_dy_dsx_dsy"]
    for row, source in zip(results, frames):
        row["locked_body"] = stats(source, p, ROI)
        row["locked_arm"] = stats(source, p, ARM)
        row["locked_full"] = stats(source, p, (0, 0, w, h))
        row["borders_only_body"] = stats(source, [0, 0, 0, 0], ROI)
    assert min(results, key=lambda r: r["locked_arm"]["rmse_luma_8bit"]) == best
    assert min(results, key=lambda r: r["borders_only_body"]["rmse_luma_8bit"]) == best
    data = {
        "screenshot_sha256": sha(JPG), "video_sha256": sha(MOV),
        "screenshot_size": jpg.size, "screenshot_content_box": [x0, 0, x1, h],
        "decoded_size": [vw, vh], "decoded_frame_count": len(frames),
        "body_roi_content_pixels": ROI, "arm_roi_content_pixels": ARM,
        "image_sampling": "bilinear, pixel-center, no intensity normalization; fit dx,dy,scale-x,scale-y within +/-8 px, +/-2.5%",
        "best_scene_frame": bf,
        "top_8_scene_frames_per_frame_fit_body_rmse": [r["scene_frame"] for r in ranked[:8]],
        "all_frames": results,
    }
    (OUT / "registration.json").write_text(json.dumps(data, indent=2) + "\n")
    # Stable, untouched decoded full gameplay frame, and full registered
    # RGB (no labels/pixel recolouring inside the video image).
    img = Image.open(files[bf - 1]).convert("RGB")
    img.save(OUT / f"gameplay-f{bf:02d}-original.png")
    yy, xx = np.mgrid[0:h, 0:w]
    rgb = np.asarray(img, dtype=float)
    aligned = np.stack([sample(rgb[:, :, i], p, yy, xx) for i in range(3)], axis=-1)
    Image.fromarray(np.rint(aligned).astype(np.uint8)).save(scratch / "aligned.png")
    print(json.dumps(ranked[:5], indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
