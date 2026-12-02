"""Assemble matched stills, raster metrics, and labeled 1× review movies."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

scratch, review, preview = map(Path, sys.argv[1:4])
capture, native, probe = [scratch / p for p in ("capture", "native", "probe")]
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)
paper = "#e9e6dc"
ff = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "/usr/lib/jellyfin-ffmpeg/ffmpeg"


def opened(path):
    with Image.open(path) as im:
        return im.convert("RGBA")


def labeled(paths, labels, sizes, cols):
    w = max(s[0] for s in sizes)
    row_h = [max(s[1] for s in sizes[i:i+cols]) + 28 for i in range(0, len(sizes), cols)]
    out = Image.new("RGB", (w*cols, sum(row_h)), paper)
    draw = ImageDraw.Draw(out)
    for i, (path, title, size) in enumerate(zip(paths, labels, sizes)):
        x, y = i % cols * w, sum(row_h[:i // cols])
        im = opened(path)
        assert im.size == size, path
        out.paste(im, (x, y+28), im)
        draw.text((x+8, y+4), title, font=font, fill="#222222")
    return out


styled = Path(__file__).resolve().parents[2] / "styled-v1"
for key, reference in {"three-quarter":"three-quarter", "reel-detail":"reel-detail", "lure":"lure",
                       "profile":"profile", "gameplay-f090":"gameplay-f090",
                       "reel-90":"reverse-grip-f090", "cast-31":"gameplay-f031"}.items():
    paths = [styled / f"{reference}.png"] + [capture / f"{key}-{mode}.png" for mode in ("portable", "toon")]
    labeled(paths, [key + " | Pinned Blender Eevee", "GLB portable/default", "GLB renderer-side two-band"],
            [opened(paths[0]).size] * 3, 3).save(review / f"{key}.png")

for key in ("cast-30", "cast-42", "reel-81", "reel-117", "pull-gameplay-255", "pull-gameplay-270",
            "pull-gameplay-287", "pull-255", "pull-270", "pull-287", "pull-299_53515625", "pull-300_94921875",
            "pull-300_95703125", "pull-302_32421875", "pull-302_33203125", "pull-303"):
    paths = [native / f"{key}.png"] + [capture / f"{key}-{mode}.png" for mode in ("portable", "toon")]
    labeled(paths, [key + " | Native Blender Eevee", "GLB portable/default", "GLB renderer-side two-band"],
            [opened(paths[0]).size] * 3, 3).save(review / f"{key}.png")

def coverage(path):
    alpha = opened(path).getchannel("A")
    hist = alpha.histogram()
    return {"covered": sum(hist[1:]), "opaque": hist[255],
            "partial": sum(hist[1:255]), "alpha_sum_over_255": round(sum(i*n for i,n in enumerate(hist))/255, 2),
            "bounds": alpha.getbbox()}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


masks = {}
for key in ("profile-filament", "profile-guides", *(f"cast-{f}-{kind}" for f in (30,31,42) for kind in ("feed","hang"))):
    paths = [native / f"{key}.png", probe / f"{key}.png"]
    masks[key] = {name: coverage(p) for name,p in zip(("source","three"),paths)}
    if key in ("profile-filament","profile-guides","cast-30-hang","cast-31-feed"):
        labeled(paths, [key + " | Native isolated", key + " | GLB isolated two-band"], [opened(paths[0]).size]*2, 2
                ).save(review / f"mask-{key}.png")

jumps = {}
for mode in ("portable", "toon"):
    rows = {}
    for a,b in (("cast-42","cast-42-after-pull"),("cast-30","cast-30-after-hidden"),
                ("cast-31","cast-31-after-reset"),("reel-81","reel-81-rewind"),
                ("reel-81","reel-81-after-cast"),("reel-81","reel-117")):
        p,q = [capture / f"{k}-{mode}.png" for k in (a,b)]
        diff = ImageChops.difference(opened(p).convert("RGB"),opened(q).convert("RGB"))
        rows[f"{a} / {b}"] = {"byte_equal": digest(p)==digest(q), "rgb_rms": ImageStat.Stat(diff).rms, "rgb_bounds": diff.getbbox()}
    for shot in ("reel","reel-pad"):
        dir = capture / f"{shot}-{mode}-frames"
        rows[shot+" cycles"] = {
            "identical_to_first_cycle": sum(digest(dir/f"{i:04d}.png")==digest(dir/f"{i%36:04d}.png") for i in range(36,144)),
            "checked": 108,
            "wrap_rgb_rms": ImageStat.Stat(ImageChops.difference(
                opened(dir/"0143.png").convert("RGB"),opened(dir/"0000.png").convert("RGB"))).rms,
            "first_native_step_rgb_rms": ImageStat.Stat(ImageChops.difference(
                opened(dir/"0035.png").convert("RGB"),opened(dir/"0036.png").convert("RGB"))).rms,
        }
    jumps[mode] = rows

swatches = {}
for name, key, point in (("cork", "reel-detail", (620,354)), ("blue spool", "reel-detail", (300,438)),
                         ("blue lure flank", "lure", (360,450))):
    images = [styled / f"{key}.png"] + [capture / f"{key}-{mode}.png" for mode in ("portable","toon")]
    swatches[name] = {"view": key, "xy": point, "rgba_source_portable_toon": [opened(p).getpixel(point) for p in images]}
(review / "raster.json").write_text(json.dumps({"isolated_masks": masks, "switches_and_wrap": jumps,
                                               "representative_srgb_samples": swatches}, indent=2)+"\n")
if "--stills-only" in sys.argv[4:]:
    sys.exit(0)

# Two synchronized modes horizontally, fixed gameplay above the grip/return
# view. None of these clips are source footage, resampled in time or slowed.
for clip, shots, frames in (("cast", ("cast",),61),("reel",("reel","reel-pad"),144),("pull",("pull","pull-transfer"),59)):
    dirs = [capture/f"{shot}-{mode}-frames" for shot in shots for mode in ("portable","toon")]
    assert all(len(list(p.glob("*.png"))) == frames for p in dirs)
    sizes = [opened(p/"0000.png").size for p in dirs]
    title = {"cast":"Cast gameplay", "reel":"Reel gameplay", "reel-pad":"Reel grip",
             "pull":"Pull gameplay", "pull-transfer":"Pull dorsal and return"}
    labels = [f"{title[shot]} | {mode} | 1x" for shot in shots
              for mode in ("GLB portable/default","GLB renderer-side two-band")]
    def panel(i):
        return labeled([p/f"{i:04d}.png" for p in dirs], labels, sizes, 2)
    w,h = panel(0).size
    dst = preview/f"{clip}-24fps.mp4"
    assert not dst.exists()
    with subprocess.Popen([ff,"-nostdin","-v","error","-f","rawvideo","-pixel_format","rgb24",
                           "-video_size",f"{w}x{h}","-framerate","24","-i","pipe:0","-pix_fmt","yuv420p",
                           "-c:v","libx264","-threads","4","-crf","17","-movflags","+faststart",str(dst)],
                          stdin=subprocess.PIPE) as process:
        for i in range(frames):
            process.stdin.write(panel(i).tobytes())
        process.stdin.close()
        assert process.wait() == 0, dst
