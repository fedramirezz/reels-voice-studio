"""Pilot 1 — 'Never hold in a sneeze': the 12 shots, one function each.

Each shot function builds its whole scene from scratch for `n` frames (1..n) and returns nothing.
Timings come from timing.json (the voiceover's word timestamps), so cuts land on each line.
"""
from __future__ import annotations

import math

import bpy
from mathutils import Vector

from causeline import anatomy as A
from causeline import character, sets, studio
from causeline import materials as M

SEAT_Z = 0.42
CYAN = (0.0, 0.82, 1.0)
RED = (1.0, 0.08, 0.04)
BLUE_AIR = (0.25, 0.65, 1.0)


# ------------------------------------------------------------------ shared builders
def seated_man(rig_loc=(0, 0.075, SEAT_Z - 0.04)):
    man = character.build(lift=False)
    man.rig.location = rig_loc
    for s in "LR":
        man.turn(f"upperleg01.{s}", (1, 0, 0), 88)
        man.turn(f"lowerleg01.{s}", (1, 0, 0), -75)
    man.turn("spine05", (1, 0, 0), -6)
    man.turn("spine03", (1, 0, 0), 4)
    man.turn("neck01", (1, 0, 0), 6)
    bpy.context.view_layer.update()
    return man


def hands_on_wheel(man, car, sides="LR"):
    wc = car["wheel_center"]
    out = {}
    for side, sx in (("L", 1), ("R", -1)):
        if side not in sides:
            continue
        tgt, pole = man.add_ik(side)
        tgt.location = wc + Vector((sx * 0.15, 0.03, 0.06))
        pole.location = man.joint_world(f"lowerarm01.{side}") + Vector((sx * 0.4, 0.3, -0.5))
        man.curl_fingers(side, {1: 25, 2: 55, 3: 60, 4: 60, 5: 60})
        out[side] = tgt
    return out


def neck_xray(man, radius=0.055, center=None):
    """Cyan x-ray window over the neck with windpipe, spine and esophagus inside."""
    emp = bpy.data.objects.new("XrayCenter", None)
    bpy.context.scene.collection.objects.link(emp)
    emp.location = center or Vector((0, -0.055, 0.655))
    A.attach(emp, man, "neck01")
    v = {}
    for name in ("Skin", "Shirt"):
        mat = bpy.data.materials.get(name)
        if mat:
            v[name] = M.make_xrayable(mat, emp, radius=radius)
    tr = A.trachea(man)
    sp = A.esophagus_and_spine(man)
    return emp, v, tr, sp


def tear_glow(tr, f_on, f_full, size=1.0, light=0.08):
    tear, lt = tr["tear"], tr["tear_light"].data
    tear.scale = (0.2, 0.3, 0.01); tear.keyframe_insert("scale", frame=f_on)
    tear.scale = (0.9 * size, 0.3, 3.2 * size); tear.keyframe_insert("scale", frame=f_full)
    lt.energy = 0.0; lt.keyframe_insert("energy", frame=f_on)
    lt.energy = light; lt.keyframe_insert("energy", frame=f_full)


def scale_window(emp, frames_scales):
    for f, s in frames_scales:
        emp.scale = (s, s, s)
        emp.keyframe_insert("scale", frame=f)


def dolly(cam, f0, p0, f1, p1, lens=None):
    cam.location = p0; cam.keyframe_insert("location", frame=f0)
    cam.location = p1; cam.keyframe_insert("location", frame=f1)
    if lens:
        cam.data.lens = lens[0]; cam.data.keyframe_insert("lens", frame=f0)
        cam.data.lens = lens[1]; cam.data.keyframe_insert("lens", frame=f1)


def wince(man, f, amount=1.0):
    man.shape("squint", 0.55 * amount, f)
    man.shape("lips_press", 0.6 * amount, f)


def neutral_face(man, f):
    for k in ("squint", "lips_press", "puff"):
        man.shape(k, 0.0, f)


