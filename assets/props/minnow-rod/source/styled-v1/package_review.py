"""Build matched proof sheets and 24 fps MP4s from rendered frames.

python3 package_review.py /private/scratch stills motion
Pillow, DejaVu fonts and GStreamer (pngdec, x264enc, mp4mux, avdec_h264) required.
"""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat


ASSET = Path(__file__).resolve().parents[2]
REVIEW = ASSET / "review/styled-v1"
PREVIEW = ASSET / "preview/styled-v1"
PAPER = "#E9E6DB"
PANEL = "#F5F1E9"
INK = "#252D30"
MUTED = "#505C5D"
TEAL = "#1C5666"


def font(size, bold=False):
    dir = Path("/usr/share/fonts/truetype/dejavu")
    return ImageFont.truetype(str(dir/("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)


def text(d, pos, content, size, bold=False, color=INK):
    d.text(pos, content, font=font(size, bold), fill=color)


def composite(source, w, h, bg=PANEL):
    art = source.convert("RGBA")
    art.thumbnail((w,h), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA",(w,h),bg)
    canvas.alpha_composite(art, ((w-art.width)//2,(h-art.height)//2))
    return canvas.convert("RGB")


def sheet(title, subtitle, width, rows, path):
    """Rows have one or more (RGBA path, title, requested width, height) cells."""
    margin, gap, header, label = 20, 14, 92, 34
    size = (width+2*margin, header+sum(max(c[3] for c in row)+label+gap for row in rows)+margin)
    canvas = Image.new("RGB", size, PAPER)
    d = ImageDraw.Draw(canvas)
    text(d,(margin,13),title,34,True)
    text(d,(margin,59),subtitle,16,False,MUTED)
    y = header
    for row in rows:
        x = margin
        for im, title, w, h in row:
            with Image.open(im) as art:
                canvas.paste(composite(art,w,h),(x,y))
            d.rectangle((x,y+h,x+w-1,y+h+label), fill=PANEL)
            d.line((x+10,y+h+1,x+w-11,y+h+1), fill="#BFBDB0")
            text(d,(x+10,y+h+7),title,15,True,TEAL)
            x += w+gap
        y += max(c[3] for c in row)+label+gap
    canvas.save(path, compress_level=8)


def stills(root):
    src, raw = root/"stills", root/"neutral"
    keep = ("profile", "top", "reel-end", "three-quarter", "reel-detail", "lure",
            "gameplay-f090", "reverse-grip-f090", "gameplay-f031")
    for n in keep:
        (REVIEW/f"{n}.png").write_bytes((src/f"{n}.png").read_bytes())
    sheet("MINNOW / STYLED FORM", "First styled candidate  •  same solo cameras and scale as blockout v1",
          1344, [
        [(src/"profile.png","01   PROFILE  /  guides and suspended lure",1344,440)],
        [(src/"top.png","02   TOP  /  aligned to profile",1344,440)],
        [(src/"reel-end.png","03   REEL END",320,352),
         (src/"three-quarter.png","04   THREE-QUARTER",590,352),
         (src/"reel-detail.png","05   CRANK SIDE",406,352)],
    ], REVIEW/"form-sheet.png")
    sheet("MINNOW / CLAY TO STYLED",
          "Exact approved rough source vs. styled copy  •  unchanged camera and frame in each pair",
          1194, [
        [(raw/"reel-detail.png","SOURCE  /  SOLO REEL",590,510),
         (src/"reel-detail.png","STYLED  /  SOLO REEL",590,510)],
        [(raw/"gameplay-f090.png","SOURCE  /  GAMEPLAY • REEL f90",590,480),
         (src/"gameplay-f090.png","STYLED  /  GAMEPLAY • REEL f90",590,480)],
        [(raw/"reverse-grip-f090.png","SOURCE  /  REVERSE GRIP • f90",590,479),
         (src/"reverse-grip-f090.png","STYLED  /  REVERSE GRIP • f90",590,479)],
    ], REVIEW/"matched-comparison.png")
    sheet("MINNOW / REEL CONTACT READ",
          "Matched rod-relative camera  •  one 36-frame turn  •  no parts isolated",
          1348, [
        [(src/f"reverse-grip-f{f:03}.png", f"f{f}  /  {label}",440,357)
         for f,label in ((81,"START"),(90,"QUARTER"),(99,"HALF"))],
        [(src/f"reverse-grip-f{f:03}.png", f"f{f}  /  {label}",440,357)
         for f,label in ((108,"THREE QUARTERS"),(116,"LAST SAMPLE"),(117,"FIRST SEAM"))],
    ], REVIEW/"reel-phase-sheet.png")
    sheet("MINNOW / CAST RELEASE & PULL TRANSFER",
          "Styled gameplay on approved clock  •  no flight, splash, or new effects",
          1348, [
        [(src/f"gameplay-f{f:03}.png", f"f{f}  /  {label}",440,357)
         for f,label in ((30,"PRE-RELEASE"),(31,"GAMEPLAY HANDOFF"),(42,"FOLLOW-THROUGH"))],
        [(src/f"gameplay-f{f:03}.png", f"f{f}  /  {label}",440,357)
         for f,label in ((253,"HAND TRANSFER"),(262,"HOOK LOAD"),(289,"RETURN TRANSIT"))],
    ], REVIEW/"handoff-transfer-sheet.png")
    alpha_and_colour(root)


COLOUR_POINTS = {
    "reel-detail": {"blue spool hub": (216,408), "bail gold": (347,372),
                    "cork butt": (685,365), "dark knob face": (289,526)},
    "reverse-grip-f090": {"blue winding": (381,415), "dark glove": (707,443),
                          "cork knob": (565,427), "cork grip": (281,432)},
    "lure": {"cream belly": (281,437), "blue side": (338,520), "gold hook": (250,581)},
    "gameplay-f090": {"cream shirt": (447,513), "navy shorts": (466,572), "glove": (410,485)},
}


def alpha_and_colour(root):
    data = {"mode": "RGBA", "alpha_tests":{}, "full_colour_still_samples":{}}
    for p in sorted((root/"masks").glob("*.png")):
        im = Image.open(p)
        assert im.mode == "RGBA"
        alpha = im.getchannel("A")
        h = alpha.histogram()
        assert h[0] > im.width * im.height *.95, p
        if p.stem.endswith("local-hang-f031"):
            assert h[0] == im.width * im.height, p
        else:
            assert sum(h[1:255]) > 10 and h[0] != im.width * im.height, p
        if "profile" in p.stem:
            assert h[255] > 0, p
        # Rendered masks keep the existing geometry/drivers. In-frame coverage
        # over empty film is not material transparency or alpha blending.
        cols = Counter(pix[:3] for pix in im.get_flattened_data() if pix[3] > 0)
        data["alpha_tests"][p.name] = {
            "size": im.size, "bbox_top_left_right_bottom": alpha.getbbox(),
            "clear": h[0], "partial_coverage": sum(h[1:255]), "opaque": h[255],
            "alpha_min_max": alpha.getextrema(), "most_common_nonzero_rgb": cols.most_common(4),
            "source_mask_sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        }
    assert len(data["alpha_tests"]) == 8
    for name, items in COLOUR_POINTS.items():
        im = Image.open(root/"stills"/f"{name}.png")
        got = {label:{"xy": xy,"rgba":im.getpixel(xy)} for label,xy in items.items()}
        for label,sample in got.items():
            r,g,b,a = sample["rgba"]
            assert a == 255 and max(r,g,b)-min(r,g,b) >= 7, (name,label,sample)
            if label.startswith("blue"):
                assert b-r >= 90 and b > g, (name,label,sample)
            if label == "dark glove":
                assert max(r,g,b) < 80, (name,label,sample)
            if label.startswith("cork") or "gold" in label:
                assert r > 150 and r > g > b and r-b >= 60, (name,label,sample)
        data["full_colour_still_samples"][name] = got
    (REVIEW/"raster-checks.json").write_text(json.dumps(data,indent=2)+"\n")


def mp4_clock(path):
    """Read video-track media clock and time-to-sample table from our one-track MP4."""
    def boxes(data):
        i = 0
        while i+8 <= len(data):
            size, key = struct.unpack_from(">I4s",data,i)
            head = 8
            if size == 1:
                size = struct.unpack_from(">Q",data,i+8)[0]
                head = 16
            if size == 0:
                size = len(data)-i
            yield key, data[i+head:i+size]
            i += size
    def at(data, key):
        return next(v for k,v in boxes(data) if k == key)
    mdia = at(at(at(path.read_bytes(),b"moov"),b"trak"),b"mdia")
    mdhd = at(mdia,b"mdhd")
    clock = struct.unpack_from(">I",mdhd,20 if mdhd[0]==1 else 12)[0]
    stts = at(at(at(mdia,b"minf"),b"stbl"),b"stts")
    count = struct.unpack_from(">I",stts,4)[0]
    rows = [struct.unpack_from(">II",stts,8+i*8) for i in range(count)]
    assert rows and all(delta*24 == clock for _,delta in rows), (clock,rows)
    return sum(n for n,_ in rows),clock


def playback_image(root, mode, insert, f):
    w = 704 if not insert else 1408
    canvas = Image.new("RGB",(w,640),PAPER)
    d = ImageDraw.Draw(canvas)
    with Image.open(root/mode/f"{f:04}.png") as frame:
        canvas.paste(composite(frame,704,572),(0,38))
    if insert:
        with Image.open(root/insert/f"{f:04}.png") as frame:
            canvas.paste(composite(frame,704,572),(704,38))
        d.line((703,38,703,609),fill="#DAD4C8")
        text(d,(716,9), "REVERSE GRIP  /  KNOB ORBIT" if mode=="reel" else
             "DORSAL INSERT  /  SUPPORT TRANSFER",16,True,TEAL)
    text(d,(12,9), f"MINNOW  /  {mode.upper()}  ·  MATCHED GAMEPLAY",16,True,TEAL)
    if mode == "cast":
        tag = "PRE-RELEASE" if f<31 else "HANDOFF  ·  GAMEPLAY OWNS FLIGHT" if f==31 else "LOCAL DROP/LURE OFF"
    elif mode == "reel":
        tag = f"TURN {(f-81)//36+1}/4  ·  SAMPLE {(f-81)%36+1:02}/36"
    else:
        tag = "KNOB TO BLANK  /  LOAD  /  BLANK TO KNOB"
    text(d,(12,618), f"f{f:03}  ·  24 FPS / 1×   |   {tag}",14)
    return canvas


def decoded_proof(dst, root, mode, insert, first, last, chosen):
    # Decode the actual installed review movie, count buffers, and show that
    # colour remains in both footage panels (not merely in the title strip).
    size = (1408 if insert else 704, 640)
    byte_count = size[0]*size[1]*3
    command = ["gst-launch-1.0","-q","filesrc",f"location={dst}","!","qtdemux","!",
               "h264parse","!","avdec_h264","!","videoconvert","!","video/x-raw,format=RGB","!",
               "fdsink","fd=1"]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as p:
        got = {}
        for f in range(first,last+1):
            data = p.stdout.read(byte_count)
            assert len(data) == byte_count, (dst,f,len(data))
            if f in chosen:
                decoded = Image.frombytes("RGB", size, data)
                expected = playback_image(root,mode,insert,f)
                cells = ((8,45,698,605), (712,45,1402,605)) if insert else ((8,45,698,605),)
                metrics = []
                for cell in cells:
                    native, actual = expected.crop(cell), decoded.crop(cell)
                    rms = ImageStat.Stat(ImageChops.difference(native,actual)).rms
                    assert max(rms) < 12, (dst,f,rms)
                    strong_chroma = sum(max(px)-min(px) > 55 for px in actual.get_flattened_data())
                    assert strong_chroma > 900, (dst,f,cell,strong_chroma)
                    metrics.append({"panel": cell, "rgb_rms_0_to_255": [round(c,4) for c in rms],
                                    "strong_chroma_pixels": strong_chroma})
                got[f] = metrics
        assert not p.stdout.read(1), (dst,"unexpected extra decoded samples")
        assert p.wait() == 0, dst
    return got


def motion(root):
    packet = {}
    for mode, insert, first, last in (("cast",None,1,61),("reel","pad",81,224),
                                      ("pull","transfer",245,303)):
        stage = root / f"{mode}-video"
        stage.mkdir(exist_ok=True)
        for i,f in enumerate(range(first,last+1)):
            playback_image(root, mode, insert, f).save(stage/f"{i:04}.png", compress_level=1)
        dst = PREVIEW / f"{mode}-24fps.mp4"
        stop = last-first
        subprocess.run([
            "gst-launch-1.0","-q","-e","multifilesrc",f"location={stage}/%04d.png",
            "index=0",f"stop-index={stop}","caps=image/png,framerate=(fraction)24/1","!",
            "pngdec","!","videoconvert","!","video/x-raw,format=I420,colorimetry=bt709","!",
            "x264enc","speed-preset=veryfast","pass=qual","quantizer=16",
            "bframes=0","key-int-max=24","!","h264parse","!","mp4mux","faststart=true","!",
            "filesink",f"location={dst}"],check=True,env={**os.environ, "TMPDIR":str(root)})
        for p in stage.glob("*.png"):
            p.unlink()
        stage.rmdir()
        frames, timescale = mp4_clock(dst)
        assert frames == stop+1, (mode,frames)
        chosen = {"cast":(30,31,42), "reel":(90,117,153,189,224), "pull":(253,262,289,303)}[mode]
        packet[mode] = {"sample_frames_inclusive": [first,last], "fps": 24,
                        "verified_mp4_video_samples": frames, "mp4_media_timescale": timescale,
                        "seconds": frames/24, "insert_render": insert,
                        "decoded_colour_proof": decoded_proof(dst,root,mode,insert,first,last,chosen),
                        "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()}
    for folder in ("reel","pad"):
        seams = []
        for a,b in ((116,117),(152,153),(188,189),(224,81)):
            with Image.open(root/folder/f"{a:04}.png") as x, Image.open(root/folder/f"{b:04}.png") as y:
                x, y = composite(x,704,572), composite(y,704,572)
                rms = ImageStat.Stat(ImageChops.difference(x,y)).rms
            seams.append({"adjacent_frames":[a,b], "rgb_rms_0_to_255":[round(c,4) for c in rms]})
        packet["reel"][f"{folder}_pixel_seams"] = seams
    sheet("MINNOW / PULL HAND TRANSFER",
          "Dorsal insert from the previous wrap review angle  •  moving camera follows the rod, not the hand",
          1348, [
        [(root/"transfer"/f"{f:04}.png",f"f{f}  /  {label}",440,338)
         for f,label in ((251,"DEPART KNOB"),(253,"HAND TRANSFER"),(255,"SHAFT SUPPORT"))],
        [(root/"transfer"/f"{f:04}.png",f"f{f}  /  {label}",440,338)
         for f,label in ((262,"LOAD"),(289,"RETURN TRANSIT"),(303,"RE-DOCKED"))],
    ], REVIEW/"pull-transfer-detail.png")
    (REVIEW/"playback-checks.json").write_text(json.dumps(packet,indent=2)+"\n")


if __name__ == "__main__":
    root, *jobs = sys.argv[1:]
    for job in jobs:
        {"stills":stills,"motion":motion}[job](Path(root).resolve())
