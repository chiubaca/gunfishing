"""Turn the stock Chrome replay's captured frames/traces into compact comparison evidence."""
import gzip
import json
import math
from pathlib import Path

from PIL import Image,ImageDraw,ImageFont

HERE=Path(__file__).resolve().parent
FINAL="angler-locomotion-rough-02"
VARIANTS=("baseline","rough01",FINAL,"trial-idleA","trial-idleB","trial-swingB","trial-armB")
NAMES={"baseline":"Accepted","rough01":"Rough 01",FINAL:"Staged Rough 02",
       "trial-idleA":"Idle trial A", "trial-idleB":"Rejected stance",
       "trial-swingB":"Rejected swing B","trial-armB":"Rejected Idle arm B"}
SEGMENTS=((192,"Walk start"),(312,"Walk → Run"),(432,"Run → Walk"),(522,"Walk stop"),
          (582,"Run start"),(672,"Sprint entry"),(747,"Sprint recovery"),(837,"Run stop"))
PARITY=("root","yaw","camera","keys","phase","movingWeight","weights","desiredWeights",
        "clipTimes","gaitHud","speedHud","fish","release")


def folder(v):
    return HERE/("live-"+v)


def read(v):
    p=folder(v)
    variant="baseline" if v=="baseline" else "candidate"
    return list(map(json.loads,(p/f"{variant}-samples.jsonl").read_text().splitlines())),json.loads((p/f"{variant}-run.json").read_text())


def target(s,role="feet"):
    if role=="cast":
        return (1120,406)
    a,b=(s["feet"][limb]["px"] for limb in "LR")
    return (int((a[0]+b[0])/2),int(max(a[1],b[1])-86))


def jump(row,limb,prev=None):
    foot=row["feet"][limb]
    q=foot["contactPair"]
    if q is None or (prev and max(abs(foot["low"][1]),abs(prev["feet"][limb]["low"][1]))>.03):
        return None
    v,w=q["from"],q["to"]
    return {"xz":round(math.hypot(w[0]-v[0],w[2]-v[2]),6),"vertex":q["vertex"],
            "low_after":foot["low"][1],"from":v,"to":w}


def qrotate(q,p):
    x,y,z,w=q
    a,b,c=p
    ux,uy,uz=2*(y*c-z*b),2*(z*a-x*c),2*(x*b-y*a)
    return (a+w*ux+y*uz-z*uy,b+w*uy+z*ux-x*uz,c+w*uz+x*uy-y*ux)


def screen(camera,p):
    xx,yy,zz,ww=camera["q"]
    c=qrotate((-xx,-yy,-zz,ww),[x-y for x,y in zip(p,camera["xyz"])])
    scale=450/math.tan(math.radians(camera["fov"])/2)/(-c[2])
    return (720+scale*c[0],450-scale*c[1])


def cast(rows,run):
    result={}
    for sw in run["switches"]:
        t=sw["tick"]
        a,b=sw["beforeInput"],sw["afterInput"]
        result[t]={}
        for bone in ("handL","handR","footL","footR"):
            before,after=(x["bones"][bone] for x in (a,b))
            result[t][bone]={"screen_px":round(math.dist(*(screen(rows[t]["camera"],x["world"]) for x in (before,after))),5),
                             "world":round(math.dist(before["world"],after["world"]),6)}
        if b["fish"]["state"]=="cast":
            r=next(row for row in rows[t+1:] if row.get("release"))
            result[t]["release"]={"tick":r["tick"],"elapsed":(r["tick"]-t)/60,**r["release"]}
            assert result[t]["release"]["elapsed"]==r["release"]["sampledTime"]==1.25
    return result