# ------------------------------------------------------------------ shots
def dark_studio(target, scale=0.6, intensity=1.0, floor_z=0.0):
    studio.cyclorama(y_back=3.0, z=floor_z)
    studio.studio_lights(target, scale=scale, intensity=intensity)


def full_xray(man, parts=("Skin", "Shirt", "Jeans"), hide=("hair", "brows", "eyeL", "eyeR"), strength=1.0):
    emp = bpy.data.objects.new("XrayFar", None)
    bpy.context.scene.collection.objects.link(emp)
    emp.location = (0, 0, -50)
    vals = {}
    for name in parts:
        mat = bpy.data.materials.get(name)
        if mat:
            v = M.make_xrayable(mat, emp, radius=0.01, strength=strength)
            v.outputs[0].default_value = 1.0
            vals[name] = v
    for h in hide:
        if h in man.parts:
            man.parts[h].hide_render = True
    return vals


def pinch_pose(man, f_start, f_pinch, side="R"):
    """Animate the hand from the steering wheel / lap up to the solved pinch."""
    tgt, pole, sol = character.solve_pinch(man, side)
    end = tgt.location.copy()
    wr, fi = sol["wrist"], sol["fingers"]
    start = end - sol["up"] * 0.28 + sol["fwd"] * 0.18
    tgt.location = start; tgt.keyframe_insert("location", frame=f_start)
    tgt.location = end; tgt.keyframe_insert("location", frame=f_pinch)
    man.rot(f"wrist.{side}", (0, 0, 0), f_start); man.rot(f"wrist.{side}", wr, f_pinch)
    for seg in (1, 2, 3):
        man.rot(f"finger2-{seg}.{side}", (10, 0, 0), f_start); man.rot(f"finger2-{seg}.{side}", (fi[0], 0, 0), f_pinch)
    man.rot(f"finger1-1.{side}", (0, 0, 0), f_start); man.rot(f"finger1-1.{side}", (fi[1], 0, fi[2]), f_pinch)
    man.rot(f"finger1-2.{side}", (fi[1] * 0.5, 0, 0), f_pinch)
    return sol


def car_neck(n, cue, loop_end=False):
    car = sets.car_interior(SEAT_Z, frames=(1, n), speed=14)
    man = seated_man()
    hands_on_wheel(man, car)
    emp, v, tr, sp = neck_xray(man)
    neck = man.joint_world("neck01") + Vector((0, -0.05, -0.01))
    man.turn("head", (0, 0, 1), -12)
    man.turn("neck02", (1, 0, 0), -4)
    if loop_end:
        g0 = max(2, n - 34)
        scale_window(emp, [(1, 0.01), (g0, 0.01), (n, 1.0)])
        tear_glow(tr, g0, n)
        wince(man, 1, 0.0); wince(man, n - 6, 0.8)
    else:
        scale_window(emp, [(1, 1.0), (n, 1.06)])
        tear_glow(tr, 1, 12)
        wince(man, 1, 0.8); wince(man, n, 1.0)
    studio.studio_lights(neck, scale=0.6, rim_side=1, intensity=0.85)
    p0 = neck + Vector((0.30, -0.62, 0.16))
    p1 = neck + Vector((0.17, -0.36, 0.08))
    cam, aim = studio.camera(p0, neck + Vector((0, 0, 0.03)), lens=50, fstop=2.8)
    dolly(cam, 1, p0, n, p1)


# 0:00 "This man just tore a hole in his own windpipe."
def shot01(n, cue):
    car_neck(n, cue)


