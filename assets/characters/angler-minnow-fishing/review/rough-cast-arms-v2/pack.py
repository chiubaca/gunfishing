"""Package native 704×572 neutral comparisons and matched real-time playback."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PREVIEW = HERE.parents[1] / "preview/rough-cast-arms-v2"
V1_VIDEO = PREVIEW.parent / "rough-v1/cast.mp4"
V1_SHA = "08737600ee02c3fdfbe7db4fcd6db9bfa8b2d61180799a25909223f222613999"
FRAMES = (36, 41, 42, 43, 48)
BG, INK = "#18202a", "#f1f4f8"
ROLES = ("before", "after")


def title(draw, xy, text, size=16):
    draw.text(xy, text, fill=INK, font=ImageFont.truetype("DejaVuSans.ttf", size))


def pair(root, view, frame, caption=""):
    sides = [Image.open(root/r/view/f"{frame:04d}.png").convert("RGB") for r in ROLES]
    w, h = sides[0].size
    out = Image.new("RGB", (2*w, h+32), BG)
    d = ImageDraw.Draw(out)
    title(d, (12,6), f"Before  |  f{frame:02d}{caption}")
    title(d, (w+12,6), f"Arm study · blocked  |  f{frame:02d}{caption}")
    for j, p in enumerate(sides):
        out.paste(p, (j*w,32))
    return out


def encode(frames, size, destination):
    w,h = size
    staging = destination.with_name("."+destination.name+".faststart")
    p = subprocess.Popen([
        "gst-launch-1.0","-q","fdsrc","fd=0","!","rawvideoparse","format=rgb",
        f"width={w}",f"height={h}","framerate=24/1","!",
        "videoconvert","!","video/x-raw,format=I420","!",
        "x264enc","speed-preset=fast","pass=qual","quantizer=17","key-int-max=24","!",
        "video/x-h264,profile=high","!","mp4mux","faststart=true",f"faststart-file={staging}","!",
        "filesink",f"location={destination}",
    ], stdin=subprocess.PIPE)
    try:
        with p.stdin:
            for i,im in enumerate(frames,1):
                assert im.size == size and im.mode == "RGB"
                p.stdin.write(im.tobytes())
        assert p.wait() == 0 and i == 61
    finally:
        staging.unlink(missing_ok=True)
    info = subprocess.run(["gst-discoverer-1.0",str(destination)],text=True,capture_output=True,check=True).stdout
    assert "Frame rate: 24/1" in info and "H.264" in info, info
    d = next(s.split("Duration:",1)[1].strip() for s in info.splitlines() if "Duration:" in s)
    h,m,s = map(float,d.split(":"))
    sec = 3600*h+60*m+s
    assert abs(sec-61/24) < 1e-6, info
    subprocess.run(["gst-launch-1.0","-q","filesrc",f"location={destination}","!",
                    "qtdemux","!","h264parse","!","decodebin","!","fakesink","sync=false"],check=True)
    return dict(fps=24, frame_count=61, scene_frames=[1,61], duration_verified_s=sec,
                sha256=hashlib.sha256(destination.read_bytes()).hexdigest())


def board(root, view, output):
    rows = [pair(root, view, f, f"  ·  {view} detail") for f in FRAMES]
    w,h = rows[0].size
    dst = Image.new("RGB", (w,h*len(rows)), BG)
    for i, row in enumerate(rows):
        dst.paste(row,(0,i*h))
    dst.save(output)


def ownership(root, audit):
    p = Image.open(root/"after/game/0042.png").convert("RGB")
    box = (269,303,470,456)
    crop = lambda img: img.crop(box).resize(((box[2]-box[0])*3,(box[3]-box[1])*3),
                                           Image.Resampling.NEAREST)
    cols = np.array([(70,73,77),(92,89,91),(117,119,126),(147,145,139),
                    (251,215,112),(250,137,95),(231,69,56),(236,121,165),
                    (165,229,234),(55,191,178),(48,163,240),(173,148,240),(32,41,50)],
                    dtype=np.uint8)
    canv = Image.new("RGB", (1233,576), BG)
    d = ImageDraw.Draw(canv)
    title(d, (10,8), "f42  |  Visible arm ownership  ·  same gameplay camera", 21)
    for i, label in enumerate(ROLES):
        px = np.load(audit/f"{label}-owner-f42.npy")
        render = Image.new("RGB",p.size)
        render.paste(Image.fromarray(cols[px]),(239,294))
        canv.paste(crop(render),(9+612*i,45))
        title(d,(9+612*i,512),label.capitalize())
    for i, text in enumerate(("R sleeve","R skin","R cuff","R hand","L sleeve","L skin","L cuff","L hand")):
        x = 10+153*i
        d.rectangle((x,545,x+14,559),fill=tuple(int(x) for x in cols[4+i]))
        title(d,(x+20,541),text,15)
    canv.save(HERE/"f42-ownership.png")


def playback_reference(root):
    assert hashlib.sha256(V1_VIDEO.read_bytes()).hexdigest() == V1_SHA
    proc = subprocess.Popen(["gst-launch-1.0","-q","filesrc",f"location={V1_VIDEO}","!",
        "qtdemux","!","h264parse","!","avdec_h264","!","videoconvert","!",
        "video/x-raw,format=RGB","!","fdsink","fd=1"], stdout=subprocess.PIPE)
    samples, equal = [], []
    for f in range(1,62):
        with Image.open(root/"before/game"/f"{f:04d}.png") as raw:
            a = np.asarray(raw.convert("L"),dtype=np.float32)
            with Image.open(root/"after/game"/f"{f:04d}.png") as new:
                if np.array_equal(np.asarray(raw.convert("RGB")),np.asarray(new.convert("RGB"))):
                    equal.append(f)
        old = proc.stdout.read(704*572*3)
        assert len(old) == 704*572*3, f
        b = np.asarray(Image.frombytes("RGB",(704,572),old).convert("L"),dtype=np.float32)
        d = a-b
        samples.append(dict(frame=f, MAE=float(np.abs(d).mean()), RMSE=float(np.sqrt(np.mean(d*d)))))
    assert proc.stdout.read(1) == b"" and proc.wait() == 0
    assert equal == list(range(1,33))+list(range(52,62)), equal
    return dict(rough_v1_video_sha256=V1_SHA, f42_luma=samples[41],
                worst_luma=max(samples,key=lambda r:r["RMSE"]), raw_identical_scene_frames=equal)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("render_root",type=Path)
    p.add_argument("audit_root",type=Path)
    p.add_argument("candidate",type=Path)
    args = p.parse_args()
    root = args.render_root.resolve()
    for f in FRAMES:
        pair(root,"game",f,"  ·  native gameplay").save(HERE/f"gameplay-f{f}.png")
    for v in ("reverse","right"):
        board(root,v,HERE/f"{v}-detail.png")
    ownership(root,args.audit_root)
    PREVIEW.mkdir(exist_ok=True)
    manifest = {"candidate_sha256": hashlib.sha256(args.candidate.read_bytes()).hexdigest(),
                "comparison": playback_reference(root), "clips": {}}
    pairs = (pair(root,"game",f) for f in range(1,62))
    singles = (Image.open(root/"after/game"/f"{f:04d}.png").convert("RGB") for f in range(1,62))
    for stream,size,name in ((pairs,(1408,604),"cast-matched-1x.mp4"),
                             (singles,(704,572),"cast-candidate-1x.mp4")):
        manifest["clips"][name] = encode(stream,size,PREVIEW/name)
    (PREVIEW/"playback.json").write_text(json.dumps(manifest,indent=2)+"\n")


if __name__ == "__main__":
    main()
