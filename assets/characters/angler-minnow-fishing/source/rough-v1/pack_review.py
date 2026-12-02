"""Package rendered frame directories as portable 24 fps H.264 and pose strips."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

ASSET = Path(__file__).resolve().parents[2]
PREVIEW = ASSET/"preview/rough-v1"
REVIEW = ASSET/"review/rough-v1"
VIDEO = {
    "cast":("cast.mp4",61,1),
    "reel":("reel-four-cycles.mp4",144,81),
    "pad":("reel-pad-side-four-cycles.mp4",144,81),
    "pull":("pull.mp4",59,245),
}
POSE_TEXT = {
    "cast-pose":("Cast | ready, overhead, release, settle",
        ("Ready","Dip","Wind-up","Before release","Release","Follow-through","Recovery","Line out")),
    "pull-pose":("Pull | bite, planted lift, loaded hold, recovery",
        ("Ready","Bite","Reach","Set / lift","Loaded hold","Unloading","Recovered")),
    "reel-pose":("Reel | one turn and its first seam",
        ("Start","1/4 turn","1/2 turn","3/4 turn","Before seam","Next cycle")),
    "reel-pads":("Reel | pad-side contact and first seam",
        ("Start","1/4 turn","1/2 turn","3/4 turn","Before seam","Seam","After seam")),
}


def font(size):
    return ImageFont.truetype("DejaVuSans.ttf",size)


def caption(draw, xy, text, size=16):
    draw.text(xy,text,fill="#f1f4f8",font=font(size))


def encode(root):
    PREVIEW.mkdir(parents=True,exist_ok=True)
    frozen = ASSET/"source/rough-v1/angler-minnow-rough-v1.blend"
    manifest = {"candidate_sha256":hashlib.sha256(frozen.read_bytes()).hexdigest(),"clips":{}}
    for key,(filename,count,first) in VIDEO.items():
        folder = root/key
        assert sorted(p.name for p in folder.glob("*.png")) == [f"{i:04d}.png" for i in range(count)]
        dst = PREVIEW/filename
        subprocess.run([
            "gst-launch-1.0","-q","multifilesrc",f"location={folder}/%04d.png",
            "start-index=0",f"stop-index={count-1}","caps=image/png,framerate=24/1","!",
            "pngdec","!","videoconvert","!","video/x-raw,format=I420","!",
            "x264enc","speed-preset=fast","pass=qual","quantizer=17","key-int-max=24","!",
            "video/x-h264,profile=high","!","mp4mux","faststart=true","!","filesink",f"location={dst}",
        ],check=True)
        media = subprocess.run(["gst-discoverer-1.0",str(dst)],
                               text=True,capture_output=True,check=True).stdout
        assert "Frame rate: 24/1" in media and "H.264" in media, media
        got = next(s.split("Duration:",1)[1].strip() for s in media.splitlines() if "Duration:" in s)
        hrs,mins,sec = map(float,got.split(":"))
        assert abs(3600*hrs+60*mins+sec-count/24) < 1e-6, media
        # Decode the complete stream and inspect its advertised caps/timing.
        subprocess.run(["gst-launch-1.0","-q","filesrc",f"location={dst}","!",
                        "qtdemux","!","h264parse","!","decodebin","!","fakesink","sync=false"],check=True)
        seams = [117,153,189] if key in ("reel","pad") else []
        # In uncompressed render frames, check each seam belongs to the
        # normal neighbouring motion, not a still frame or an edit.
        def gray(i):
            return Image.open(folder/f"{i:04d}.png").convert("L")
        def mad(i,j):
            return ImageStat.Stat(ImageChops.difference(gray(i),gray(j))).mean[0]
        manifest["clips"][filename] = {
            "H264_yuv420p": True,"fps":24,"frame_count":count,
            "duration_verified_s":3600*hrs+60*mins+sec,
            "scene_first_last_inclusive":[first,first+count-1],
            "seam_scene_frames":seams,
            "pre_seam_to_seam_then_seam_to_post_MAD_8bit":{
                str(f):[mad(f-first-1,f-first),mad(f-first,f-first+1)] for f in seams
            },
            "sha256":hashlib.sha256(dst.read_bytes()).hexdigest(),
        }
    (PREVIEW/"playback.json").write_text(json.dumps(manifest,indent=2)+"\n")


def strips(root):
    folder = root/"stills"
    labels = json.loads((folder/"labels.json").read_text())
    for key,items in labels.items():
        if key not in POSE_TEXT:
            filename, f = items[0]
            im = Image.open(folder/filename).convert("RGB")
            dst = Image.new("RGB",(im.width,im.height+43),"#18202a")
            dst.paste(im,(0,43))
            caption(ImageDraw.Draw(dst),(14,8),f"{key.replace('-', ' ')}  |  scene frame {f:g}",21)
            dst.save(REVIEW/f"{key}.png")
            continue
        title, descriptions = POSE_TEXT[key]
        width, height, gutter = 342,278,6
        cols = 4
        rows = (len(items)+cols-1)//cols
        dst = Image.new("RGB",(cols*(width+gutter)+gutter,46+rows*(height+35)),"#18202a")
        d = ImageDraw.Draw(dst)
        caption(d,(12,10),title,23)
        for i,((filename,f),description) in enumerate(zip(items,descriptions)):
            im = Image.open(folder/filename).convert("RGB").resize((width,height),Image.Resampling.LANCZOS)
            x, y = gutter+(i%cols)*(width+gutter), 44+(i//cols)*(height+35)
            dst.paste(im,(x,y))
            caption(d,(x+5,y+height+4),f"{description} · scene {f:g}")
        dst.save(REVIEW/f"{key}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames",type=Path)
    parser.add_argument("task",choices=["playback","stills","all"])
    arg = parser.parse_args()
    if arg.task in ("playback","all"):
        encode(arg.frames.resolve())
    if arg.task in ("stills","all"):
        strips(arg.frames.resolve())