# 0:03 "And all he did was hold in a sneeze."  extreme close-up, cheeks puffed, pinching, quick push in
def shot02(n, cue):
    car = sets.car_interior(SEAT_Z, frames=(1, n), speed=14)
    man = seated_man()
    hands_on_wheel(man, car, "L")
    sol = pinch_pose(man, -12, 1)  # already pinching when the shot opens
    man.shape("puff", 1.0, 1); man.shape("puff", 1.15, n)
    man.shape("squint", 0.35, 1); man.shape("squint", 0.7, n)
    man.turn("head", (1, 0, 0), 0, 1)
    nose = sol["nose"]
    studio.studio_lights(nose, scale=0.5, intensity=1.0)
    p0 = nose + Vector((0.12, -0.58, 0.0))
    p1 = nose + Vector((0.08, -0.44, -0.02))
    cam, aim = studio.camera(p0, nose + Vector((0, 0, -0.005)), lens=60, fstop=2.8)
    dolly(cam, 1, p0, n, p1)
    for f, d in ((int(n * 0.55), 0.004), (int(n * 0.8), -0.004)):
        man.loc("head", (0, 0, d * 0.2), f)  # tiny tremor


# 0:06 "He was driving, hay fever flaring, when the sneeze hit."  pollen through the window into his nose
def shot03(n, cue):
    car = sets.car_interior(SEAT_Z, frames=(1, n), speed=16)
    man = seated_man()
    hands_on_wheel(man, car)
    man.turn("head", (0, 0, 1), -6)
    nose = man.rig.matrix_world @ character.nose_tip(man)
    pts = []
    import random
    rnd = random.Random(4)
    for i in range(7):
        t = i / 6
        p = Vector((-0.75, -0.15, nose.z + 0.08)).lerp(nose + Vector((0, -0.01, -0.004)), t)
        p += Vector((0, 0.05 * math.sin(t * 6.0), 0.03 * math.sin(t * 4.0 + 1)))
        pts.append(p)
    curve = A.airway_curve("PollenPath", pts)
    pollen = M.glow("Pollen", (1.0, 0.7, 0.04), 4.0)
    A.follow_particles(curve, 46, pollen, size=0.0022, start=1, end=n, spread=0.025, seed=2, stagger=0.85, name="Pollen")
    hit = cue("sneeze", 1) or int(n * 0.78)
    man.shape("squint", 0.0, 1); man.shape("squint", 0.0, hit - 6); man.shape("squint", 0.9, hit + 2)
    man.shape("lips_press", 0.0, hit - 6); man.shape("lips_press", 0.7, hit + 2)
    man.turn("head", (1, 0, 0), 0, hit - 6)
    man.turn("head", (1, 0, 0), -9, hit + 3)
    studio.studio_lights(nose, scale=0.7, intensity=0.45)
    tgt = nose + Vector((-0.12, 0.05, -0.04))
    p0 = Vector((0.62, -0.55, nose.z + 0.02))
    p1 = Vector((0.55, -0.40, nose.z - 0.01))
    cam, aim = studio.camera(p0, tgt, lens=40, fstop=3.2)
    dolly(cam, 1, p0, n, p1)


