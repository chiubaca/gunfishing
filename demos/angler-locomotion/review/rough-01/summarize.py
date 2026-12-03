"""Summarize world contact without counting swing/flight as skating."""
import json
import math
import sys
from pathlib import Path
from PIL import Image

out, variant, scratch = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
run = json.loads((out / f'{variant}-run.json').read_text())
rows = [json.loads(line) for line in (out / f'{variant}-samples.jsonl').read_text().splitlines()]
groups = [
    (0, 192, 'Initial Idle'),
    (192, 312, 'Idle → Walk'),
    (312, 432, 'Walk → Run'),
    (432, 522, 'Run → Walk'),
    (522, 582, 'Walk → rest'),
    (582, 672, 'Rest → Run'),
    (672, 747, 'Run → Sprint'),
    (747, 837, 'Sprint → Run'),
    (837, 900, 'Run → rest'),
]


def category(n):
    if n == 0 or n > 900 or n == 571:  # Deliberate reset, not a gait step.
        return None
    # These ranges describe the update *ending* at n. Expiry, unlike input,
    # happens during the update ending at 747, before the distance calculation.
    event = n - 1 if n != 747 else 747
    start, _, label = next(g for g in groups if g[0] <= event < g[1])
    # One report for each first 20 ticks of transition, and separate settled
    # results (>99.7% target blend by then), pooled by destination gait.
    if start and n <= start + (19 if start == 747 else 20):
        return label
    return 'Initial Idle' if start == 0 else 'Steady ' + rows[n]['gaitHud']


def delta(a, b):
    return (b[0]-a[0], b[2]-a[2])


def unit(v):
    length = math.hypot(*v)
    return tuple(x / length for x in v) if length else (0., 0.)


def rd(value):
    return round(value, 5)


def keyframe(n):
    row = rows[n]
    return {'tick': n, 'seconds': rd(n/60), 'phase': row['phase'], 'rootXYZ': row['root'],
            'sourceFrames24Hz': [rd(1+t*24) for t in row['clipTimes']], 'yawRad': row['yaw'],
            'movementWeight': row['movingWeight'], 'gaitWeightsWalkRunSprint': row['weights']}


def classify(foot):
    y = foot['low'][1]
    return 'lifted' if y > .03 else 'belowBand' if y < -.03 else 'nearFloor'


def stat(names):
    return dict.fromkeys(names, 0)


stats = {}
ongoing = {}
for n, (a, b) in enumerate(zip(rows, rows[1:]), 1):
    name = category(n)
    if name is None:
        continue
    section = stats.setdefault(name, {
        'ticks': 0, 'travelXZ': 0, 'bothLifted': 0, 'bothNearFloor': 0,
        'firstTick': n, 'lastTick': n, 'feet': {},
    })
    travel = delta(a['root'], b['root'])
    expected_speed = {'Walk': 1.782, 'Run': 4.2, 'Sprint': 8.478, 'Standing': 0}[b['gaitHud']]
    assert abs(math.hypot(*travel) * 60 - expected_speed) < .00012, (n, travel, b['gaitHud'])
    section['ticks'] += 1
    section['lastTick'] = n
    section['travelXZ'] += math.hypot(*travel)
    classes = {side: classify(foot) for side, foot in b['feet'].items()}
    section['bothLifted'] += all(c == 'lifted' for c in classes.values())
    section['bothNearFloor'] += all(c == 'nearFloor' for c in classes.values())
    for side, foot in b['feet'].items():
        f = section['feet'].setdefault(side, {
            **stat(['nearFloor', 'lifted', 'belowBand', 'pairedTicks']),
            'minHeight': 1, 'maxHeight': -1, 'peakStepXZ': None, 'maxContactWindowByPathXZ': None,
        })
        f[classes[side]] += 1
        f['minHeight'] = min(f['minHeight'], foot['low'][1])
        f['maxHeight'] = max(f['maxHeight'], foot['low'][1])
        pair = foot['contactPair']
        if not pair or classes[side] != 'nearFloor' or classify(a['feet'][side]) != 'nearFloor':
            ongoing.pop(side, None)
            continue
        f['pairedTicks'] += 1
        d = delta(pair['from'], pair['to'])
        step = math.hypot(*d)
        forward = unit(travel)
        face = (math.sin(b['yaw']), math.cos(b['yaw']))
        if f['peakStepXZ'] is None or rd(step) > f['peakStepXZ']['distanceXZ']:
            f['peakStepXZ'] = dict(**keyframe(n), distanceXZ=rd(step), deltaXZ=list(map(rd, d)),
                                   alongTravel=rd(sum(x*y for x, y in zip(d, forward))) if any(forward) else None,
                                   alongFacing=rd(sum(x*y for x, y in zip(d, face))),
                                   realTravelThisTick=rd(math.hypot(*travel)), vertex=pair['vertex'])
        window = ongoing.get(side)
        if not window or window['label'] != name:
            window = ongoing[side] = dict(label=name, fromTick=n-1, x=0., z=0., path=0.)
        window['x'] += d[0]
        window['z'] += d[1]
        window['path'] += step
        best = f['maxContactWindowByPathXZ']
        if best is None or rd(window['path']) > best['pathXZ']:
            f['maxContactWindowByPathXZ'] = dict(fromTick=window['fromTick'], toTick=n,
                pathXZ=rd(window['path']), netXZ=rd(math.hypot(window['x'], window['z'])))

for section in stats.values():
    section['travelXZ'] = rd(section['travelXZ'])
    section['meanTravelSpeed'] = rd(section['travelXZ'] / (section['ticks'] / 60))

