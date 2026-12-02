"""Build labelled, frame-matched sheets and real-time 24 fps review playback."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont

SOURCE = Path(__file__).resolve().parent
ASSET = SOURCE.parents[1]
REVIEW = ASSET/"review/rough-pull-v2"
PREVIEW = ASSET/"preview/rough-pull-v2"
COUNT, FIRST = 59,245


def font(n):
    return ImageFont.truetype("DejaVuSans.ttf",n)


def still(root, version, view, f):
    return Image.open(root/version/view/f"{f-FIRST:04}.png").convert("RGB")


def pair_sheet(root, name, title, view, frames, crop, size):
    w,h = size
    gap,left,top = 8,128,48
    im = Image.new("RGB",(left+(w+gap)*len(frames),top+2*(h+38)),"#18202a")
    d = ImageDraw.Draw(im)
    d.text((12,10),title,font=font(22),fill="white")
    for j,(version,label) in enumerate((("old","Frozen Pull"),("new","Pull v2"))):
        y = top+j*(h+38)
        d.text((12,y+8),label,font=font(16),fill="white")
        for i,f in enumerate(frames):
            x = left+(w+gap)*i
            tile = still(root,version,view,f)
            if crop:
                tile = tile.crop(crop)
            im.paste(tile.resize(size,Image.Resampling.LANCZOS),(x,y))
            d.text((x+4,y+h+4),f"f{f}",font=font(15),fill="white")
    im.save(REVIEW/name)


def encode(src, dst):
    assert sorted(p.name for p in src.glob("*.png")) == [f"{i:04d}.png" for i in range(COUNT)]
    subprocess.run(["gst-launch-1.0","-q","multifilesrc",f"location={src}/%04d.png",
        "start-index=0",f"stop-index={COUNT-1}","caps=image/png,framerate=24/1","!",
        "pngdec","!","videoconvert","!","video/x-raw,format=I420","!",
        "x264enc","speed-preset=fast","pass=qual","quantizer=17","key-int-max=24","!",
        "video/x-h264,profile=high","!","mp4mux","faststart=true","!","filesink",f"location={dst}"],check=True)
    media = subprocess.run(["gst-discoverer-1.0",str(dst)],text=True,capture_output=True,check=True).stdout
    assert "Frame rate: 24/1" in media and "H.264" in media,media
    hrs, mins, sec = map(float,next(s.split("Duration:",1)[1].strip() for s in media.splitlines() if "Duration:" in s).split(":"))
    duration = 3600*hrs+60*mins+sec
    assert abs(duration-COUNT/24)<1e-6,media
    decoded = subprocess.run(["gst-launch-1.0","-v","filesrc",f"location={dst}","!","qtdemux","!",
        "h264parse","!","decodebin","!","identity","name=decoded","silent=false","!","fakesink","sync=true"],
        text=True,capture_output=True,check=True).stdout
    frames = sum("GstIdentity:decoded: last-message = chain" in line for line in decoded.splitlines())
    assert frames==COUNT, (dst,frames)
    return {"fps":24,"frames":COUNT,"decoded_frames_with_clock_sync":frames,"scene_frames_inclusive":[FIRST,FIRST+COUNT-1],
            "duration_verified_s":duration,"sha256":hashlib.sha256(dst.read_bytes()).hexdigest()}


def main(root):
    PREVIEW.mkdir(parents=True,exist_ok=True)
    REVIEW.mkdir(parents=True,exist_ok=True)
    # Strips are identically cropped *after* rendering from the unchanged
    # gameplay camera, to give the figure enough pixels for comparison.
    tile = (198,140,494,570)
    pair_sheet(root,"matched-transfer.png","Transfer and hook set | fixed gameplay view",
         "wide",(248,249,251,253,254,255,258,262),tile,(184,267))
    pair_sheet(root,"matched-held-and-recovered.png","Weight, loaded hold and recovery | fixed gameplay view",
         "wide",(262,269,275,287,296,303),tile,(222,322))
    pair_sheet(root,"matched-grips.png","Actual support brace and cork | matched rod-relative view",
         "close",(255,275),None,(586,475))
    comparison = root/"comparison"
    comparison.mkdir(exist_ok=True)
    for i in range(COUNT):
        f = FIRST+i
        both = Image.new("RGB",(1408,608),"#18202a")
        d = ImageDraw.Draw(both)
        for j,(version,label) in enumerate((("old","Frozen Pull · Reel v3 source"),("new","Pull v2"))):
            both.paste(still(root,version,"wide",f),(704*j,36))
            d.text((704*j+12,8),f"{label}    |    f{f}",font=font(19),fill="white")
        both.save(comparison/f"{i:04}.png")
    clips = {}
    for name,src in (("pull-wide",root/"new/wide"),("pull-support-side",root/"new/close"),
                     ("pull-matched-gameplay",comparison)):
        clips[name+".mp4"] = encode(src,PREVIEW/(name+".mp4"))
    candidate = SOURCE/"angler-minnow-rough-pull-v2.blend"
    (PREVIEW/"playback.json").write_text(json.dumps({
        "candidate_sha256":hashlib.sha256(candidate.read_bytes()).hexdigest(),
        "frozen_comparison_sha256":"263839145673e5062080647aadaa316e62ce2c9e5e50e348bb21eaa04aa99382",
        "encoding":"H.264/MP4 yuv420p at 24 fps, no audio","clips":clips,
    },indent=2)+"\n")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("frames",type=Path)
    main(p.parse_args().frames.resolve())
