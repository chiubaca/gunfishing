"""Make matched review sheets from the two existing movie streams, no new renders."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import gi

gi.require_version('Gst', '1.0')
from gi.repository import Gst

Gst.init(None)
folder = Path(sys.argv[1])
overview = [
    (90, 'Idle mid-cycle'), (204, 'Walk start'), (324, 'Walk to Run'), (444, 'Run to Walk'),
    (532, 'Walk stop'), (600, 'Run start'), (690, 'Sprint entry'), (758, 'Sprint recovery'),
    (848, 'Run stop'), (938, 'Idle to Cast'), (1094, 'Walk to Cast'), (1168, 'Float release'),
]
cast = [
    (936, 'Idle to Cast: before'), (938, 'Idle to Cast: after'),
    (1032, 'Idle Cast cancel: pre'), (1034, 'Idle Cast cancel: post'),
    (1092, 'Walk to Cast: before'), (1094, 'Walk to Cast: after'),
    (1188, 'Walk Cast cancel: pre'), (1190, 'Walk Cast cancel: post'),
]
needed = {tick for tick, _ in overview + cast}


def read_frames(path):
    pipe = Gst.parse_launch('filesrc name=source ! matroskademux ! vp8dec ! videoconvert ! '
                            'video/x-raw,format=RGBA ! appsink name=sink sync=false max-buffers=3')
    pipe.get_by_name('source').set_property('location', str(path))
    sink = pipe.get_by_name('sink')
    pipe.set_state(Gst.State.PLAYING)
    frames = {}
    try:
        n = 0
        while (sample := sink.emit('pull-sample')) is not None:
            buffer = sample.get_buffer()
            assert round(buffer.pts * 30 / Gst.SECOND) == n, (path, n, buffer.pts)
            if n * 2 in needed:
                caps = sample.get_caps().get_structure(0)
                size = (caps.get_value('width'), caps.get_value('height'))
                assert size == (1440, 900), size
                image = Image.frombytes('RGBA', size, buffer.extract_dup(0, buffer.get_size()))
                frames[n * 2] = image.convert('RGB')
            n += 1
        assert n == 606 and frames.keys() == needed, (path, n, frames.keys())
    finally:
        pipe.set_state(Gst.State.NULL)
    return frames


baseline, candidate = [read_frames(folder / f'{variant}.webm') for variant in ('baseline', 'candidate')]
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 16)
title = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 26)
small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 15)


def sheet(events, name, size, header, crop=None):
    cols, gutter, top, row_label, label = 4, 12, 55, 30, 23
    w, h = size
    slot = row_label + (h + label) * 2 + gutter
    im = Image.new('RGB', (cols * (w + gutter) + gutter, top + (len(events) // cols) * slot), '#182925')
    ink = ImageDraw.Draw(im)
    ink.text((gutter, 12), header, font=title, fill='#f5ebd6')
    for i, (tick, description) in enumerate(events):
        x = gutter + (i % cols) * (w + gutter)
        y = top + (i // cols) * slot
        ink.text((x, y), f'{tick / 60:06.3f} s · t{tick:04d} · {description}', font=font, fill='#f5ebd6')
        for j, (tag, frames) in enumerate((('BASELINE', baseline), ('CANDIDATE', candidate))):
            yy = y + row_label + j * (h + label)
            ink.text((x, yy), tag, font=small, fill='#efca80' if j == 0 else '#b9dbbf')
            frame = frames[tick].crop(crop) if crop else frames[tick]
            im.paste(frame.resize(size, Image.Resampling.LANCZOS), (x, yy + label))
    im.save(folder / name, quality=93, subsampling=0)


sheet(overview, 'ab-sheet.jpg', (384, 240), 'Riverside Rough 01 · matched gameplay frames')
sheet(cast, 'ab-cast-sheet.jpg', (350, 384), 'Riverside Rough 01 · Cast switch detail (matched crops)',
      crop=(880, 170, 1342, 677))
