"""Build and decode-check the matched shoulder study review media."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
REVIEW = Path(__file__).resolve().parent
ASSET = REVIEW.parents[2]
PREVIEW = ASSET/"preview/rough-pull-v3c/media"
sys.path.insert(0, str(ASSET/"review/rough-pull-v3b/media"))
from pack_comparison import font, phase, sha

SOURCES = {
    "old": ("source/rough-pull-v3/angler-minnow-rough-pull-v3a.blend",
            "724b70640a21275171c34dcc7a9db4cd6ac2c82baa838ba6d7a39774bff7a472"),
    "new": ("source/rough-pull-v3c/angler-minnow-rough-pull-v3c-study.blend",
            "49258f789a2c78b0bbd63a7462225057d08adccfbe5b66730c57c3da234f09fa"),
}
LABELS = {"old": "v3a | Approved grip", "new": "v3c | Shoulder study"}
FIRST, LAST = 245, 303
BG, WHITE, MUTED = "#18202a", "#ffffff", "#c0cfdb"
CLIPS = {
    "gameplay": ((704, 572), "Original gameplay camera | full frame"),
    "palmar-close": ((704, 618), "Original palmar camera | left glove + rod/reel/line only"),
}


def check_sources():
    for relative, digest in SOURCES.values():
        if sha(ASSET/relative) != digest:
            raise SystemExit(f"Source SHA-256 mismatch: {relative}")


def frame(root, version, view, f):
    with Image.open(root/version/view/f"{f-FIRST:04d}.png") as im:
        return im.convert("RGB")


def normalize_mux_dates(path):
    """Erase wall-clock creation/modification fields, preserving atom sizes."""
    data = bytearray(path.read_bytes())
    found = []

    def visit(start, end):
        while start < end:
            size, kind = struct.unpack_from(">I4s", data, start)
            assert 8 <= size <= end-start, (size, kind)
            body = start+8
            if kind in (b"moov", b"trak", b"mdia"):
                visit(body, start+size)
            elif kind in (b"mvhd", b"tkhd", b"mdhd"):
                version = data[body]
                assert version in (0, 1)
                count = 8 if version == 0 else 16
                assert body+4+count <= start+size
                data[body+4:body+4+count] = bytes(count)
                found.append(kind)
            start += size

    visit(0, len(data))
    assert sorted(found) == [b"mdhd", b"mvhd", b"tkhd"], found
    path.write_bytes(data)


def encode(seq, dst):
    """Use the existing review codec settings with a fixed x264 thread count."""
    count = LAST-FIRST+1
    assert sorted(p.name for p in seq.glob("*.png")) == [f"{i:04d}.png" for i in range(count)]
    subprocess.run(["gst-launch-1.0", "-q", "multifilesrc", f"location={seq}/%04d.png",
                    "start-index=0", f"stop-index={count-1}", "caps=image/png,framerate=24/1",
                    "!", "pngdec", "!", "videoconvert", "!", "video/x-raw,format=I420",
                    "!", "x264enc", "speed-preset=fast", "pass=qual", "quantizer=17",
                    "threads=1", "key-int-max=24", "!", "video/x-h264,profile=high",
                    "!", "mp4mux", "faststart=true", "!", "filesink", f"location={dst}"],
                   check=True)
    normalize_mux_dates(dst)
    media = subprocess.check_output(["gst-discoverer-1.0", str(dst)], text=True)
    assert "Frame rate: 24/1" in media and "H.264" in media and "audio #" not in media, media
    clock = next(line.split("Duration:", 1)[1] for line in media.splitlines() if "Duration:" in line)
    hrs, mins, secs = map(float, clock.strip().split(":"))
    duration = 3600*hrs+60*mins+secs
    assert abs(duration-count/24) < 1e-6, media
    decoded = subprocess.check_output(
        ["gst-launch-1.0", "-v", "filesrc", f"location={dst}", "!", "qtdemux",
         "!", "h264parse", "!", "decodebin",
         "!", "identity", "name=decoded", "silent=false", "!", "fakesink", "sync=true"],
        text=True)
    frames = sum("GstIdentity:decoded: last-message = chain" in line for line in decoded.splitlines())
    assert frames == count, (dst, frames)
    return {"fps": 24, "frames": count, "decoded_frames_with_clock_sync": frames,
            "scene_frames_inclusive": [FIRST, LAST], "duration_verified_s": duration,
            "sha256": sha(dst)}


def make_clip(root, view, size, note):
    seq = root/f"v3c-match-{view}"
    seq.mkdir(exist_ok=True)
    w, h = size
    header = 68
    title, clock, caption = font(24, True), font(19), font(16)
    for f in range(FIRST, LAST+1):
        image = Image.new("RGB", (2*w, h+header), BG)
        draw = ImageDraw.Draw(image)
        for j, (version, label) in enumerate(LABELS.items()):
            x = j*w
            plate = frame(root, version, view, f)
            assert plate.size == size, (version, view, f, plate.size)
            image.paste(plate, (x, header))
            draw.text((x+14, 10), label, font=title, fill=WHITE)
            draw.text((x+w-15, 23), f"f{f}  |  {phase(f)}",
                      font=clock, fill=MUTED, anchor="rm")
            draw.text((x+14, 42), note, font=caption, fill=MUTED)
        draw.line((w, 0, w, header-1), fill=MUTED)
        image.save(seq/f"{f-FIRST:04d}.png", compress_level=3)
    name = f"pull-v3c-matched-{view}.mp4"
    return name, dict(encode(seq, PREVIEW/name), view=view, camera_note=note,
                      dimensions_px=[2*w, h+header])


def make_sheet(root, view, groups, size, title, subtitle):
    name = f"matched-{view}-phases.png"
    w, h = size
    cols = max(map(len, groups))
    gap, left, top = 8, 176, 78
    block_h = 32 + 2*(h+gap)
    image = Image.new("RGB", (left+cols*(w+gap), top+len(groups)*block_h), BG)
    draw = ImageDraw.Draw(image)
    draw.text((14, 10), title, font=font(27, True), fill=WHITE)
    draw.text((14, 47), subtitle, font=font(18), fill=MUTED)
    for group, frames in enumerate(groups):
        row = top+group*block_h
        for j, (version, label) in enumerate(LABELS.items()):
            y = row+32+j*(h+gap)
            version_name, descriptor = label.split(" | ")
            draw.multiline_text((14, y+10), f"{version_name}\n{descriptor}",
                                font=font(17, True), fill=WHITE, spacing=4)
            for i, f in enumerate(frames):
                x = left+i*(w+gap)
                if j == 0:
                    draw.text((x, row+6), f"f{f}  |  {phase(f)}", font=font(18), fill=MUTED)
                plate = frame(root, version, view, f)
                plate.thumbnail((w, h), Image.Resampling.LANCZOS)
                image.paste(plate, (x+(w-plate.width)//2, y+(h-plate.height)//2))
    image.save(REVIEW/name, optimize=True)
    return name, {"sha256": sha(REVIEW/name), "view": view, "camera_note": subtitle,
                  "dimensions_px": list(image.size),
                  "scene_frames": [f for group in groups for f in group]}


def main(root):
    PREVIEW.mkdir(parents=True, exist_ok=True)
    sheets = dict((
        make_sheet(root, "shoulder", ((255, 262, 270), (280, 287, 289)), (530, 383),
                   "Pull | Matched shoulder phases",
                   "Full character and gear | Left cheek, rolled hood and bending elbow"),
        make_sheet(root, "palmar-close", ((252, 288),), (560, 492),
                   "Pull | Palm at reach and release",
                   "Render isolation | Left glove, rod, line and reel only"),
    ))
    clips = dict(make_clip(root, view, size, note) for view, (size, note) in CLIPS.items())
    check_sources()
    (PREVIEW/"playback.json").write_text(json.dumps({
        "sources": {LABELS[version]: {"asset_path": path, "sha256": digest}
                    for version, (path, digest) in SOURCES.items()},
        "panels_left_to_right_and_rows_top_to_bottom": list(LABELS.values()),
        "encoding": "H.264/MP4 yuv420p, 24 fps, no audio",
        "speed": 1,
        "clips": clips,
        "review_sheets": sheets,
    }, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch", nargs="?", type=Path)
    args = parser.parse_args()
    check_sources()
    if args.scratch is not None:
        main(args.scratch.resolve())