# 0:10 "So he pinched his nose shut and clamped his mouth closed."  close-up, slow orbit
def shot04(n, cue):
    car = sets.car_interior(SEAT_Z, frames=(1, n), speed=14)
    man = seated_man()
    hands_on_wheel(man, car, "L")
    pinched = cue("pinched") or 8
    sol = pinch_pose(man, 1, max(6, pinched + 6))
    clamp = cue("clamped") or int(n * 0.5)
    man.shape("lips_press", 0.0, 1); man.shape("lips_press", 1.0, clamp + 4)
    man.shape("puff", 0.0, clamp - 2); man.shape("puff", 1.0, clamp + 8)
    man.shape("squint", 0.3, 1); man.shape("squint", 0.6, n)
    nose = sol["nose"]
    studio.studio_lights(nose, scale=0.5, intensity=1.0)
    aim_p = nose + Vector((0, 0, -0.03))
    r, h = 0.46, 0.0
    cam, aim = studio.camera(aim_p + Vector((0.2, -0.28, h)), aim_p, lens=55, fstop=3.0)
    for f in (1, n // 2, n):
        a = math.radians(-35 + 50 * (f - 1) / max(1, n - 1))
        cam.location = aim_p + Vector((r * math.sin(a), -r * math.cos(a), 0.02))
        cam.keyframe_insert("location", frame=f)


# 0:13 "A sneeze is a reflex. Air blasts upward..."  chest x-ray, lungs squeeze, blue air rushes up; camera rises
def shot05(n, cue):
    man = seated_man(rig_loc=(0, 0, SEAT_Z - 0.04))
    full_xray(man)
    tr = A.trachea(man)
    A.esophagus_and_spine(man)
    lg = A.lungs(man)
    A.ribs(man)
    tr["tear"].hide_render = True
    chest = man.joint_world("spine02") + Vector((0, -0.04, 0))
    neck = man.joint_world("neck01") + Vector((0, -0.05, 0.0))
    dark_studio(chest, scale=0.9, intensity=0.7)
    blast = cue("Air") or int(n * 0.35)
    for side in ("lungL", "lungR"):
        o = lg[side]
        s0 = o.scale.copy()
        o.scale = s0; o.keyframe_insert("scale", frame=1); o.keyframe_insert("scale", frame=blast - 4)
        o.scale = (s0.x * 0.86, s0.y * 0.86, s0.z * 0.9); o.keyframe_insert("scale", frame=blast + 6)
    air = M.glow("Air", BLUE_AIR, 3.0)
    path = [Vector((sx * 0.07, -0.01, 0.37)) for sx in (0,)] + [Vector((0, A.TRACHEA_Y + 0.006, 0.47)), Vector((0, A.TRACHEA_Y + 0.003, 0.55)),
                                                                 Vector((0, A.TRACHEA_Y, 0.62)), Vector((0, A.TRACHEA_Y - 0.005, 0.70)), Vector((0, -0.07, 0.76))]
    curve = A.airway_curve("AirUp", path, man, "spine02")
    A.follow_particles(curve, 70, air, size=0.0026, start=blast - 2, end=n, spread=0.006, seed=5, stagger=0.55, name="AirP")
    p0 = chest + Vector((0.34, -0.62, -0.06))
    p1 = neck + Vector((0.22, -0.45, 0.03))
    cam, aim = studio.camera(p0, chest, lens=45, fstop=4.0)
    dolly(cam, 1, p0, n, p1)
    aim.location = chest; aim.keyframe_insert("location", frame=1)
    aim.location = neck; aim.keyframe_insert("location", frame=n)


# 0:18 "With every exit sealed, pressure... 20 times higher"  airflow hits the sealed nose & mouth and bounces back
def shot06(n, cue):
    man = seated_man(rig_loc=(0, 0, SEAT_Z - 0.04))
    sol = pinch_pose(man, -10, 1)
    man.shape("puff", 1.0, 1); man.shape("lips_press", 0.8, 1)
    vals = full_xray(man, strength=0.9)
    tr = A.trachea(man)
    tr["tear"].hide_render = True
    A.esophagus_and_spine(man)
    neck = man.joint_world("neck01") + Vector((0, -0.05, 0.03))
    dark_studio(neck, scale=0.6, intensity=0.7)
    # airway: trachea -> throat -> splits to nose and mouth
    base_pts = [Vector((0, A.TRACHEA_Y + 0.004, 0.52)), Vector((0, A.TRACHEA_Y, 0.62)), Vector((0, A.TRACHEA_Y - 0.004, 0.69)), Vector((0, -0.05, 0.735))]
    to_nose = base_pts + [Vector((0, -0.09, 0.765)), Vector((0, -0.135, 0.770)), Vector((0, -0.155, 0.762))]
    to_mouth = base_pts + [Vector((0, -0.10, 0.742)), Vector((0, -0.14, 0.742))]
    air = M.glow("Air", BLUE_AIR, 3.0)
    sealed = cue("sealed") or int(n * 0.15)
    for i, pts in enumerate((to_nose, to_mouth)):
        c = A.airway_curve(f"Air{i}", pts, man, "neck01")
        A.follow_particles(c, 40, air, size=0.0022, start=1, end=n, spread=0.004, seed=11 + i, stagger=0.4,
                           reverse_at=(sealed + 18, 0.35), name=f"AirP{i}")
    # pressure: walls bulge and glow orange around "20 times"
    peak = cue("20") or int(n * 0.65)
    tube = tr["tube"]
    tm = bpy.data.materials["TracheaTissue"].node_tree.nodes["Principled BSDF"]
    tm.inputs["Emission Color"].default_value = (1.0, 0.35, 0.05, 1)
    for f, e, sc in ((1, 0.0, 1.0), (sealed + 10, 0.4, 1.05), (peak, 4.0, 1.28), (n, 3.0, 1.22)):
        tm.inputs["Emission Strength"].default_value = e
        tm.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
        tube.scale = (sc, sc, 1.0); tube.keyframe_insert("scale", frame=f)
    p0 = neck + Vector((0.55, -0.22, 0.04))
    p1 = neck + Vector((0.34, -0.15, 0.03))
    cam, aim = studio.camera(p0, neck, lens=50, fstop=4.0)
    dolly(cam, 1, p0, n, p1)


# 0:24 "The weakest point gave way. A 2-millimeter tear..."  macro on the rings, crash zoom into the tear
def shot07(n, cue):
    tr = A.trachea(None)
    tear = tr["tear"]
    focus = tear.location.copy()
    studio.studio_lights(focus, scale=0.15, intensity=0.45)
    bg = bpy.context.scene.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.01, 0.012, 0.02, 1)
    # tissue behind for depth
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=0.08)
    me = bpy.data.meshes.new("Tissue"); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    tis = bpy.data.objects.new("Tissue", me); bpy.context.scene.collection.objects.link(tis)
    tis.location = (0, 0.06, 0.6); tis.scale = (1.4, 0.4, 1.4)
    me.materials.append(M.principled("TissueBG", (0.12, 0.02, 0.025), rough=0.5, sss=0.5, sss_scale=0.01, bump=(30, 0.3, 3)))
    gave = cue("gave") or int(n * 0.15)
    mm = cue("2-millimeter") or int(n * 0.42)
    tear_glow(tr, gave, mm + 6, size=1.3, light=0.01)
    tear.scale = (1.0 * 1.3, 0.3, 3.4 * 1.3); tear.keyframe_insert("scale", frame=n)
    cam, aim = studio.camera(focus + Vector((0.05, -0.10, 0.015)), focus, lens=50, fstop=8.0)
    cam.data.dof.focus_object = tear
    dolly(cam, 1, focus + Vector((0.05, -0.10, 0.015)), mm - 2, focus + Vector((0.035, -0.075, 0.01)))
    cam.data.lens = 50; cam.data.keyframe_insert("lens", frame=1); cam.data.keyframe_insert("lens", frame=mm - 2)
    cam.data.lens = 70; cam.data.keyframe_insert("lens", frame=mm + 3)   # crash zoom
    cam.data.lens = 78; cam.data.keyframe_insert("lens", frame=n)
    cam.location = focus + Vector((0.03, -0.07, 0.008)); cam.keyframe_insert("location", frame=n)


