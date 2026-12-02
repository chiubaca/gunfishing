#!/usr/bin/env python3
from pathlib import Path
import json
D=Path(__file__).resolve().parent
for name in ('shoulder','limb','digits'):
 p=D/(name+'.json')
 if not p.is_file():continue
 d=json.loads(p.read_text());print('==',name)
 if name=='shoulder':
  print(d['checks'],d['changed_contracts']);print('samples',d['evaluated_sample_count'],d['pull_collision_sample_count'],'protected diffs',len(d['protected_mismatched_frames']))
  for k,v in d['peak_measurements'].items():print(k,v)
  for k,v in d['contacts'].items():print(k,*[(f,v[f]) for f in ('baseline_samples','candidate_samples','new_samples','candidate_intervals','candidate_peak_triangle_pairs','candidate_peak_sampled_depth_BU')])
 elif name=='limb':
  print(d['exterior_checks']);print('splice steps',d['splice_adjacent_head_steps_BU'])
  for k,v in d['motion'].items():print(k,v)
  for k,r in d['residual'].items():
   print(k,len(r),max((s['crossing_pairs'],f) for f,s in r.items()));ext={f:s for f,s in r.items() if s.get('cotton_exterior_witnesses')}; print('external',len(ext),min(map(float,ext),default=None),max(map(float,ext),default=None),max(((s['farthest_exterior_witness_from_cotton_BU'],f) for f,s in ext.items()),default=None));
   for cam in d['primary_cameras']:
    v={f:s['framed_unobscured_witnesses'][cam] for f,s in ext.items() if s['framed_unobscured_witnesses'][cam]};print(cam,len(v),min(map(float,v),default=None),max(map(float,v),default=None),max(((n,f) for f,n in v.items()),default=None))
 elif name=='digits':
  print('sample counts',[d[k] for k in ('scene_samples','transit_rate','transit_counts','loaded_count')]);
  for role,data in d['metrics'].items():
   print(role)
   for k,v in data.items():
    if k not in ('unexpected_shaft_hits','gap_min_BU_at','collision_samples'):print(k,v)
   print('unexpected shaft counts',{k:len(v) for k,v in data['unexpected_shaft_hits'].items()})
  for role,comp in d['compared'].items():
   print(role,comp['fixed_differences'],comp['shape_differences']);print('evaluated',comp['eval_field_count'],{k:(v['samples'],v['runs'][:4]) for k,v in comp['evaluated_differences'].items()});
   for action,ls in comp['changed_action_curves'].items():
    print(action,[(v['curve'][3:],len(v.get('key_times_action',[])),min(v.get('key_times_action',[]),default=None),max(v.get('key_times_action',[]),default=None)) for v in ls])
  for role in ('new_vs_rounded','new_vs_audited'):
   print(role,{k:len(v) for k,v in d[role]['new_hit_samples'].items()})
