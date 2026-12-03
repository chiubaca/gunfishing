"""Manual intake marks in original image pixels; geometry traces from X orthos.

u = x - 846 (Side), or 1523 - x (Inner Side); v = original JPG row.
Single scale in both axes, no perspective/vertical fitting.
"""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
CONCEPT=HERE.parents[5]/"concept art/angler-locomotion/angler-boot-design-turnaround-and-material-guide.jpg"
CONCEPT_LOCK="254100c6b57c4d2be31480d45b503de3256d334b7f341c4b6059c46b74f94921"
TOE, HEEL, FLOOR=-.592,.493,.004
VIEWS={
    "outer": {
        "name":"SIDE / OUTER", "crop":(846,172,1061,280),
        "anchors":(10.75,205.75,269.5),
        "upper":((10.75,226),(15,223.5),(32,224.5),(39,226.5),(49,233),
                 (74,235.5),(104,234),(126,229.5),(145,225),(170,219.5),
                 (197,213.5),(203,212.5),(205.75,216.5)),
        "lower":((11,262),(17,266.5),(23.5,267.5),(24,254),(28,254),(30,268.5),
                 (61.5,269.5),(63,258.5),(69.5,259),(71,269.5),(93,269.5),
                 (95,259.5),(100,259.5),(102,269.5),(120.75,268.5),
                 (121,253.25),(146.25,247.75),(148,269.5),(166,269.5),
                 (170,259.5),(174,259.5),(175.5,269),(188,268.75),
                 (193,267),(193.5,262),(195.25,267),(202,265.5),(204,253),
                 (205.75,263)),
        "weak":((11,30),(188,207)),
        "lugs":((24,30),(61.5,71),(93,102),(166,175.5),(188,195.25),(202,205.75)),
        "stations":{"toe deck":(29,224.5),"toe drop end":(49,233),
                    "waist":(89,235.25),"heel ramp":(181,217),"heel crown":(203,212.5)},
        "arch":(120.75,148,121.7,145.5,253.25,247.75),
    },
    "inner": {
        "name":"INNER SIDE / FLIPPED", "crop":(1298,172,1524,280),
        "anchors":(8.75,217.5,269.5),
        "upper":((8.75,225.5),(15,223.5),(33,224.75),(50,227.75),(58,234),
                 (83,235),(111,234),(125,232),(149,227.5),(158,227.25),
                 (190,224.5),(198,221.75),(214,221),(217.5,223)),
        "lower":((9,262),(15,266.5),(26,267.75),(27.5,254),(33.5,254),(35.5,269.5),
                 (65,269.5),(67.25,259),(73.5,259),(75,269.5),(96,269.5),
                 (97.5,259.5),(102,259.75),(104.25,269.5),(122.5,268.75),
                 (123,254.75),(147.75,249.5),(149.5,269.5),(169,269.5),
                 (171.5,259.5),(177.5,259.5),(179.75,269.5),(189.5,268.5),
                 (191,258.25),(193.25,258),(195.25,268.5),(205,267.75),
                 (209.5,253.5),(212.5,253.5),(213.75,265.5),(217.5,262.5)),
        "weak":((8,36),(205,218)),
        "lugs":((26,35.5),(65,75),(96,104.25),(169,179.75),(189.5,195.25),(205,213.75)),
        "stations":{"toe deck":(29,224.5),"toe drop end":(58,234),
                    "waist":(89,234.8),"heel ramp":(181,225),"heel crown":(211,221)},
        "arch":(122.5,149.5,124,147,254.75,249.5),
    },
}


def scale(view):
    toe,heel,_=view["anchors"]
    return (HEEL-TOE)/(heel-toe)


def model(view,u,v):
    toe,_,floor=view["anchors"]
    s=scale(view)
    return TOE+(u-toe)*s,FLOOR+(floor-v)*s


