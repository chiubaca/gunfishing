"""Read saved controls; compare and crop only after the approved candidate replay."""
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
CONTROLS = Path("assets/characters/angler-locomotion/review/rough-01/gameplay")
N = 1212
SIZE = (1440, 900)
ROLES = ("accepted", "rough01", "rough02")


def load(path):
    return json.loads(path.read_text())


def capture(folder, name):
    run, metrics = (load(folder / f"{name}-{kind}.json") for kind in ("run", "metrics"))
    rows = [json.loads(line) for line in (folder / f"{name}-samples.jsonl").read_text().splitlines()]
    movie = folder / f"{name}.webm"
    assert movie.is_file() and movie.stat().st_size > 0, movie
    assert [r["tick"] for r in rows] == list(range(N)), name
    assert [s["tick"] for s in run["switches"]] == [936, 1032, 1092, 1188], name
    return run, metrics, rows, movie


def pair_step(rows, n, side):
    feet = [rows[j]["feet"][side] for j in (n-1, n)]
    p = feet[1]["contactPair"]
    if p and all(abs(f["low"][1]) <= .03 for f in feet):
        return math.hypot(*(p["from"][i] - p["to"][i] for i in (0, 2)))
    return None


def paired(rows, points, reference):
    """Retain common tick/side and report exclusions (None is not zero drift)."""
    values = {role: {p: v for p in points if (v := pair_step(trace, *p)) is not None}
              for role, trace in rows.items()}
    other = "rough02"
    common = values[reference].keys() & values[other].keys()

    def peak(role, keys):
        if not keys:
            return None
        n, side = max(keys, key=lambda p: (values[role][p], p))
        return dict(tick=n, side=side, distanceXZ=round(values[role][n, side], 6))

    return dict(commonPairs=len(common), referenceOnly=len(values[reference]) - len(common),
                rough02Only=len(values[other]) - len(common),
                commonPeaks={r: peak(r, common) for r in (reference, other)},
                allPeaks={r: peak(r, values[r]) for r in (reference, other)})


def screen(pos, camera):
    # Same projection as rough-01 compare_metrics.py, using the pre-input camera.
    x, y, z = [a - b for a, b in zip(pos, camera["xyz"])]
    qx, qy, qz, qw = camera["q"]
    u, v, w = -qx, -qy, -qz
    j, k, l = 2*(v*z - w*y), 2*(w*x - u*z), 2*(u*y - v*x)
    xx, yy, zz = x+qw*j+v*l-w*k, y+qw*k+w*j-u*l, z+qw*l+u*k-v*j
    f = 450 / math.tan(math.radians(camera["fov"]/2))
    return 720 + xx*f/-zz, 450 - yy*f/-zz


def compare(captures, old_ab):
    runs, metrics, rows = ({r: captures[r][i] for r in ROLES} for i in range(3))
    candidate = runs["rough02"]
    for ref in ROLES[:2]:
        for name in ("viewport", "tickRate", "videoRate", "frames", "camera", "inputs"):
            assert runs[ref][name] == candidate[name], (ref, name)
    assert not [m for m in candidate["messages"] if not m.startswith("debug: [vite]")], candidate["messages"]
    idle = rows["rough02"][0]["rest"]
    assert idle["clip"] == "Idle" and abs(idle["duration"] - 3) < 1e-6, idle
    assert abs(rows["rough02"][180]["rest"]["time"]) < 1e-6 and rows["rough02"][179]["rest"]["time"] > 2.98
    fields = (*old_ab["mismatchCounts"], "model")
    parity = {ref: {f: sum(a.get(f) != b.get(f) for a, b in zip(rows[ref], rows["rough02"]))
                    for f in (*fields, *(("rest",) if ref == "rough01" else ()))}
              for ref in ROLES[:2]}
    assert all(not any(c.values()) for c in parity.values()), parity
    expected_parity = metrics["rough02"]["comparison"]["mismatchCounts"]
    assert expected_parity == {f: parity["accepted"][f] for f in old_ab["mismatchCounts"]}

    # Same loaded-phase selection and thresholds as rough-01 compare_metrics.py.
    loaded = {}
    for i, (gait, span) in enumerate((("Walk", 17/32), ("Run", 4/16), ("Sprint", 3/12))):
        loaded[gait] = {}
        for side, offset in (("L", 0), ("R", .5)):
            ticks = [n for n in range(2, 900) if all(
                r["gaitHud"] == gait and r["movingWeight"] >= .99999 and r["weights"][i] >= .99999
                and (r["phase"]-offset) % 1 <= span and abs(r["yaw"]+4.158436) < .0002
                for r in rows["rough01"][n-1:n+1])]
            assert len(ticks) == old_ab["protected"][gait][side]["eligiblePairedTicks"], (gait, side)
            points = [(n, side) for n in ticks]
            heights = {r: [trace[j]["feet"][side]["low"][1] for j in sorted({j for n in ticks for j in (n-1, n)})]
                       for r, trace in rows.items()}
            loaded[gait][side] = dict(eligiblePairs=len(points), rough01Comparison=paired(rows, points, "rough01"),
                acceptedComparison=paired(rows, points, "accepted"),
                floor={r: dict(min=min(ys), max=max(ys), within003=sum(abs(y) <= .003 for y in ys), samples=len(ys))
                       for r, ys in heights.items()})

    transitions = {}
    for label, section in metrics["accepted"]["stats"].items():
        if " → " not in label:
            continue
        points = [(n, side) for n in range(section["firstTick"], section["lastTick"]+1) for side in ("L", "R")]
        original = paired(rows, points, "accepted")
        ceilings = {key: peaks["rough02"]["distanceXZ"] <= peaks["accepted"]["distanceXZ"]
                    if all(peaks.values()) else None for key, peaks in original.items() if key.endswith("Peaks")}
        transitions[label] = dict(acceptedComparison=original, rough01Comparison=paired(rows, points, "rough01"),
                                  withinAcceptedCeiling=ceilings)

    switches = {}
    for i, switch in enumerate(candidate["switches"]):
        summaries = {r: metrics[r]["fishSwitches"][i] for r in ROLES}
        out = switches[switch["tick"]] = dict(label=switch["label"], measurements={})
        ref = summaries["accepted"]
        for role, summary in summaries.items():
            assert all(summary.get(k) == ref.get(k) for k in
                ("tick", "rootJump", "yawBefore", "yawAfter", "release", "releasedAtTick", "wallSimSecondsFromInput"))
            pre, post = (runs[role]["switches"][i][k] for k in ("beforeInput", "afterInput"))
            joints = {}
            for joint in ("handL", "handR", "forearmL", "footL", "footR"):
                p, q = (screen(s["bones"][joint]["world"], pre["camera"]) for s in (pre, post))
                joints[joint] = dict(**summary["boneJump"][joint], screenPx=round(math.dist(p, q), 2))
            out["measurements"][role] = joints
        if switch["tick"] in (936, 1092):
            assert ref["wallSimSecondsFromInput"] == ref["release"]["sampledTime"] == 1.25
            out.update(release=ref["release"], releaseTick=ref["releasedAtTick"])
    handoff = switches[936]["measurements"]
    switches[936]["leftWristWithinAccepted"] = {
        space: handoff["rough02"]["handL"][space] <= handoff["accepted"]["handL"][space]
        for space in ("world", "rootLocal", "screenPx")}

    first_run_steps = {}
    for n in (583, 838):
        first_run_steps[n] = {r: dict(rootStepXZ=math.dist(trace[n-1]["root"][::2], trace[n]["root"][::2]),
            feet={s: dict(xz=pair_step(trace, n, s), lowY=trace[n]["feet"][s]["low"][1]) for s in ("L", "R")})
            for r, trace in rows.items()}
    settled = {label: {role: metrics[role]["stats"][label] for role in ROLES}
               for label in metrics["rough01"]["stats"] if label.startswith("Steady ") or label == "Initial Idle"}
    return dict(parity=parity, candidateIdle=idle, loaded=loaded, settled=settled, transitions=transitions,
                switches=switches, firstRunSteps=first_run_steps)


