"""Matched clay evidence only: load files, pose and render without saving Blender state."""
from pathlib import Path
import math
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
CTRL = HERE.parents[2] / "source/boot-flex-02/angler-boot-flex-02.blend"
NEW = HERE / "angler-boot-design-01.blend"
RIG = "Angler | skeleton"
POSES = (("Run", 3, "R"), ("Run", 11, "L"),
         ("Sprint", 4, "R"), ("Sprint", 10, "L"))
EXTRA = (("Run", 4, "R"), ("Run", 12, "L"),
         ("Sprint", 4.25, "R"), ("Sprint", 10.25, "L"))


def pose(action, frame):
    rig = bpy.data.objects[RIG]
    ad = rig.animation_data
    ad.use_nla = False
    ad.action = bpy.data.actions[action]
    ad.action_slot = ad.action.slots[0]
    bpy.context.scene.frame_set(int(frame), subframe=frame % 1)
    bpy.context.view_layer.update()


def control_centres():
    out = {}
    for action, frame, side in POSES+EXTRA:
        pose(action, frame)
        dg = bpy.context.evaluated_depsgraph_get()
        obj = bpy.data.objects[f"Boot upper • panelled last .{side}"].evaluated_get(dg)
        points = [obj.matrix_world @ v.co for v in obj.data.vertices]
        out[action, frame] = Vector([(min(p[i] for p in points) + max(p[i] for p in points)) / 2
                                     for i in range(3)])
    return out


def setup():
    s = bpy.context.scene
    # The protected locomotion GLB ships neither source accessory here.
    for o in s.objects:
        if o.name.startswith(("Rod and reel", "Back net")):
            o.hide_render = True
    s.render.engine = "BLENDER_WORKBENCH"
    s.render.use_freestyle = False
    s.display.render_aa = "16"
    sd = s.display.shading
    sd.light = "STUDIO"
    sd.studio_light = "paint.sl"
    sd.color_type = "SINGLE"
    sd.single_color = (.65, .65, .65)
    sd.show_shadows = True
    sd.show_cavity = True
    sd.cavity_type = "BOTH"
    sd.cavity_ridge_factor = .72
    sd.cavity_valley_factor = .85
    sd.curvature_ridge_factor = .56
    sd.curvature_valley_factor = .66
    sd.show_specular_highlight = False
    sd.show_object_outline = False
    sd.background_type = "WORLD"
    s.world.color = (.19, .19, .19)
    s.view_settings.view_transform = "Standard"
    s.view_settings.look = "None"
    s.view_settings.exposure = 0
    s.view_settings.gamma = 1
    s.render.film_transparent = False
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    cam = bpy.data.objects.new("Review only", bpy.data.cameras.new("Review only"))
    s.collection.objects.link(cam)
    s.camera = cam
    return s, cam


def render(s, cam, path, target, direction, width, height, span=None):
    s.render.resolution_x, s.render.resolution_y = width, height
    cam.location = Vector(target) + Vector(direction)
    cam.rotation_euler = (-Vector(direction)).to_track_quat("-Z", "Y").to_euler()
    if span:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = span
    else:
        cam.data.type = "PERSP"
        cam.data.sensor_fit = "VERTICAL"
        cam.data.angle_y = math.radians(41)
    s.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    bpy.ops.wm.open_mainfile(filepath=str(CTRL), load_ui=False)
    centres = control_centres()
    images = HERE / "_panels"
    images.mkdir(exist_ok=True)
    for label, file in (("control", CTRL), ("candidate", NEW)):
        if label == "candidate" and "control-only" in args:
            break
        bpy.ops.wm.open_mainfile(filepath=str(file), load_ui=False)
        s, cam = setup()
        rig = bpy.data.objects[RIG]
        rig.data.pose_position = "REST"
        bpy.context.view_layer.update()
        for view, direction in (("front", (0, -7, .28)), ("side", (-7, 0, 0)),
                                ("rear", (0, 7, .63)), ("three-quarter", (-4.2, -7, 2.2))):
            render(s, cam, images / f"{label}-{view}.png", (0, -.075, .54),
                   direction, 600, 405, 2.56)
        rig.data.pose_position = "POSE"
        pose("Walk", 18)
        # Riverside non-bank desktop camera, rotated into Angler model coordinates
        # for home facing. Isolated character, not captured in the live renderer.
        render(s, cam, images / f"{label}-gameplay.png", (0, 0, 1.96),
               (9.7, 6, 6.8-1.96), 810, 630)
        if "stance-only" in args:
            continue
        for action, frame, side in POSES+EXTRA:
            sign = -1 if side == "R" else 1
            pose(action, frame)
            if (action,frame,side) in EXTRA:
                view, direction = ("clearance", (7*sign, -1.9, .85) if action=="Run"
                                    else (7*sign, 3, .9))
                render(s, cam, images / f"{label}-{action}{frame}-{view}.png",
                       centres[action, frame], direction, 410, 420, 1.56)
                continue
            for view, direction in (("outer", (7*sign, -2.25, 1.1)),
                                    ("heel", (5*sign, 6, 1.5))):
                render(s, cam, images / f"{label}-{action}{frame}-{view}.png",
                       centres[action, frame], direction, 410, 420, 1.56)


if __name__ == "__main__":
    main()
