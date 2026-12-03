"""Read the two existing captures to compare protected support windows and Cast switches."""
import json
import math
import sys
from pathlib import Path

folder = Path(sys.argv[1])
b, c = ('baseline', 'candidate')
samples = {key: [json.loads(line) for line in (folder / f'{key}-samples.jsonl').read_text().splitlines()]
           for key in (b, c)}
runs = {key: json.loads((folder / f'{key}-run.json').read_text()) for key in (b, c)}
stats = {key: json.loads((folder / f'{key}-metrics.json').read_text()) for key in (b, c)}
assert runs[b]['inputs'] == runs[c]['inputs']
assert all(runs[c]['hashes'][name] == digest for name, digest in runs[b]['hashes'].items())
assert not any(stats[c]['comparison']['mismatchCounts'].values())
assert runs[b]['viewport'] == runs[c]['viewport']
assert len(samples[b]) == len(samples[c]) == 1212
candidate_idle = samples[c][0]['rest']
assert candidate_idle['clip'] == 'Idle' and abs(candidate_idle['duration'] - 3) < 1e-6
assert abs(samples[c][180]['rest']['time']) < 1e-6 and samples[c][179]['rest']['time'] > 2.98

# Matching timeline, both endpoints inside the authored loaded phase, straight D
# travel, and >99.999% target gait/locomotion. Do not infer kinetic contact.
protected = {}
for i, (gait, span) in enumerate((('Walk', 17/32), ('Run', 4/16), ('Sprint', 3/12))):
    protected[gait] = {}
    for side, offset in (('L', 0), ('R', .5)):
        ticks = [n for n in range(2, 900) if all(
            r['gaitHud'] == gait and r['movingWeight'] >= .99999 and r['weights'][i] >= .99999
            and (r['phase'] - offset) % 1 <= span and abs(r['yaw'] + 4.158436) < .0002
            for r in samples[b][n-1:n+1])]
        assert ticks
        data = dict(eligiblePairedTicks=len(ticks))
        protected[gait][side] = data
        common = [n for n in ticks if all(
            samples[key][n]['feet'][side]['contactPair'] and all(
                abs(samples[key][j]['feet'][side]['low'][1]) <= .03 for j in (n-1, n))
            for key in (b, c))]
        data['commonNearFloorPairs'] = len(common)
        for key in (b, c):
            heights = [samples[key][j]['feet'][side]['low'][1] for j in sorted({j for n in ticks for j in (n-1,n)})]
            drift = []
            for n in common:
                p = samples[key][n]['feet'][side]['contactPair']
                drift.append(math.dist((p['from'][0], p['from'][2]), (p['to'][0], p['to'][2])))
            data[key] = dict(lowYMin=min(heights), lowYMax=max(heights),
                             floorWithin003=sum(abs(y) <= .003 for y in heights), floorSamples=len(heights),
                             maxXZ=round(max(drift), 6) if drift else None,
                             meanXZ=round(sum(drift)/len(drift), 6) if drift else None)


def screen(pos, camera):
    # Inverse camera quaternion then standard perspective projection (1440×900).
    x, y, z = [a - b for a, b in zip(pos, camera['xyz'])]
    qx, qy, qz, qw = camera['q']
    u, v, w = -qx, -qy, -qz
    j, k, l = 2*(v*z - w*y), 2*(w*x - u*z), 2*(u*y - v*x)
    xx = x + qw*j + v*l - w*k
    yy = y + qw*k + w*j - u*l
    zz = z + qw*l + u*k - v*j
    f = 450 / math.tan(math.radians(camera['fov']/2))
    return (720 + xx*f/-zz, 450 - yy*f/-zz)


switches = []
for a, k, row0, row1 in zip(runs[b]['switches'], runs[c]['switches'],
                           stats[b]['fishSwitches'], stats[c]['fishSwitches']):
    assert a['tick'] == k['tick']
    out = dict(tick=a['tick'], label=a['label'], rootJump=row0['rootJump'], joints={})
    out['yawDeltaDegrees'] = round(math.degrees(row0['yawAfter'] - row0['yawBefore']), 4)
    assert [row0[key] for key in ('rootJump', 'yawBefore', 'yawAfter')] == [
        row1[key] for key in ('rootJump', 'yawBefore', 'yawAfter')]
    for joint in ('handL', 'handR', 'footL', 'footR'):
        out['joints'][joint] = {}
        for key, raw, metrics in ((b, a, row0), (c, k, row1)):
            pre, post = raw['beforeInput'], raw['afterInput']
            p = screen(pre['bones'][joint]['world'], pre['camera'])
            q = screen(post['bones'][joint]['world'], pre['camera'])
            out['joints'][joint][key] = dict(**metrics['boneJump'][joint], screenPx=round(math.dist(p, q), 2))
    if 'release' in row0:
        assert row0['release'] == row1['release']
        assert row0['wallSimSecondsFromInput'] == row1['wallSimSecondsFromInput'] == 1.25
        out['release'] = row0['release']
        out['releaseTick'] = row0['releasedAtTick']
    switches.append(out)

(folder / 'ab-metrics.json').write_text(json.dumps(dict(
    candidateIdle=candidate_idle,
    mismatchCounts=stats[c]['comparison']['mismatchCounts'],
    protected=protected, switches=switches,
), indent=2) + '\n')