# 0:29 "Air leaked out of his windpipe and spread under the skin of his neck."  blue bubbles, slow orbit
def shot08(n, cue):
    man = seated_man(rig_loc=(0, 0, SEAT_Z - 0.04))
    emp, v, tr, sp = neck_xray(man, radius=0.075)
    tear_glow(tr, 1, 6, size=1.3, light=0.04)
    neck = man.joint_world("neck01") + Vector((0, -0.05, -0.01))
    dark_studio(neck, scale=0.6, intensity=0.8)
    bubble = M.principled("Bubble", (0.3, 0.7, 1.0), rough=0.05, emission=(0.1, 0.5, 1.0), emission_strength=1.0, coat=1.0)
    origin = man.rig.matrix_world @ tr["tear"].matrix_world.translation if False else tr["tear"].matrix_world.translation
    A.bubbles_from(origin, 70, bubble, 4, n, radius=0.05, size=(0.0012, 0.0032), seed=9)
    man.shape("squint", 0.4, 1)
    aim_p = neck + Vector((0, 0, 0.0))
    r = 0.42
    cam, aim = studio.camera(aim_p + Vector((0.3, -0.3, 0.05)), aim_p, lens=55, fstop=3.2)
    for f in (1, n // 2, n):
        a = math.radians(30 - 50 * (f - 1) / max(1, n - 1))
        cam.location = aim_p + Vector((r * math.sin(a), -r * math.cos(a), 0.06))
        cam.keyframe_insert("location", frame=f)


# 0:33 "When doctors pressed on it, they could hear it crackle."  gloved fingers press the neck, blue sparkles
def shot09(n, cue):
    hosp = sets.hospital(bed_z=0.62)
    hosp["blanket"].hide_render = True
    man = seated_man(rig_loc=(0, -0.78, 0.62 + 0.02))
    man.turn("head", (0, 0, 1), 18)
    man.turn("head", (1, 0, 0), -10)
    doc = character.build(lift=False, mat_prefix="Doc", skin_tone=(0.05, 0.25, 0.75), shirt=(0.85, 0.87, 0.9), name="Doctor")
    doc.rig.location = (-0.30, -1.25, character.FOOT_Z)
    doc.rig.rotation_euler = (0, 0, math.radians(145))
    for p in ("hair", "brows", "eyeL", "eyeR"):
        doc.parts[p].hide_render = True
    glove = bpy.data.materials["DocSkin"].node_tree.nodes["Principled BSDF"]
    glove.inputs["Roughness"].default_value = 0.35
    glove.inputs["Coat Weight"].default_value = 0.6
    glove.inputs["Subsurface Weight"].default_value = 0.0
    bpy.context.view_layer.update()
    neck_side = man.rig.matrix_world @ Vector((-0.05, -0.05, 0.665))
    tgt, pole = doc.add_ik("R")
    pole.location = neck_side + Vector((-0.3, -0.3, -0.4))
    press = cue("pressed") or int(n * 0.25)
    touch = neck_side + Vector((-0.012, -0.012, 0.0))
    wrist_end = touch + Vector((-0.07, -0.10, -0.075))
    start = wrist_end + Vector((-0.12, -0.14, -0.08))
    tgt.location = wrist_end
    pole.location = wrist_end + Vector((-0.25, 0.05, -0.45))
    doc.curl_fingers("R", {1: 10, 2: 8, 3: 10, 4: 45, 5: 55})
    wr, err = character.solve_touch(doc, "R", touch, wrist_end)
    print("doctor touch error", err)
    tgt.location = start; tgt.keyframe_insert("location", frame=1)
    tgt.location = wrist_end; tgt.keyframe_insert("location", frame=press + 4)
    tgt.location = wrist_end + Vector((0.003, 0.004, 0)); tgt.keyframe_insert("location", frame=n)
    doc.rot("wrist.R", (0, 0, 0), 1); doc.rot("wrist.R", wr, press + 2)
    crackle = cue("crackle") or int(n * 0.7)
    spark = M.glow("Spark", (0.3, 0.8, 1.0), 6.0)
    import random
    rnd = random.Random(12)
    import bmesh
    for i in range(18):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.0018)
        me = bpy.data.meshes.new(f"Sp{i}"); bm.to_mesh(me); bm.free(); me.materials.append(spark)
        o = bpy.data.objects.new(f"Sp{i}", me); bpy.context.scene.collection.objects.link(o)
        f0 = press + 6 + int(rnd.uniform(0, 1) * (n - press - 12))
        if i < 8:
            f0 = crackle + rnd.randint(0, 10)
        base = neck_side + Vector((rnd.uniform(-0.02, 0.02), rnd.uniform(-0.03, 0.0), rnd.uniform(-0.02, 0.02)))
        o.location = base; o.scale = (0.01,) * 3
        o.keyframe_insert("scale", frame=f0); o.keyframe_insert("location", frame=f0)
        o.scale = (1.4,) * 3; o.keyframe_insert("scale", frame=f0 + 3)
        o.location = base + Vector((rnd.uniform(-0.01, 0.01), -0.012, rnd.uniform(0, 0.012))); o.scale = (0.01,) * 3
        o.keyframe_insert("scale", frame=f0 + 9); o.keyframe_insert("location", frame=f0 + 9)
    studio.studio_lights(neck_side, scale=0.6, intensity=0.6)
    room = bpy.data.lights.new("Room", "AREA"); room.energy = 120; room.size = 2.0; room.color = (0.9, 0.97, 1.0)
    ro = bpy.data.objects.new("Room", room); bpy.context.scene.collection.objects.link(ro); ro.location = (0, -0.5, 2.6)
    p0 = neck_side + Vector((0.20, -0.46, 0.09))
    cam, aim = studio.camera(p0, neck_side, lens=55, fstop=2.8)
    dolly(cam, 1, p0, n, neck_side + Vector((0.15, -0.37, 0.07)))


