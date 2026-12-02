"""Summarize causal geometry and support IDs (no Blender or source edits)."""
import json,gzip,sys,itertools
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
OUT=Path(__file__).resolve().parent
ARM='Arm • bending loops'; SL='Sleeve • folded cotton'; HOOD='Hood • rolled throat -1'; VEST='Vest • right leaf'; LINEN='Undershirt • fitted linen'; BIND='Shirt • collar binding'; SEP=' × '
MODES=['stock','left-only','skin-only','sleeve-only','both']; SHAPES={ARM:set(range(24,60)),SL:set(range(60,96))}

def ranges(fs,d=32):
    return [[a[0],a[-1]] for a in ([f for _,f in g] for _,g in itertools.groupby(enumerate(sorted(fs)),lambda r:round(r[1]*d)-r[0]))]

def exposure(r,k):return r['world_visible_quadrature'].get(k,[0,0,0,0])[3]
def span(seq,fun):
    return {'min':[float(min(seq,key=fun)[0]),float(min(map(fun,seq)))],'max':[float(max(seq,key=fun)[0]),float(max(map(fun,seq)))]}
def extrema(rows,fun):return span(list(rows.items()),lambda t:fun(t[1]))
def ridge(row):
    v=np.array(row['world'][ARM]).reshape(-1,12,3); c=v.mean(1); l=c[4]-c[2]; d=c[3]-c[2]; out=d-l*np.dot(d,l)/np.dot(l,l); return out/np.linalg.norm(out)

