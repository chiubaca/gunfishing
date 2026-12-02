"""Pack matched Pull clearance media from the original review render clocks."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
REVIEW = Path(__file__).resolve().parent
ASSET = REVIEW.parents[2]
PREVIEW = ASSET/"preview/rough-pull-v3b/media"
sys.path.insert(0, str(ASSET/"source/rough-pull-v2"))
sys.path.insert(0, str(ASSET/"review/rough-pull-v3/v3a-media"))
from pack_pull import encode
from pack_media import phase  # Original v3a review beat labels.

SOURCES = {
    "v3a": ("source/rough-pull-v3/angler-minnow-rough-pull-v3a.blend",
            "724b70640a21275171c34dcc7a9db4cd6ac2c82baa838ba6d7a39774bff7a472"),
    "v3b": ("source/rough-pull-v3b/angler-minnow-rough-pull-v3b.blend",
            "205c0a8fc8c58c5acbf12444f1848feab749aaf071a273b108c45cbbcd3bb1ad"),
}
PANELS = (("old", "Approved hand shape v3a"), ("new", "Clearance revision v3b"))
FIRST, LAST = 245, 303
BG, WHITE, MUTED = "#18202a", "#ffffff", "#c0cfdb"
SECTIONS = (
    ("Elbow / cuff", "Widened rod-space dorsal", "elbow-wide", (262, 275, 280, 283)),
    ("Bail", "Original rod-space dorsal", "dorsal", (254.5, 255, 262, 287)),
    ("Release", "Original rod-space underside", "underside", (287, 288, 288.5, 289)),
)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def font(size, bold=False):
    return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", size)


def frame(root, version, view, f):
    name = f"{f:05.1f}.png" if f % 1 else f"{int(f)-FIRST:04d}.png"
    extra = view == "elbow-wide" or (view == "underside" and f in (288, 288.5))
    base = root/(f"context-{version}" if extra else version)
    with Image.open(base/view/name) as image:
        return image.convert("RGB")


def clip(root, view, size):
    seq = root/f"v3b-match-{view}"
    seq.mkdir(exist_ok=True)
    w, h = size
    header = 54
    name = f"pull-v3b-matched-{view}.mp4"
    title, clock = font(26, True), font(19)
    for f in range(FIRST, LAST+1):
        image = Image.new("RGB", (2*w, h+header), BG)
        draw = ImageDraw.Draw(image)
        for j, (version, label) in enumerate(PANELS):
            x = j*w
            plate = frame(root, version, view, f)
            assert plate.size == size, (version, view, f, plate.size)
            image.paste(plate, (x, header))
            draw.text((x+14, header//2), label, font=title, fill=WHITE, anchor="lm")
            draw.text((x+w-15, header//2), f"f{f}  |  {phase(f)}",
                      font=clock, fill=MUTED, anchor="rm")
        draw.line((w, 0, w, header-1), fill=MUTED)
        image.save(seq/f"{f-FIRST:04d}.png", compress_level=3)
    return name, dict(encode(seq, PREVIEW/name), view=view, dimensions_px=[w*2, h+header])


def phase_strip(root):
    name = "matched-clearance-phases.png"
    w, h, gap, left = 376, 282, 8, 168
    section_h = 66+2*(h+gap)
    image = Image.new("RGB", (left+4*(w+gap), 54+len(SECTIONS)*section_h), BG)
    draw = ImageDraw.Draw(image)
    draw.text((14, 10), "Pull clearance | Full-scene matched phases", font=font(27, True), fill=WHITE)
    for index, (title, view_note, view, frames) in enumerate(SECTIONS):
        top = 54 + index*section_h
        draw.text((14, top), f"{title}  |  {view_note}", font=font(22, True), fill=WHITE)
        for j, (version, label) in enumerate(PANELS):
            y = top+60+j*(h+gap)
            short, suffix = label.rsplit(" ", 1)
            head, tail = short.split(" ", 1)
            draw.multiline_text((14, y+12), f"{head}\n{tail}\n{suffix}",
                                font=font(18, True), fill=WHITE, spacing=3)
            for i, f in enumerate(frames):
                x = left+i*(w+gap)
                if j == 0:
                    draw.text((x, y-25), f"f{f:g}  |  {phase(f)}", font=font(18), fill=MUTED)
                plate = frame(root, version, view, f)
                plate.thumbnail((w, h), Image.Resampling.LANCZOS)
                image.paste(plate, (x+(w-plate.width)//2, y+(h-plate.height)//2))
    image.save(REVIEW/name, optimize=True)
    return name, {
        "sha256": sha(REVIEW/name),
        "sections": [{"subject": title, "view": view, "scene_frames": frames}
                     for title, _, view, frames in SECTIONS],
    }


def check_sources():
    for relative, digest in SOURCES.values():
        assert sha(ASSET/relative) == digest, f"Source hash mismatch: {relative}"


def main(root):
    check_sources()
    PREVIEW.mkdir(parents=True, exist_ok=True)
    sheets = dict([phase_strip(root)])
    clips = dict(clip(root, view, size) for view, size in (
        ("gameplay", (704, 572)), ("palmar-close", (704, 618))))
    check_sources()
    (PREVIEW/"playback.json").write_text(json.dumps({
        "sources": {version: {"asset_path": path, "sha256": digest}
                    for version, (path, digest) in SOURCES.items()},
        "panels_left_to_right": [label for _, label in PANELS],
        "encoding": "H.264/MP4 yuv420p, 24 fps, no audio",
        "speed": 1,
        "clips": clips,
        "sheets": sheets,
    }, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", type=Path)
    main(parser.parse_args().frames.resolve())