def data(output):
    """Mesh profile, not edge detection on a shaded PNG.

    Samples along the same projected Y for each sole: upper = highest
    surface at 5% inset across ray-measured width, lower a near-wall section
    at the same point. Taking the lower envelope through the entire width
    would instead hide the peripheral lugs behind the far side.
    """
    import json
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    sys.dont_write_bytecode=True
    sys.path.insert(0,str(HERE))
    from build import BASE, OUT, LOCK, SOLE, digest, open_blend
    assert digest(BASE)==LOCK
    assert digest(CONCEPT)==CONCEPT_LOCK
    both={}
    for label,path in (("sole_02",BASE),("sole_03",OUT)):
        open_blend(path)
        o=bpy.data.objects[SOLE+"L"]
        d=o.data
        d.calc_loop_triangles()
        x=[o.matrix_world@v.co for v in d.vertices]
        tree=BVHTree.FromPolygons(x,[tuple(t.vertices) for t in d.loop_triangles],all_triangles=True)
        traces={}
        both[label]=traces
        for name in VIEWS:
            side=1 if name=="outer" else -1
            rows=[]
            for k in range(1,2170):
                y=TOE+k*.0005
                head,*_=tree.ray_cast(Vector((.54+side,y,.141)),Vector((-side,0.,0.)))
                tail,*_=tree.ray_cast(Vector((.54-side,y,.141)),Vector((side,0.,0.)))
                if head is None or tail is None:
                    continue
                # Keep the sample within the top deck at the ends (where
                # the chamfer recedes longitudinally) when it exists.
                u=head.x+(tail.x-head.x)*.052
                a,*_=tree.ray_cast(Vector((u,y,.25)),Vector((0.,0.,-1)))
                b,*_=tree.ray_cast(Vector((u,y,-.02)),Vector((0.,0.,1)))
                if a is not None and b is not None:
                    rows.append((y,a.z,b.z))
            traces[name]=rows
    def find(rows,y,idx):
        return min(rows,key=lambda r:abs(r[0]-y))[idx]

    def runs_over(rows, y_limits, threshold):
        cut=[row for row in rows if y_limits[0]<row[0]<y_limits[1] and row[2]>threshold]
        runs=[]
        for r in cut:
            if not runs or r[0]-runs[-1][-1][0]>.00051:
                runs.append([])
            runs[-1].append(r)
        return [[part[0][0],part[-1][0]] for part in runs]

    def span(rows):
        # Central opening = longest uninterrupted lower section higher than
        # Z .078 around midsole.
        return max(runs_over(rows,(-.07,.22),.078),key=lambda p:p[1]-p[0])

    report={}
    for name,v in VIEWS.items():
        rows0,rows1=(both[label][name] for label in ("sole_02","sole_03"))
        station={}
        for n,(u,p) in v["stations"].items():
            y,z=model(v,u,p)
            a,b=(find(rows,y,1) for rows in (rows0,rows1))
            station[n]=dict(Y=y,target_Z=z,sole_02_Z=a,sole_03_Z=b,sole_02_minus_target=a-z,sole_03_minus_target=b-z)
        l,r,fl,hh,fa,hb=v["arch"]
        x0,_=model(v,l,0)
        x1,_=model(v,r,0)
        ar=dict(concept_Y=[x0,x1],sole_02_Y=span(rows0),sole_03_Y=span(rows1))
        ar["heel_length_to_Y_max"]={k:HEEL-vv[1] for k,vv in ar.items()}
        ar["roof_probes"]=[]
        for u,p in ((fl,fa),(hh,hb)):
            y,z=model(v,u,p)
            a,b=(find(rows,y,2) for rows in (rows0,rows1))
            ar["roof_probes"].append(dict(Y=y,target_Z=z,sole_02_Z=a,sole_03_Z=b,sole_03_minus_target=b-z))
        lugs=dict(concept_Y=[[model(v,u,0)[0] for u in pair] for pair in v["lugs"]])
        for key,rows in (("sole_02",rows0),("sole_03",rows1)):
            lugs[key+"_Y_at_Z_over_0.025"]=[
                ran for rng in ((-.539,-.06),(.19,.476)) for ran in runs_over(rows,rng,.025)
                if ran[1]-ran[0]>.002]
        report[name]=dict(scale_BU_per_px=scale(v),toe_u=v["anchors"][0],heel_u=v["anchors"][1],floor_v=v["anchors"][2],
                          top_stations=station,arch=ar,peripheral_openings=lugs,
                          locked_heel_peak_shortfall_BU=model(v,*v["stations"]["heel crown"])[1]-.205)
    (output/"traces.json").write_text(json.dumps(both)+"\n")
    (HERE/"profile-residuals.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    data(Path(sys.argv[sys.argv.index("--")+1]))
