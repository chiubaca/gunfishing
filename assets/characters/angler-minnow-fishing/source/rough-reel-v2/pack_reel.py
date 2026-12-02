"""Label matched stills, encode, and decode-verify the three review clips."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat
import gi

gi.require_version("Gst","1.0")
from gi.repository import Gst

HERE = Path(__file__).resolve().parent
ASSET = HERE.parents[1]
PREVIEW = ASSET / "preview/rough-reel-v2"
REVIEW = ASSET / "review/rough-reel-v2"
SOURCE = HERE / "angler-minnow-rough-reel-v2.blend"
VIDEOS = {k:f"reel-{k}-four-cycles.mp4" for k in ("front","side","crank")}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(dst):
    pipe = Gst.parse_launch("filesrc name=src ! qtdemux ! h264parse ! decodebin ! "
                            "appsink name=sink sync=false")
    pipe.get_by_name("src").set_property("location",str(dst))
    sink = pipe.get_by_name("sink")
    pipe.set_state(Gst.State.PLAYING)
    pts = []
    try:
        while sample := sink.emit("pull-sample"):
            caps = sample.get_caps().get_structure(0)
            ok, num, den = caps.get_fraction("framerate")
            assert ok and (num,den)==(24,1)
            # MP4 can shift media PTS for B-frame pre-roll; the edit segment
            # maps the presented frame timestamps back to playback time.
            pts.append(sample.get_segment().to_stream_time(Gst.Format.TIME,sample.get_buffer().pts))
        err = pipe.get_bus().pop_filtered(Gst.MessageType.ERROR)
        assert err is None, err.parse_error()
    finally:
        pipe.set_state(Gst.State.NULL)
    assert len(pts)==144 and pts[0]==0
    assert all(abs(t - i*Gst.SECOND/24)<2 for i,t in enumerate(pts))
    return {"decoded_fps":[24,1],"decoded_frames":len(pts),"duration_seconds":len(pts)/24}


def encode(folder):
    Gst.init(None)
    manifest = {"candidate_sha256":digest(SOURCE),"scene_encoded_inclusive":[81,224],
                "seams_scene":[117,153,189],"omitted_duplicate_endpoint_scene":225,"clips":{}}
    for k, n in VIDEOS.items():
        frames = folder/k
        paths = sorted(frames.glob("*.png"))
        assert [p.name for p in paths]==[f"{i:04d}.png" for i in range(144)]
        dst = PREVIEW/n
        subprocess.run([
            "gst-launch-1.0","-q","multifilesrc",f"location={frames}/%04d.png","start-index=0",
            "stop-index=143","caps=image/png,framerate=24/1","!","pngdec","!","videoconvert",
            "!","video/x-raw,format=I420","!","x264enc","speed-preset=fast","pass=qual",
            "quantizer=17","key-int-max=24","!","video/x-h264,profile=high","!",
            "mp4mux","faststart=true","!","filesink",f"location={dst}",
        ],check=True)
        def mad(i,j):
            with Image.open(paths[i]) as a,Image.open(paths[j]) as b:
                return ImageStat.Stat(ImageChops.difference(a.convert("L"),b.convert("L"))).mean[0]
        manifest["clips"][n] = verify(dst) | {
            "sha256":digest(dst),"input_png_sha256_by_order":[digest(p) for p in paths],
            "mean_gray_difference_8bit_incoming_outgoing":{
                str(i+81):[mad(i-1,i),mad(i,i+1)] for i in (0,36,72,108)},
        }
        print(dst,n,"verified",flush=True)
    (PREVIEW/"playback.json").write_text(json.dumps(manifest,indent=2)+"\n")


def time(f):
    return f"f{f:g} · {(f-81)/24:.3f} s"


def stills(folder):
    folder /= "stills"
    measurements = json.loads((REVIEW/"measurements.json").read_text())
    def section(out,title,grid,width):
        cells = []
        for row in grid:
            cells.append([])
            for label,view,f,caption in row:
                im = Image.open(folder/f"{label}-{view}-{f:g}.png").convert("RGB")
                im = im.resize((width,round(im.height*width/im.width)),Image.Resampling.LANCZOS)
                cells[-1].append((im,f"{caption} · {time(f)}"))
        step = max(im.height for row in cells for im,_ in row)+32
        stride = width+6
        sheet = Image.new("RGB",(6+stride*max(map(len,cells)),44+step*len(cells)),"#18202a")
        d = ImageDraw.Draw(sheet)
        def text(x,y,txt,size):
            d.text((x,y),txt,fill="#f1f4f8",font=ImageFont.truetype("DejaVuSans.ttf",size))
        text(12,9,title,21)
        for j,row in enumerate(cells):
            for i,(im,caption) in enumerate(row):
                x,y = 6+stride*i,42+step*j
                sheet.paste(im,(x,y))
                text(x+4,y+im.height+4,caption,14)
        sheet.save(REVIEW/f"{out}.png")

    section("matched-gameplay-stance","Reel | matched gameplay, front and side · same scales within each pair",
            [[(label,view,f,f"{label.upper()} {view}") for view in ("gameplay","front","side")]
             for f in (81,94.25) for label in ("old","new")],406)
    section("matched-cuff-clearance","Reel | matched cuff/vest and grip views",
            [[(label,"vest",94.25,f"{label.upper()} same low phase"),
              (label,"matched-pad",measurements[label]["wrist_L_deg"]["max"]["frame"],f"{label.upper()} peak wrist"),
              (label,"vest",measurements[label]["clearance"]["left_cuff_vs_vest_zip_and_torso"]["closest"]["frame"],
               f"{label.upper()} worst cuff clearance")] for label in ("old","new")],438)
    phases = (81,90,99,108,116.75,117,117.25,224,225)
    desc = ("Start","Quarter turn","Half turn","Three-quarter turn","Before seam","Seam",
            "After seam","Last encoded","Duplicate—not encoded")
    section("crank-phases-and-seams","Reel | actual moving knob and opposing pads",
            [[("new","crank",f,d) for f,d in zip(phases[i:i+3],desc[i:i+3])]
             for i in range(0,len(phases),3)],438)
    section("reel-front-side-phases","Reel | full-figure key phases",
            [[("new",v,f,v.title()) for f in (81,94.25,99,108,117)]
             for v in ("front","side")],270)
    if (folder/"new-shoulder-R-81.png").exists():
        section("garment-joins","Reel | BVH-flagged garment joins at matched peak frames",
                [[(label,"shoulder-R",81,f"{label.upper()} right under hood"),
                  (label,"shoulder-L",107,f"{label.upper()} left sleeve/hood"),
                  (label,"vest",102,f"{label.upper()} left arm/vest")] for label in ("old","new")],438)


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder",type=Path)
    ap.add_argument("jobs",nargs="+",choices=("stills","video"))
    args = ap.parse_args()
    for j in args.jobs:
        (encode if j=="video" else stills)(args.folder.resolve())
