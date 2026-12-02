"""Summarize the complete sampled surface audit, preserving the raw frame table."""
from pathlib import Path
import sys, json, gzip, itertools
from collections import defaultdict
D=Path(__file__).resolve().parent
path=Path(sys.argv[1]) if len(sys.argv)>1 else D/'surface-frames.json.gz'
d=json.loads(gzip.decompress(path.read_bytes()) if path.suffix=='.gz' else path.read_bytes())
A,B=({float(f):r for f,r in d[k].items()} for k in ('base','candidate'))
arm='Arm • bending loops'; sleeve='Sleeve • folded cotton'
R=(arm,sleeve)
K='seams_count_total_visible_arc_BU'; HK='left_only_same_camera_seams'
def peak(rows, func, cmp=max):
    return cmp(([func(v),f] for f,v in rows.items()), key=lambda x:x[0])
def poses(rows, pred):return [f for f,v in rows.items() if pred(v)]
def bypair():
    P='pairs_BVH'; C='candidate_only_reconstructed_pair'
    keys=set(k for r in (A,B) for v in r.values() for k in v[P]); out={}
    for k in sorted(keys):
        p,q=(peak(r, lambda v:v[P].get(k,0)) for r in (A,B));
        increased=[f for f in B if B[f][P].get(k,0)>A[f][P].get(k,0)]
        additional=poses(B,lambda r:k in r[C]); 
        out[k]={'base_peak_pairs_frame':p,'candidate_peak_pairs_frame':q,'increased_pose_count':len(increased),'candidate_only_confirmed_segment_frames':additional,'out_of_window_baseline_inherited_not_measured':True}
    return out

def exposure():
    o={}; keys=sorted(set(k for v in (A,B) for r in v.values() for k in r[K])); z=[0,0,0,0]
    for k in keys:
        base={f:r[K].get(k,z) for f,r in A.items()}; left={f:r[HK].get(k,z) for f,r in B.items()}; final={f:r[K].get(k,z) for f,r in B.items()}
        o[k]={'visible_poses_base_hybrid_candidate':[sum(x[1]>0 for x in v.values()) for v in (base,left,final)],
              'visible_arc_peak_BU_frame_base_hybrid_candidate':[peak(v,lambda x:x[3]) for v in (base,left,final)],
              'mean_visible_arc_BU_base_hybrid_candidate':[sum(x[3] for x in v.values())/len(v) for v in (base,left,final)],
              'new_vis_poses_base_comparison': [f for f in B if final[f][1]>0==base[f][1]],
              'new_vis_poses_left_only_hybrid_comparison': [f for f in B if final[f][1]>0==left[f][1]],
              'arc_growth_BU_frames_base_hybrid':[peak({f:final[f][3]-v[f][3] for f in B},lambda x:x) for v in (base,left)],
              'arc_changed_poses_from_base_hybrid_same_camera':[sum(abs(final[f][3]-v[f][3])>1e-7 for f in B) for v in (base,left)],
              'arc_increases_poses_from_base_hybrid_same_camera':[sum(final[f][3]-v[f][3]>1e-7 for f in B) for v in (base,left)],
              'total_intersection_arc_growth_BU_frame_vs_base':peak({f:final[f][2]-base[f][2] for f in B},lambda x:x),
              'f42_stats_base_hybrid_candidate':[v.get(42) for v in (base,left,final)]}
    return o

def selfcheck():
    key='self_true_segment_nonadjacent'; names=sorted(set(k for r in (A,B) for x in r.values() for k in x[key])); out={}
    for n in names:
        an,bn=[{f:{tuple(tuple(xs) for xs in xsls) for xsls in r[key].get(n,[])} for f,r in V.items()} for V in (A,B)]
        out[n]={'base_peak_nonadjacent_pairs_frame':peak(an,len),'candidate_peak_nonadjacent_pairs_frame':peak(bn,len),
                'new_pair_at_pose_frames':[f for f in B if bn[f]-an[f]],'new_self_overlap_poses':[f for f in B if bn[f] and not an[f]],'new_pair_keys':sorted(set.union(set(),*(bn[f]-an[f] for f in B)))}
    return out

def right_stats():
    o={}
    for r,n in ((A,'base'),(B,'candidate')):
        o[n]={}
        for k in ('r2_to_r3_r3_to_r4_longitudinal_ratio','r2_r3_r4_circumferential_ratio','r2_r3_r4_opposed_span_BU'):
            vals=[(i,peak(r,lambda x:x['R'][k][i][0],min),peak(r,lambda x:x['R'][k][i][2])) for i in range(len(next(iter(r.values()))['R'][k]))]
            o[n][k]={'per_ring_index_min_frame_max_frame':vals,'f42_details':r.get(42,{}).get('R',{}).get(k)}
        k='rim_plane_min_margin_outside_count_sample_count_rim_nonplanarity'
        o[n]['hem_plane_min_margin_BU_frame']=peak(r,lambda x:(x['R'][k] or [999])[0],min)
        o[n]['hem_plane_negative_clearance_frames']=poses(r,lambda x:x['R'][k] is not None and x['R'][k][0]<0)
        o[n]['hem_plane_f42']=r.get(42,{}).get('R',{}).get(k)
        o[n]['max_cap_center_signed_BU_frame']={s:[peak(r,lambda x:x[s]['join_centers_signed_BU'][i]) for i in range(3)] for s in ('R','L')}
        o[n]['min_join_crossing_pairs_frame']={s:[peak(r,lambda x:x[s]['join_triangle_pairs'][i],min) for i in range(3)] for s in ('R','L')}
    o['shape_vs_base']={}
    for name in R:
        k='shape_vs_base';o['shape_vs_base'][name]={
            'max_delta_BU_frame':peak(B,lambda r:r[k][name][0]),'min_area_ratio_frame':peak(B,lambda r:r[k][name][1],min),
            'min_normal_dot_frame':peak(B,lambda r:r[k][name][2],min),'zero_area_frames':poses(B,lambda r:r[k][name][3]>0),
            'changed_tessellation_poses':len(poses(B,lambda r:not r[k][name][4]))}
    return o

def own():return {f:{n:{k:v['visible_px'] for k,v in r[f]['ownership']['parts'].items()} for n,r in (('base',A),('candidate',B))} for f in B if 'ownership' in B[f]}
out=dict(definition=d.get('definition',{}),sample_count=len(A),pairs=bypair(),seams=exposure(),self_overlap=selfcheck(),right_shape_and_joins=right_stats(),gameplay_full_limb_ownership=own())
if path.name=='surface-frames.json.gz': (D/'surface-summary.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
else: print(json.dumps(out,ensure_ascii=False,indent=2))