def side(row,n,ids,axis):
    v=np.array(row['world'][n]).reshape((-1,12,3)); c=v.mean(1); rs=sorted({x//12 for x in ids}); radial=np.array([v[x//12,x%12]-c[x//12] for x in ids]).mean(0); dot=float(radial@axis/max(np.linalg.norm(radial),1e-20));return ['outer' if dot>.25 else ('inner' if dot<-.25 else 'flank'),rs,dot]

def support(row,n,arr,axis):
    return [{'triangle':k,'vertices_radial_side_and_rings':side(row,n,k,axis),'weight':v} for k,v in sorted(arr.items(),key=lambda p:-p[1])]

def focus_contacts(row):
    r={}
    for k,v in row['contact'].items():
        n,m=k.split(SEP)
        by=defaultdict(lambda:[0,0.])
        for aa,bb,length in v:
            support=bool(SHAPES[n].intersection(aa))
            if (n,m)==(ARM,SL):
                tag=('distal_cap_r7' if min(bb)>=84 else ('distal_wall_r4_to_r7' if max(bb)>=60 else ('proximal_cap_r0' if max(bb)<12 else 'stock_wall_r0_to_r4')))
                kk=tag+(' arm_edited_support' if support else ' arm_stock_support')
            else:kk='edited_support' if support else 'stock_support'
            by[kk][0]+=1;by[kk][1]+=length
        r[k]=dict(by)
    return r

def raster_compare(base,row,axis):
    def unpack(rr):
        x,y=rr['origin']; o=np.array(rr['owner']);t=np.array(rr['tri_index']); names=rr['names']; isos={n:np.array(v) for n,v in rr['isolated'].items()};h,w=o.shape
        return {(x+i,y+j):((names[o[j,i]] if o[j,i]>=0 else 'background',t[j,i]),{n:m[j,i] for n,m in isos.items()}) for j,i in np.ndindex(h,w)}
    a=unpack(base['raster']);b=unpack(row['raster']); rows={}
    for n in (ARM,SL):
        take=lambda r,j:tuple(sorted(r['native_tris'][n][j]))
        stats=defaultdict(int);counts=defaultdict(Counter);co=defaultdict(list);trans=Counter()
        for p in a.keys()&b.keys():
            (an,at),ai=a[p];(bn,bt),bi=b[p]; art=ai[n];brt=bi[n]
            v0=an==n;v1=bn==n; i0=art>=0;i1=brt>=0
            for k,flag,rr,t in [('lost_from_full_view',v0 and not v1,base,at),('gained_in_full_view',v1 and not v0,row,bt),('isolated_coverage_lost',i0 and not i1,base,art),('isolated_coverage_gained',i1 and not i0,row,brt),('visible_contour_gained',not i0 and v1,row,bt),('visible_contour_lost',not i1 and v0,base,at)]:
                if flag:
                    tr=take(rr,t);stats[k]+=1;counts[k][tr]+=1;co[k].append(p)
            if v0!=v1:trans[an+' → '+bn]+=1
            stats['from_visible']+=v0;stats['to_visible']+=v1
        details={}
        for k,val in counts.items():
            rr=base if 'lost' in k else row; xy=np.array(co[k]); details[k]={'box_native_px':[xy.min(0).tolist(),xy.max(0).tolist()],'support':support(rr,n,val,axis)}
        rows[n]=dict(counts=dict(stats),changed_owners=dict(trans),triangle_support=details)
    return rows

def boundaries(base,row,axis):
    out={}
    for k,x in base['flank_samples'].items():
        y=row['flank_samples'][k];n,m=k.split(SEP)
        ax=np.array([v[:3] for v in x]).reshape((-1,3));ay=np.array([v[:3] for v in y]).reshape((-1,3));
        def find(a,b,threshold):
            if len(a) and len(b):
                d=np.linalg.norm(a[:,None,:2]-b[None,:,:2],axis=2).min(1); return d>threshold,float(d.max())
            return np.ones(len(a),dtype=bool),None
        ids,mx=find(ay,ax,1.); old,_=find(ax,ay,1.);
        def split(r,list_,mask):
            acc=defaultdict(float)
            for val,ok in zip(list_,mask):
                if ok:acc[tuple(val[3])]+=val[2]
            return support(r,n,acc,axis)
        out[k]=dict(exposed_arc_px=[float(z[:,2].sum()) for z in (ax,ay)],arc_removed_gt1_px=float(ax[old,2].sum()),arc_added_gt1_px=float(ay[ids,2].sum()),peak_to_visible_baseline_px=mx,added_over_1px_support=split(row,y,ids),removed_over_1px_support=split(base,x,old),all_support=split(row,y,np.ones(len(ay),dtype=bool)))
    return out

def dense(base,skin):
    rows={}
    for k in sorted({k for rs in (base,skin) for row in rs.values() for k in row['world_visible_quadrature']}):
        a={f:exposure(row,k) for f,row in base.items()};b={f:exposure(row,k) for f,row in skin.items()}; new=[f for f in a if b[f]>1e-7 and a[f]<=1e-7]; lost=[f for f in a if b[f]<=1e-7 and a[f]>1e-7]
        rows[k]=dict(visible_counts=[sum(v>1e-7 for v in x.values()) for x in (a,b)],increase_count=sum(b[f]-a[f]>1e-7 for f in a),new_intervals=ranges(new),lost_intervals=ranges(lost),peak_by_variant=[max(x.items(),key=lambda v:v[1]) for x in (a,b)],peak_increase=max(((f,b[f]-a[f]) for f in a),key=lambda v:v[1]))
    contact={}
    for k in sorted({k for rs in (base,skin) for row in rs.values() for k in row['contact']}):
        a={f:r['contact'].get(k,[]) for f,r in base.items()};b={f:r['contact'].get(k,[]) for f,r in skin.items()}; new=[f for f in a if b[f] and not a[f]]; clear=[f for f in a if a[f] and not b[f]]; novel=[]
        for f in a:
            before={(tuple(v[0]),tuple(v[1])) for v in a[f]}
            g=[v for v in b[f] if (tuple(v[0]),tuple(v[1])) not in before];
            if g:novel.append((f,len(g)))
        contact[k]=dict(pose_counts=[sum(bool(v) for v in x.values()) for x in (a,b)],newly_timed_count=len(new),new_intervals=ranges(new),cleared_count=len(clear),cleared_intervals=ranges(clear),any_different_triangle_pair_poses=len(novel),max_different_pairs=max(novel,key=lambda t:t[1]) if novel else None)
    return {'exposure':rows,'contact':contact}

def condition(rows):
    def ring(n,k,nr):
        return [[min(r['rings'][n][k][i][0] for r in rows.values()),max(r['rings'][n][k][i][2] for r in rows.values())] for i in range(nr)]
    return dict(samples=len(rows),hem_min_max=extrema(rows,lambda r:r['hem'][0] if r['hem'] else 0),hem_missing=sum(r['hem'] is None for r in rows.values()),hem_outside=sum(bool(r['hem'][1]) for r in rows.values() if r['hem']),joins=[{'signed_range':extrema(rows,lambda r:r['join_signed_and_BVH'][i][0]),'pair_range':extrema(rows,lambda r:r['join_signed_and_BVH'][i][1])} for i in range(5)],meshes={n:{'longitudinal':ring(n,'longitudinal',2),'circumferential':ring(n,'circumferential',3),'opposed_min_max':ring(n,'opposed_BU',3), 'self_intersect_peak':extrema(rows,lambda r:len(r['self_segments'][n])),'self_intersect_poses':sum(bool(r['self_segments'][n]) for r in rows.values()),'orientation':{diag:{'min_radial_affected':extrema(rows,lambda r:r['orientation'][n][diag]['min_radial_affected']),'min_radial_stock_support':extrema(rows,lambda r:r['orientation'][n][diag]['min_radial_stock_support']),'inward_poses':sum(bool(r['orientation'][n][diag]['inward']) for r in rows.values()),'collapsed_poses':sum(bool(r['orientation'][n][diag]['collapsed']) for r in rows.values()),**{key:extrema(rows,lambda r:r['orientation'][n][diag][key]) for key in ('min_normal_dot','min_area_ratio') if key in next(iter(rows.values()))['orientation'][n][diag]}} for diag in ('native','left-only')}} for n in (ARM,SL)})

def main():
    dat={m:{float(k):v for k,v in json.load(gzip.open(OUT/f'geometry-{m}.json.gz','rt'))['frames'].items()} for m in MODES}
    base=dat['left-only']; skin=dat['skin-only']; stock=dat['stock']; out={}
    for f,st in stock.items():
        b=base[f]; axis=ridge(b); table={}
        for m in MODES:
            r=dat[m][f]; comp=stock[f] if m=='left-only' else b
            table[m]=dict(boundaries=boundaries(comp,r,axis),raster=raster_compare(comp,r,axis),rings=r['rings'],hem=r['hem'],joins=r['join_signed_and_BVH'],self_segments_counts={k:len(v) for k,v in r['self_segments'].items()},contacts=focus_contacts(r),geometric_changed_vs_left_only={n:int(np.sum((np.array(r['world'][n])!=b['world'][n]).any(1))) for n in (ARM,SL)})
            row=table[m]; row['vertex_movement']={}
            for n in (ARM,SL):
                dd=np.array(r['world'][n])-b['world'][n]; pp=np.array(r['camera_arm_sleeve_xyz'][n])-b['camera_arm_sleeve_xyz'][n];length=np.linalg.norm(dd,axis=1); rad={}
                for j in np.flatnonzero(length>1e-7):rad[int(j)]=[float(length[j]),float(np.linalg.norm(pp[j,:2])),*side(b,n,(j,),axis)]
                row['vertex_movement'][n]=rad
        out[f]=table
    data=dict(focus=out,dense=dense(base,skin),condition={m:condition(rows) for m,rows in dat.items()})
    (OUT/'summary.json').write_text(json.dumps(data,ensure_ascii=False,indent=2,default=lambda x:x.item() if isinstance(x,np.generic) else x.tolist())+'\n')
    print('summary PASS',len(out),'focus frames;',len(base),len(skin),'dense poses')
if __name__=='__main__':main()