# 0:36 "He got lucky. No surgery, just two days in hospital."  in bed, neck brace, green monitor, dolly out
def shot10(n, cue):
    hosp = sets.hospital(bed_z=0.62)
    man = character.build(lift=False)
    man.rig.rotation_euler = (math.radians(-84), 0, 0)
    man.rig.location = (0, 0.82 - 1.62, 0.74)
    hosp["blanket"].hide_render = True
    man.turn("head", (1, 0, 0), 8)
    # neck brace
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=48, radius1=0.072, radius2=0.066, depth=0.075)
    me = bpy.data.meshes.new("Brace"); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    br = bpy.data.objects.new("Brace", me); bpy.context.scene.collection.objects.link(br)
    br.location = (0, -0.022, 0.675)
    so = br.modifiers.new("so", "SOLIDIFY"); so.thickness = 0.012
    br.modifiers.new("ss", "SUBSURF")
    me.materials.append(M.principled("BraceMat", (0.85, 0.82, 0.74), rough=0.6, bump=(200, 0.2, 2)))
    A.attach(br, man, "neck02")
    scr = hosp["screen"].active_material.node_tree.nodes["Scroll"]
    scr.outputs[0].default_value = 0.0; scr.outputs[0].keyframe_insert("default_value", frame=1)
    scr.outputs[0].default_value = n / 24 * 0.6; scr.outputs[0].keyframe_insert("default_value", frame=n)
    studio.linear_all(bpy.data.materials["ScreenMat"].node_tree)
    # relieved: eyes soften, slow blink
    blink = int(n * 0.45)
    man.shape("squint", 0.25, 1); man.shape("squint", 0.25, blink - 3); man.shape("squint", 1.0, blink); man.shape("squint", 0.3, blink + 4)
    bpy.context.view_layer.update()
    head = man.bone_world("head")
    studio.studio_lights(head, scale=0.8, intensity=0.5)
    room = bpy.data.lights.new("Room", "AREA"); room.energy = 180; room.size = 3.0; room.color = (0.85, 0.95, 1.0)
    ro = bpy.data.objects.new("Room", room); bpy.context.scene.collection.objects.link(ro); ro.location = (0, 0, 2.8)
    glow = bpy.data.lights.new("MonGlow", "POINT"); glow.energy = 6; glow.color = (0.3, 1.0, 0.45)
    go = bpy.data.objects.new("MonGlow", glow); bpy.context.scene.collection.objects.link(go); go.location = hosp["screen"].location + Vector((-0.1, -0.15, 0))
    face = head + Vector((0, 0.05, 0.07))
    p0 = face + Vector((0.28, -0.30, 0.30))
    p1 = face + Vector((0.85, -1.10, 0.75))
    cam, aim = studio.camera(p0, face, lens=45, fstop=3.5)
    dolly(cam, 1, p0, n, p1)
    aim.location = face; aim.keyframe_insert("location", frame=1)
    aim.location = face + Vector((0.15, -0.35, -0.10)); aim.keyframe_insert("location", frame=n)


