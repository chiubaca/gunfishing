"""Pack the Pull v3a media with the existing matched-sheet and playback helpers."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
REVIEW = Path(__file__).resolve().parent
ASSET = REVIEW.parents[2]
PREVIEW = ASSET/"preview/rough-pull-v3/v3a-media"
sys.path.insert(0, str(ASSET/"source/rough-pull-wrap-study"))
import pack_wrap as pack

CANDIDATE_SHA = "724b70640a21275171c34dcc7a9db4cd6ac2c82baa838ba6d7a39774bff7a472"
SHEETS = (
    ("matched-gameplay-phases.png", "Full gameplay framing", "gameplay",
     (245, 248, 252, 254, 255, 261, 262, 275, 287, 289, 294, 300, 303), 5, (310, 252)),
    ("matched-dorsal-phases.png", "Rod-space dorsal", "dorsal",
     (245, 248, 252, 253.5, 254.5, 255, 262, 275, 287, 288.5, 289, 294, 300, 303), 5, (309, 237)),
    ("matched-underside-phases.png", "Rod-space underside", "underside",
     (252, 254, 255, 262, 275, 287, 289, 291), 4, (336, 258)),
    ("matched-gameplay-details.png", "Gameplay-camera crops", "gameplay-detail",
     (245, 250, 252, 253, 254, 255, 262, 275, 287, 289, 291, 294, 303), 5, (309, 235)),
    ("matched-palmar-close-phases.png", "Palmar close-up | left glove and gear isolated",
     "palmar-close", (252, 254.5, 255, 262, 275, 287, 288.5, 289), 4, (340, 298)),
    ("matched-knob-return.png", "Dorsal | one return to the parked knob", "dorsal",
     (294, 296, 298, 299, 300, 301, 302, 303), 4, (336, 258)),
)


def phase(f):
    if f == 245:
        return "ready"
    if f <= 250:
        return "knob departure"
    if f < 253.3:
        return "open reach"
    if f < 255:
        return "wrap closes"
    if f <= 262:
        return "sharp lift"
    if f <= 287:
        return "loaded hold"
    if f < 291:
        return "release"
    if f < pack.LAST:
        return "knob return"
    return "recovered"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clip(root, view, subtitle):
    out = root/f"v3a-match-{view}"
    out.mkdir(exist_ok=True)
    w, h = pack.frame(root, "new", view, pack.FIRST).size
    for f in range(pack.FIRST, pack.LAST+1):
        image = Image.new("RGB", (w*2, h+38), "#202020")
        draw = ImageDraw.Draw(image)
        for j, version in enumerate(pack.VERS):
            x = j*w
            frame = pack.frame(root, version, view, f)
            assert frame.size == (w, h)
            image.paste(frame, (x, 38))
            draw.text((x+12, 8), f"{pack.LABEL[version]}   |   f{f}   |   {phase(f)}{subtitle}",
                      font=pack.font(18), fill="white")
        image.save(out/f"{f-pack.FIRST:04}.png")
    name = f"pull-v3a-matched-{view}.mp4"
    return name, pack.encode(out, PREVIEW/name)


def main(root):
    frozen = ASSET/"source/rough-pull-v2/angler-minnow-rough-pull-v2.blend"
    candidate = ASSET/"source/rough-pull-v3/angler-minnow-rough-pull-v3a.blend"
    assert sha(frozen) == pack.BASE_SHA and sha(candidate) == CANDIDATE_SHA
    pack.REVIEW = REVIEW
    pack.LABEL = {"old": "Frozen v2", "new": "Pull v3a"}
    pack.phase = phase
    PREVIEW.mkdir(parents=True, exist_ok=True)
    sheets = {}
    for filename, title, view, frames, cols, size in SHEETS:
        pack.sheet(root, filename, f"Pull v3a vs Frozen v2 | {title}", view, frames, cols, size)
        sheets[filename] = {"view": view, "scene_frames": frames, "sha256": sha(REVIEW/filename)}
    clips = dict(clip(root, view, subtitle) for view, subtitle in (
        ("gameplay", ""), ("dorsal", ""), ("palmar-close", "   |   Isolated left glove + gear")))
    (PREVIEW/"playback.json").write_text(json.dumps({
        "candidate_sha256": CANDIDATE_SHA,
        "frozen_comparison_sha256": pack.BASE_SHA,
        "encoding": "H.264/MP4 yuv420p, 24 fps, no audio",
        "clips": clips,
        "sheets": sheets,
    }, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", type=Path)
    main(parser.parse_args().frames.resolve())
