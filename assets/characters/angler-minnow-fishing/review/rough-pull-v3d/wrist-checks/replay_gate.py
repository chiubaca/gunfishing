"""Assertions over output from the read-only v3c fine and quick replays."""
import json
from pathlib import Path
import sys

fine, quick, approved_quick = [json.loads(Path(path).read_text()) for path in sys.argv[1:]]
# Legacy 'audited' label in fine.py denotes the third input: approved v3c here.
for window, shaft_runs in {
    '252–255': [[254.5,255.0]],
    '287–290': [[287.0,287.43359375],[288.45703125,288.75390625]],
}.items():
    row, approved = fine['candidate'][window], fine['audited'][window]
    assert not any(' × ' in k for k in row if not k.startswith('gap ')), row
    assert 'shaft cap crossing' not in row
    for k in ('shaft surface','shaft depth','shaft distal depth'):
        assert row[k]['runs'] == approved[k]['runs'] and row[k]['count'] == approved[k]['count'], k
    assert row['shaft surface']['runs'] == shaft_runs
    k = 'gap Digit 0 • tip.001 × Line | spool to tip guide.001'
    print(window, 'shaft', row['shaft surface']['count'], shaft_runs,
          'minimum index skin/spool gap (BU, f):', row[k]['min_value_at'],
          'local arc peak (deg, f):', fine['candidate_vs_rounded_index_local_delta_deg'][window])

g = quick['grip']
assert g == approved_quick['grip'], 'grip record differs from saved v3c report'
assert g['six_count']==g['loaded_poses']==257 and len(g['depth'])==6
assert all(.0001 <= lo[0] <= hi[0] <= .010 for lo,hi in g['depth'].values())
assert not g['cap_hits']
assert all(g['opposition'][k][1][0]>95. for k in ('Thumb • exposed tip.001','Fingerless palm.001'))
assert sum(k.startswith('Digit ') for k in g['setbacks'])==4
assert all(lo[0]>.035 for k,(lo,_) in g['setbacks'].items() if k.startswith('Digit '))
assert g['max_crank_controls'] == [0.,0.]
print('Loaded grip and single-return record identical to approved v3c report; grip gates passed.')
