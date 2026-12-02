"""Replace the Reel action only, on a new copy of the frozen rough-v1 file."""
import hashlib
import math
import sys
from pathlib import Path

import bpy

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rough-v1"))
from build_rough import (FIT, OFFSET, REEL, RIG, SCENE, TURN, Pose, Q, V, X, Y, Z,
                         mtx, rot, selected_scene, write_action)

BASE = HERE.parent / "rough-v1/angler-minnow-rough-v1.blend"
OUTPUT = HERE / "angler-minnow-rough-reel-v2.blend"
BASE_SHA = "093110226fe2cf658678428ccb2d597c6d6d3a2e4097eeeed8b63720d88af4e4"
FIT_SHA = "c08e35c36603623507e150dd94d08340198fee059640b9607dc4ce15391f2e23"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Reel(Pose):
    # Right hand/forearm pitch, yaw, bank; right elbow side and drop;
    # left bearing mean, sin/cos and second harmonics; elbow follower bias.
    parameters = (5.24, -1.51, -15.51, -8.84, 12.0, -61.26, -7.10, 30.08, 4.69, -2.87, -5.04)
    stance = {"R": V((-.132,.201,0)), "L": V((.139,-.254,0))}

    def pose(self, clip, t):
        assert clip == "Reel"
        self.clip, self.time = clip, t
        self.basis, self.M = self.B.copy(), {}
        a = math.tau*(t-1)/TURN
        s, c = math.sin(a), math.cos(a)
        phase = a + .055*s
        pitch, yaw, bank, side, drop, roll0, rs, rc, rs2, rc2, swivel = self.parameters
        roll = math.radians(roll0+rs*s+rc*c+rs2*math.sin(2*a)+rc2*math.cos(2*a))

        # Small cyclic resistance over planted feet; still a Normal, not a Pull.
        hip = V((.008*s, .054-.011*s, -.156-.007*(1-c)))
        self.fk("root")
        self.global_transform("hips", rot(Z,-1.1) @ rot(X,-1.8) @ self.fit["hips"].to_quaternion(),
                              self.fit["hips"].translation+hip)
        for n, weight in (("spine",.56),("chest",.44)):
            base = self.inherited(n) @ self.B[n]
            self.global_transform(n,rot(Z,weight*(.85*s-1)) @ rot(X,weight*(-1.9+.9*c)) @ base.to_quaternion())
        self.fk("neck")
        self.global_transform("head",rot(X,4-.8*c) @ rot(Z,1-.7*s) @
                              (self.inherited("head") @ self.B["head"]).to_quaternion())
        for k, foot_turn in (("R",-7),("L",3)):
            self.fk("clavicle."+k)
            base = self.fit["foot."+k]
            names = tuple(f"{n}.{k}" for n in ("thigh","shin","foot"))
            self.chain(names,mtx(rot(Z,foot_turn) @ base.to_quaternion(),base.translation+self.stance[k]),
                       V((-.48 if k=="R" else .22,-.97,.025)),Q())

        anchor = (self.M["chest"] @ self.fit["chest"].inverted()).to_quaternion()
        adj = rot(Z,yaw) @ rot(X,pitch) @ rot(Y,bank)
        # Both fitted right transforms get the same rotation. Their relative
        # orientation, right pad wrap, cuff/shaft clearance and socket are exact.
        direction = anchor @ (rot(Z,side) @ rot(X,drop) @ -Y)
        u, f, h = "upper_arm.R", "forearm.R", "hand.R"
        upper = anchor @ self.fit[u].to_quaternion()
        self.global_transform(u,(upper@Y).rotation_difference(direction) @ upper)
        for n in f,h:
            self.global_transform(n,anchor @ adj @ self.fit[n].to_quaternion())

        rod = self.M[h] @ self.attach
        left = self.ready_reel_left(rod,phase,roll)
        hd = left.to_quaternion()
        ref = hd @ self.fit["hand.L"].to_quaternion().inverted() @ self.fit["forearm.L"].to_quaternion()
        sh = self.inherited("upper_arm.L").translation
        aim = (left.translation-sh).normalized()
        # The elbow swings continuously on the IK circle toward the fitted
        # wrist axis rather than staying under the shoulder while the wrist folds.
        pole = rot(aim,swivel) @ (-(ref@Y))
        self.left_reach = (left.translation-sh).length
        self.arm("L",left,pole,anchor)
        fore = self.M["forearm.L"].to_quaternion() @ Y
        self.global_transform("forearm.L",(ref@Y).rotation_difference(fore) @ ref)
        self.global_transform("hand.L",hd)
        lure_down = rod.to_quaternion().inverted() @ -Z
        lure_q = (self.lure0@X).rotation_difference(lure_down) @ self.lure0
        load = .285-.095*c+.021*s
        return (phase,roll-phase,load,0.,*lure_q)


def main():
    assert digest(BASE)==BASE_SHA and digest(FIT)==FIT_SHA
    bpy.ops.wm.open_mainfile(filepath=str(FIT),load_ui=False)
    selected_scene("02 | Angler static fit")
    names = RIG, OFFSET, "Hanging set | tip departure.001"
    solver = Reel(*(bpy.data.objects[n] for n in names))
    bpy.ops.wm.open_mainfile(filepath=str(BASE),load_ui=False)
    scene = selected_scene(SCENE)
    rig = bpy.data.objects[RIG]
    clip = next(st for tr in rig.animation_data.nla_tracks for st in tr.strips if st.name=="Reel")
    original = clip.action
    saved = tuple(getattr(clip,k) for k in
                  ("frame_start","frame_end","action_frame_start","action_frame_end","repeat","scale"))
    # Refresh solver length metadata after switching files (old RNA refs die).
    solver.bones = rig.pose.bones
    revised, slot = write_action(rig,solver,"Reel",TURN+1)
    revised.use_frame_range = True
    revised.frame_start,revised.frame_end = 1,TURN+1
    clip.action,clip.action_slot = revised,slot
    bpy.data.actions.remove(original)
    revised.name = "Reel"
    assert tuple(getattr(clip,k) for k in
                 ("frame_start","frame_end","action_frame_start","action_frame_end","repeat","scale"))==saved
    assert max((v[0] for v in solver.max_clamp.values()),default=0)<1e-5, solver.max_clamp
    scene.frame_set(REEL[0]+7)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT),compress=True)
    assert digest(BASE)==BASE_SHA and digest(FIT)==FIT_SHA
    print("Saved Reel-only candidate",digest(OUTPUT),flush=True)


if __name__=="__main__":
    main()
