"""Review sheets assembled only from exact native Three PNGs, not re-renders."""
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont

bundle = Path(sys.argv[1])
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 16)
bold = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 20)


def create(clip, pins):
    rows = [(0, angle) for angle in ('3q', 'side', 'rear')] + [(-.5,'3q'),(.5,'3q')]
    sheet = Image.new('RGB', (1204, 84 + len(rows)*416), '#1a282f')
    d = ImageDraw.Draw(sheet)
    paper = '#fff0cd'
    d.text((10, 4), f'Native {clip.title()} · exact Three.js heel frames', font=bold, fill=paper)
    d.text((10, 29), '24 fps authored grid · half-frame samples at bottom · not Riverside gameplay', font=font, fill=paper)
    for column, (keyframe, side) in enumerate(pins):
        x = 10 + column*600
        d.text((x, 54), 'Trial B', font=font, fill=paper)
        d.text((x+294, 54), 'Boot Flex 02', font=font, fill=paper)
        for j, (offset, angle) in enumerate(rows):
            frame = keyframe + offset
            top = 82 + j*416
            incident = 'outer rear 3Q' if angle == '3q' else 'outer side' if angle == 'side' else 'rear'
            d.text((x, top), f'f{frame:g} {side} · {(frame-1)/24:.5f} s · {incident}', font=font, fill=paper)
            y = 104 + (399 if side == 'L' else 0)
            with Image.open(bundle/'native'/f'{clip}-f{frame:g}-{angle}.png') as raw:
                assert raw.size == (1440, 900)
                for left, src_x in ((x, 424), (x+294, 1144)):
                    sheet.paste(raw.crop((src_x, y, src_x+288, y+391)), (left, top+22))
    sheet.save(bundle/f'native-{clip}-filmstrip.jpg', quality=94, subsampling=0)


create('sprint', [(4, 'R'), (10, 'L')])
create('run', [(3, 'R'), (11, 'L')])