# 0:40 "...first known case. And that same pressure can burst eardrums."  x-ray head, eardrum bulges
def shot11(n, cue):
    man = seated_man(rig_loc=(0, 0, SEAT_Z - 0.04))
    full_xray(man, strength=0.9)
    ear = A.ear(man, "R")
    A.trachea(man)["tear"].hide_render = True
    bpy.context.view_layer.update()
    drum = ear["drum"].matrix_world.translation.copy()
    head = man.bone_world("head") + Vector((0, -0.06, 0.03))
    dark_studio(head, scale=0.6, intensity=0.7)
    burst = cue("burst") or int(n * 0.7)
    d = ear["drum"]
    s0 = d.scale.copy()
    for f, k in ((1, 1.0), (burst - 8, 1.0), (burst, 2.6), (burst + 4, 2.2), (burst + 8, 3.0), (n, 3.2)):
        d.scale = (s0.x * k, s0.y, s0.z); d.keyframe_insert("scale", frame=f)
    dm = bpy.data.materials["DrumMat"].node_tree.nodes["Principled BSDF"]
    for f, e in ((1, 1.5), (burst - 6, 1.5), (burst + 2, 14.0), (n, 9.0)):
        dm.inputs["Emission Strength"].default_value = e
        dm.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
    lt = bpy.data.lights.new("DrumLight", "POINT"); lt.energy = 0.0; lt.color = (1, 0.5, 0.2); lt.shadow_soft_size = 0.005
    lo = bpy.data.objects.new("DrumLight", lt); bpy.context.scene.collection.objects.link(lo); lo.location = drum + Vector((-0.01, -0.01, 0))
    lt.keyframe_insert("energy", frame=burst - 6); lt.energy = 0.6; lt.keyframe_insert("energy", frame=burst + 2)
    # pressure particles up the eustachian tube
    air = M.glow("Air", BLUE_AIR, 3.0)
    pts = [Vector((-0.012, -0.060, 0.745)), Vector((-0.03, -0.045, 0.76)), Vector((-0.047, -0.038, 0.776))]
    c = A.airway_curve("Eust", pts, man, "head")
    A.follow_particles(c, 22, air, size=0.0012, start=burst - 24, end=n, spread=0.0015, seed=21, stagger=0.5, name="EarAir")
    p0 = drum + Vector((-0.42, -0.30, 0.05))
    p1 = drum + Vector((-0.17, -0.10, 0.015))
    cam, aim = studio.camera(p0, drum + Vector((0.02, -0.03, 0)), lens=50, fstop=3.5)
    dolly(cam, 1, p0, n, p1)
    aim.location = drum + Vector((0.02, -0.03, 0)); aim.keyframe_insert("location", frame=1)
    aim.location = drum; aim.keyframe_insert("location", frame=n)


# 0:45 "So next time a sneeze is coming... let it out. Because this man didn't."  same framing as shot 1
def shot12(n, cue):
    car_neck(n, cue, loop_end=True)


SHOTS = [shot01, shot02, shot03, shot04, shot05, shot06, shot07, shot08, shot09, shot10, shot11, shot12]
# first word of each shot's line, in script order
SHOT_FIRST_WORDS = [0, 10, 19, 29, 40, 54, 70, 82, 96, 106, 116, 130]
