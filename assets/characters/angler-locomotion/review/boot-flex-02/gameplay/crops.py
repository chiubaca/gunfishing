"""Match one source pixel per output pixel, with the same marks in both columns."""
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

root = Path(sys.argv[1])
dry = '--dry-b' in sys.argv[2:]
rows = [json.loads(line) for line in (root/'b/candidate-samples.jsonl').read_text().splitlines()]
palette = {'paper': '#fff0cd', 'R': '#65edf8', 'L': '#ffe599'}
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)
bold = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 15)
# Run crop centers from Boot Flex 01 candidate/sheets.py. Sprint uses the
# midpoint of B's archived projected sole lows. Identical bounds on both sides.
centers = {316: (897, 554), 519: (747, 555), 606: (1161, 551), 608: (1161, 549), 628: (1051, 568)}
# Same pixel of B's cuff/cream roll interface corresponding to the supplied
# problem reference. Manually pinned here, not re-detected on the candidate.
bends = {316: (887, 544), 608: (1175, 531)}


def sheet(ticks, name, title):
    im = Image.new('RGB', (728, 66 + len(ticks)*164), '#1a282f')
    d = ImageDraw.Draw(im)
    d.text((8, 4), title, font=bold, fill=palette['paper'])
    d.text((8, 27), 'Riverside 1:1 · B sole lows: R cyan, L yellow. Pink: right cuff/roll interface.',
           font=font, fill=palette['paper'])
    d.text((8, 48), 'Trial B · Boot Flex 01', font=bold, fill=palette['paper'])
    d.text((372, 48), 'Dry run · same Trial B still' if dry else 'Candidate · Boot Flex 02', font=bold, fill=palette['paper'])
    for j, tick in enumerate(ticks):
        row = rows[tick]
        feet = row['feet']
        x, y = centers.get(tick, tuple((feet['L']['px'][i] + feet['R']['px'][i])//2 - i*44 for i in range(2)))
        box = (x-180, y-64, x+180, y+72)
        top = 69 + j*164
        run, sprint = row['weights'][1:]
        label = f't{tick} · {tick/60:.3f} s · Run {run:.0%} / Sprint {sprint:.0%}'
        d.text((8, top), label, font=font, fill=palette['paper'])
        for left, folder in ((2, 'b'), (366, 'b' if dry else 'candidate')):
            with Image.open(root/folder/f't{tick}.jpg') as src:
                assert src.size == (1440, 900)
                im.paste(src.crop(box), (left, top+20))
            for side, info in feet.items():
                u, v = info['px']
                u, v = u-box[0]+left, v-box[1]+top+20
                for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                    d.line((u+3*dx, v+3*dy, u+8*dx, v+8*dy), fill=palette[side], width=2)
            if tick in bends:
                u, v = bends[tick]
                u, v = u-box[0]+left, v-box[1]+top+20
                d.ellipse((u-6,v-6,u+6,v+6), outline='#ffc3de', width=2)
    im.save(root/f'{name}.png')


sheet((316, 519, 606, 608, 628), 'riverside-run', 'Run forward bend and Walk opening')
sheet((676, 686, 746, 747, 748, 758), 'riverside-sprint', 'Sprint entry, expiry and recovery')

if not dry:
    handoffs = [(938, 'Idle → Cast, 2 ticks after command'),
                (1011, 'Idle → Cast, release +1.250 s'),
                (1094, 'Sideways Walk → Cast, 2 ticks after command'),
                (1167, 'Sideways Walk → Cast, release +1.250 s')]
    im = Image.new('RGB', (964, 65+len(handoffs)*323), '#1a282f')
    d = ImageDraw.Draw(im)
    d.text((8, 5), 'Riverside · exact input-tick handoffs and releases', font=bold, fill=palette['paper'])
    d.text((8, 27), 'Unchanged camera · images presented at 1/3 scale', font=font, fill=palette['paper'])
    d.text((8, 46), 'Trial B', font=bold, fill=palette['paper'])
    d.text((490, 46), 'Boot Flex 02', font=bold, fill=palette['paper'])
    for j, (tick, name) in enumerate(handoffs):
        y = 68 + j*323
        d.text((8, y), f't{tick} · {tick/60:.3f} s · {name}', font=font, fill=palette['paper'])
        for left, folder in ((0, 'b'), (484, 'candidate')):
            with Image.open(root/folder/f't{tick}.jpg') as src:
                im.paste(src.resize((480, 300), Image.Resampling.LANCZOS), (left,y+19))
    im.save(root/'riverside-cast.png')
