"""Make native-size comparison plates and three 1x H.264 review attachments."""
import json
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont

capture, review, preview = map(Path, sys.argv[1:4])
styled = Path(__file__).resolve().parents[2] / "styled-v1"
native = capture.parent / "native"
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 16)
ff = os.getenv("FFMPEG") or shutil.which("ffmpeg") or "/usr/lib/jellyfin-ffmpeg/ffmpeg"
ffprobe = os.getenv("FFPROBE") or shutil.which("ffprobe") or str(Path(ff).with_name("ffprobe"))


def rgba(path):
    with Image.open(path) as im:
        return im.convert("RGBA")


def panel(paths, labels, cols):
    ims = [rgba(p) for p in paths]
    w = max(i.width for i in ims)
    rows = [max(p.height for p in ims[i:i+cols]) + 30 for i in range(0, len(ims), cols)]
    canvas = Image.new("RGB", (cols*w, sum(rows)), "#e9e6dc")
    draw = ImageDraw.Draw(canvas)
    for i, (im, label) in enumerate(zip(ims, labels, strict=True)):
        x, y = (i % cols)*w, sum(rows[:i//cols])
        canvas.paste(im, (x,y+30), im)
        draw.text((x+8,y+5),label,font=font,fill="#222")
    return canvas


pins = dict(line.strip().split("  ",1)[::-1] for line in (styled/"SHA256SUMS").read_text().splitlines())
for key, ref in {
    "three-quarter":"three-quarter", "reel-detail":"reel-detail", "lure":"lure",
    "profile":"profile", "gameplay-f090":"gameplay-f090", "reel-grip-f090":"reverse-grip-f090",
    "cast-31":"gameplay-f031",
}.items():
    paths = [styled/f"{ref}.png",*[capture/f"{key}-{m}.png" for m in ("portable","toon")]]
    suffix = f"/review/styled-v1/{ref}.png"
    expected, = (digest for path,digest in pins.items() if path.endswith(suffix))
    assert hashlib.sha256(paths[0].read_bytes()).hexdigest() == expected
    assert len({rgba(p).size for p in paths}) == 1
    panel(paths, (key+" | Pinned Blender Eevee","GLB portable PBR / neutral review lights",
                  "GLB renderer-side two-band / current skin bounds"),3).save(review/f"{key}.png")

paths = [native/"pull-270.png",capture/"pull-dorsal-f270-toon.png",capture/"pull-f270-reference.png"]
assert ImageChops.difference(rgba(paths[1]),rgba(paths[2])).getbbox(alpha_only=False) is None
panel(paths,
      ("Pull f270 | Pinned Blender Eevee","Pull f270 | v2 + current skin bounds",
       "Pull f270 | v2 no skinned culling (reference)"),3).save(review/"pull-f270-culling.png")

measurements = {}
for key in ("profile-filament","profile-guides"):
    paths = [native/f"{key}.png",capture/f"{key}.png"]
    def area(p):
        h=rgba(p).getchannel("A").histogram()
        return {"covered":sum(h[1:]),"opaque":h[255],"weighted":round(sum(i*n for i,n in enumerate(h))/255,3)}
    measurements[key] = [area(p) for p in paths]
    panel(paths,(key+" | native isolated",key+" | GLB isolated"),2).save(review/f"mask-{key}.png")

for key,ref,xy in [("reel-detail","reel-detail",(620,354)),("reel-detail","reel-detail",(300,438)),
                   ("lure","lure",(360,450))]:
    measurements[f"{key} {xy}"] = [rgba(p).getpixel(xy)
        for p in [styled/f"{ref}.png",*[capture/f"{key}-{m}.png" for m in ("portable","toon")]]]
(review/"raster.json").write_text(json.dumps(measurements,indent=2)+"\n")

for clip,count,shots,titles in [
    ("cast",61,["cast"],["Cast gameplay | v2 GLB two-band + skin bounds | 1x"]),
    ("reel",144,["reel","reel-grip"],["Reel gameplay | v2 GLB | 1x","Reel reverse grip | v2 GLB | 1x"]),
    ("pull",59,["pull","pull-dorsal"],["Pull gameplay | v2 GLB | 1x","Pull dorsal grip and return | v2 GLB | 1x"]),
]:
    def frame(i):
        return panel([capture/s/f"{i:04d}.png" for s in shots],titles,1)
    assert all(len(list((capture/s).glob("*.png")))==count for s in shots)
    w,h = frame(0).size
    file=preview/f"{clip}-24fps.mp4"
    with subprocess.Popen([ff,"-nostdin","-v","error","-n","-f","rawvideo","-pixel_format","rgb24",
        "-video_size",f"{w}x{h}","-framerate","24","-i","pipe:0","-pix_fmt","yuv420p","-c:v","libx264",
        "-threads","3","-crf","17","-video_track_timescale","2400","-movflags","+faststart",str(file)],
        stdin=subprocess.PIPE) as encoder:
        for i in range(count):
            encoder.stdin.write(frame(i).tobytes())
        encoder.stdin.close()
        assert encoder.wait()==0
    probe=json.loads(subprocess.check_output([ffprobe,"-v","error","-select_streams","v","-show_frames",
        "-show_entries","frame=best_effort_timestamp,duration","-of","json",str(file)]))
    assert [(f["best_effort_timestamp"],f["duration"]) for f in probe["frames"]]==[(i*100,100) for i in range(count)]
    print(f"{file.name}: {count} frames, {w}x{h}, H.264, exact 24 fps timestamps")