def crops(stage, plan, captures):
    movie = captures["rough02"][3]
    metadata = json.loads(subprocess.check_output([os.environ["FFPROBE"], "-v", "error", "-count_frames",
        "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate,nb_read_frames:format=duration",
        "-of", "json", movie]))
    stream, = metadata["streams"]
    assert (stream["width"], stream["height"]) == SIZE and stream["nb_read_frames"] == "606"
    assert stream["r_frame_rate"] == "30/1" and abs(float(metadata["format"]["duration"])-20.2) < .002
    index = []
    even = sorted({n for row in plan for n in row["ticks"] if not n % 2})
    for role, (*_, movie) in captures.items():
        with tempfile.TemporaryDirectory(dir=stage) as temp:
            expr = "+".join(f"eq(n\\,{n//2})" for n in even)
            subprocess.run([os.environ["FFMPEG"], "-nostdin", "-v", "error", "-i", movie, "-map", "0:v:0",
                "-vf", f"select={expr}", "-vsync", "0", "-threads", "1", f"{temp}/%03d.png"], check=True)
            assert len(list(Path(temp).glob("*.png"))) == len(even), role
            for entry in plan:
                for n in entry["ticks"]:
                    src = stage / f"candidate-t{n:04d}.png" if n % 2 else Path(temp) / f"{even.index(n)+1:03d}.png"
                    if n % 2 and role != "rough02":
                        index.append(dict(role=role, tick=n, crop=entry["name"], missing="Odd tick not filmed by control"))
                        continue
                    name = f"{role}-{entry['name']}-t{n:04d}.png"
                    with Image.open(src) as frame:
                        assert frame.size == SIZE, src
                        frame.crop(entry["box"]).save(stage / name)
                    index.append(dict(role=role, tick=n, crop=entry["name"], file=name, box=entry["box"],
                                      source="60 Hz gameplay sidecar" if n % 2 else f"movie frame {n//2}"))
    return index


def main(arg):
    plan = load(HERE / "crops.json")
    for entry in plan:
        left, top, right, bottom = entry["box"]
        assert 0 <= left < right <= SIZE[0] and 0 <= top < bottom <= SIZE[1]
        assert all(0 <= n < N for n in entry["ticks"])
    captures = dict(accepted=capture(CONTROLS, "baseline"), rough01=capture(CONTROLS, "candidate"))
    old_ab = load(CONTROLS / "ab-metrics.json")
    assert not any(old_ab["mismatchCounts"].values())
    if arg == "--dry-run":
        print("Control artifacts, sample indexes, switch indexes, and crop coordinates verified.")
        return
    stage = Path(arg)
    captures["rough02"] = capture(stage, "candidate")
    report = compare(captures, old_ab)
    report["crops"] = crops(stage, plan, captures)
    (stage / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