def metrics(runs):
    data={}
    old=runs["rough01"][0]
    for v,(rows,run) in runs.items():
        assert len(rows)==len(old)==1212
        assert not any(s.startswith(("error","pageerror","requestfailed")) for s in run["messages"])
        diffs={k:sum(a.get(k)!=b.get(k) for a,b in zip(rows,old)) for k in PARITY}
        assert not any(diffs.values()),(v,diffs)
        sections={}
        for start,label in SEGMENTS:
            end=start+20
            step=[(x["xz"],i,s) for i in range(start+1,end+1) for s in "LR" if (x:=jump(rows[i],s,rows[i-1]))]
            low=[(i,s,rows[i]["feet"][s]["low"][1]) for i in range(start+1,end+1) for s in "LR"
                 if rows[i]["feet"][s]["low"][1]<-.03]
            sections[label]={"peak_comparable_near_floor_step":max(step,default=None),"below_minus_003":low}
        data[v]={"stage":v,"inputs_match_Rough01":diffs,"sections":sections,
                 "target_step":{tick:{s:jump(rows[tick],s) for s in "LR"} for tick in (193,583,838)},
                 "switch":cast(rows,run),"hashes":run["hashes"]}
    fp=lambda k:[r.get("feet") for r in runs[k][0]]
    assert fp(FINAL)==fp("rough01")
    assert runs[FINAL][0]==runs["rough01"][0], "Retained pair did not match the locked replay"
    for t in (936,1092):
        assert data[FINAL]["switch"][t]["release"]==data["rough01"]["switch"][t]["release"]
    (HERE/"live-comparison.json").write_text(json.dumps(data,indent=2)+"\n")
    payload={}
    # The relevant source samples and exact live edges remain available without 6 whole runs.
    select=range(1188,1191)
    for v,(r,run) in runs.items():
        indexes={0,193,314,315,316,317,318,319,320,524,525,526,582,583,584,585,586,607,608,609,628,837,838,840,936,937,
                 1011,1032,1092,1093,1167,*select}
        payload[v]={"rows":[r[i] for i in sorted(indexes)],"switches":run["switches"]}
    (HERE/"live-edges.json.gz").write_bytes(gzip.compress(json.dumps(payload).encode(),mtime=0))
    return data


def sheet(file,title,labels,columns,run,notes,box=(320,280)):
    bw,bh=box
    w,h=len(columns)*bw,66+len(labels)*(bh+44)+30
    out=Image.new("RGB",(w,h),"#1a2733")
    d=ImageDraw.Draw(out)
    def text(pos,s,size=15,bold=False):
        d.text(pos,s,font=ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",size),fill="#f4e8d0")
    text((12,13),title,19,True)
    for i,(label,spec) in enumerate(zip(labels,notes)):
        variants,ticks=spec
        yy=66+i*(bh+44)
        for j,(v,t) in enumerate(zip(variants,ticks)):
            row=run[v][0][t]
            anchor=target(run["rough01"][0][t],"cast" if label=="Cast" else "feet")
            x,y=anchor
            if label in ("Swing","Run start","Run stop"):
                y-=32
            tex=Image.open(folder(v)/f"{t:04}.jpg")
            out.paste(tex.crop((x-bw//2,y-bh//2,x+bw//2,y+bh//2)),(j*bw,yy))
            text((j*bw+9,yy+bh+4),f"{NAMES[v]} | t{t:04}",15,True)
            text((j*bw+9,yy+bh+23),f"{label} · {t/60:.3f} s",14)
    text((12,h-27),"Native-scale gameplay crops from the same input/camera replay; no retiming.",14)
    out.save(HERE/file,quality=94,subsampling=0)


def main():
    runs={v:read(v) for v in VARIANTS}
    metrics(runs)
    sheet("idle-cast-ab.jpg","Idle → Cast | tested arm and retained control",
          ("Cast","Cast"),range(4),runs,[(("baseline","rough01","trial-armB",FINAL),(t,)*4) for t in (936,937)],
          box=(340,476))
    stages=("baseline","rough01","trial-idleB",FINAL)
    ticks=(582,583,837,838)
    sheet("stance-ab.jpg","Turning Run start / Run stop | Rough 02 retains Rough 01 foot poses",
          ("Run start","Run start","Run stop","Run stop"),range(4),runs,[(stages,(t,)*4) for t in ticks])
    stages=("rough01","trial-swingB",FINAL)
    sheet("swing-ab.jpg","Same-side boot clipping | swing experiment and retained control",
          ("Swing","Swing","Swing","Run start"),range(3),runs,[(stages,(t,)*3) for t in (316,608,628,584)],box=(336,300))
    stages=("rough01","trial-idleA","trial-armB")
    sheet("idle-case-ab.jpg","Walk → rest | tested arm paths cross the left tackle case",
          ("Walk stop",),range(3),runs,[(stages,(525,)*3)],box=(310,320))


if __name__=="__main__":
    main()