fishing = []
for event in run['switches']:
    n = event['tick']
    before, after = event['beforeInput'], event['afterInput']
    entry = {'label': event['label'], 'tick': n, 'rootJump': rd(math.dist(before['root'], after['root'])),
             'yawBefore': before['yaw'], 'yawAfter': after['yaw'],
             'boneJump': {name: {space: rd(math.dist(p[space], after['bones'][name][space]))
                                 for space in ('world', 'rootLocal')} for name, p in before['bones'].items()}}
    if after['fish']['state'] == 'cast':
        release = next((r for r in rows[n+1:] if r.get('release')), None)
        assert release and after['fish']['clip'] == 'Cast' and after['fish']['sampledTime'] == 0
        entry['releasedAtTick'] = release['tick']
        entry['wallSimSecondsFromInput'] = rd((release['tick'] - n)/60)
        entry['release'] = release['release']
        assert entry['release']['sampledTime'] == 1.25
    fishing.append(entry)

show = [0, 192, 204, 324, 600, 690, 746, 758, 836, 848, 936, 938, 1012, 1092, 1094, 1168]
for n in show:
    # Full-resolution gameplay evidence from the exact movie source, no camera changes.
    (out / f'{variant}-t{n:04d}.jpg').write_bytes((scratch / f'{n//2:04d}.jpg').read_bytes())
diag = {}
for key in ('boots', 'handWaist'):
    ranked = [row for row in rows[194:900] if row.get('near', {}).get(key)]
    if not ranked and key == 'boots':
        # The accepted f13 report describes screen overlap; no probe pair
        # within the 0.12 u threshold is not evidence against screen overlap.
        contenders = [r for r in rows[214:522:2] if r['gaitHud'] == 'Walk' and
                      abs(r['phase'] - 12/32) < .04 and r['movingWeight'] >= .999]
        frame = min(contenders, key=lambda r: math.dist(r['feet']['L']['px'], r['feet']['R']['px']))
        a, b = (frame['feet'][side]['px'] for side in ('L', 'R'))
        pair = {'distance': None, 'soleScreenPx': rd(math.dist(a,b)),
                'px': [(x+y)//2 for x, y in zip(a,b)], 'method': 'projected overlap near Walk f13'}
    elif ranked:
        frame = min(ranked, key=lambda row: row['near'][key]['distance'])
        pair = frame['near'][key]
    else:
        continue
    n = frame['tick']
    x, y = pair['px']
    filename = f'{variant}-{key}-crop-t{n:04d}.jpg'
    im = Image.open(scratch / f'{n//2:04d}.jpg')
    cropped = im.crop((x-100, y-70, x+100, y+70))
    cropped.resize((600, 420), Image.Resampling.NEAREST).save(out / filename, quality=95)
    diag[key] = {'file': filename, **keyframe(n), **pair, 'classification': category(n)}

for steady in (False, True):
    _, peak, side = max((p['distanceXZ'], p['tick'], side)
        for label, section in stats.items()
        if label.startswith('Steady ') == steady and label not in ('Initial Idle', 'Steady Standing')
        for side, f in section['feet'].items() if (p := f['peakStepXZ']))
    n = peak - peak % 2
    x, y = rows[n]['feet'][side]['px']
    key = 'steadySlip' if steady else 'transitionSlip'
    filename = f'{variant}-{key}-crop-t{n:04d}.jpg'
    im = Image.open(scratch / f'{n//2:04d}.jpg')
    im.crop((x-100, y-70, x+100, y+70)).resize((600, 420), Image.Resampling.NEAREST).save(out / filename, quality=95)
    diag[key] = {'file': filename, **keyframe(n), 'peakStepTick': peak, 'side': side, 'classification': category(peak)}

comparison = None
if variant == 'candidate':
    other = [json.loads(line) for line in (out / 'baseline-samples.jsonl').read_text().splitlines()]
    match = ['root', 'yaw', 'camera', 'keys', 'phase', 'movingWeight', 'weights', 'desiredWeights',
             'clipTimes', 'gaitHud', 'speedHud', 'fish', 'release']
    assert len(other) == len(rows)
    mismatches = {field: sum(a.get(field) != b.get(field) for a, b in zip(other, rows)) for field in match}
    # Explicitly compare same tick/side support, not just independently selected low points.
    overlap = {}
    for n, (a, b) in enumerate(zip(other, rows)):
        label = category(n)
        if not label or not a.get('feet') or not b.get('feet'):
            continue
        s = overlap.setdefault(label, dict(commonPairs=0, baselineOnly=0, candidateOnly=0,
                                           peakBaselineXZ=0., peakCandidateXZ=0.))
        for side in ('L', 'R'):
            ap, bp = (r['feet'][side]['contactPair'] for r in (a, b))
            ap = ap if all(classify(other[i]['feet'][side]) == 'nearFloor' for i in (n-1, n)) else None
            bp = bp if all(classify(rows[i]['feet'][side]) == 'nearFloor' for i in (n-1, n)) else None
            if not (ap and bp):
                s['baselineOnly'] += bool(ap)
                s['candidateOnly'] += bool(bp)
                continue
            s['commonPairs'] += 1
            for p, key in ((ap, 'peakBaselineXZ'), (bp, 'peakCandidateXZ')):
                s[key] = max(s[key], rd(math.hypot(*delta(p['from'], p['to']))))
    comparison = {'mismatchCounts': mismatches, 'commonTickAndSide': overlap}

summary = dict(variant=variant, stats=stats, fishSwitches=fishing, proximityCrops=diag,
               comparison=comparison, keyframes=show)
(out / f'{variant}-metrics.json').write_text(json.dumps(summary, indent=2) + '\n')
print(f'Wrote {variant} contact, release and screenshot evidence.')
