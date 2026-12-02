"""Stylized anatomy for x-ray cutaways: windpipe with cartilage rings, larynx, spine, lungs, airway
paths, ear canal and eardrum, plus particle helpers (airflow, bubbles, sparkles).

Everything is built in the MakeHuman rest coordinates (metres, before the character is lifted) and
then parented to a rig bone, so it follows the character's pose.
"""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import materials as M
from .character import FOOT_Z


def _link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _obj(name, bm, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = _link(bpy.data.objects.new(name, me))
    if mat:
        ob.data.materials.append(mat)
    return ob


def attach(ob, man, bone):
    """Parent to a bone, keeping the object's current (rest) world placement."""
    if man is None:
        return ob
    rig = man.rig
    prev = rig.data.pose_position
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    mw = rig.matrix_world @ ob.matrix_world  # rest coords are in the rig's object space
    ob.parent, ob.parent_type, ob.parent_bone = rig, "BONE", bone
    bpy.context.view_layer.update()
    ob.matrix_world = mw
    rig.data.pose_position = prev
    bpy.context.view_layer.update()
    return ob


def tube_mesh(points, radii, segs=24):
    """Generalized cylinder through points (list of Vector) with per-point radius."""
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(points):
        t = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        a = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 1, 0))
        u = t.cross(a).normalized(); v = t.cross(u).normalized()
        r = radii[i] if hasattr(radii, "__len__") else radii
        rings.append([bm.verts.new(p + (u * math.cos(2 * math.pi * k / segs) + v * math.sin(2 * math.pi * k / segs)) * r) for k in range(segs)])
    for a, b in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    return bm


# ---------------------------------------------------------------- neck & chest
TRACHEA_Y = -0.058
TRACHEA_TOP = 0.668
TRACHEA_BOTTOM = 0.50
TRACHEA_R = 0.0105


def trachea(man=None, rings=11, tear_z=0.637):
    """Windpipe: translucent pink tube + glossy C-shaped cartilage rings, open at the back."""
    objs = {}
    pts = [Vector((0, TRACHEA_Y + 0.004 * (1 - i / 10), TRACHEA_BOTTOM + (TRACHEA_TOP - TRACHEA_BOTTOM) * i / 10)) for i in range(11)]
    tube = _obj("Trachea", tube_mesh(pts, TRACHEA_R * 0.94, 32),
                M.principled("TracheaTissue", (0.75, 0.25, 0.28), rough=0.35, sss=0.6, sss_radius=(1, 0.3, 0.3), sss_scale=0.004, coat=0.5))
    objs["tube"] = tube
    ring_mat = M.principled("Cartilage", (0.85, 0.80, 0.72), rough=0.3, sss=0.5, sss_radius=(1, 0.8, 0.6), sss_scale=0.003, coat=0.6)
    for i in range(rings):
        z = TRACHEA_BOTTOM + 0.008 + (TRACHEA_TOP - TRACHEA_BOTTOM - 0.016) * i / (rings - 1)
        bm = bmesh.new()
        # C-ring: 300 degrees, open at the back (+Y)
        n, segs = 40, 12
        rr = 0.0022
        verts = []
        for k in range(n + 1):
            a = math.radians(120 + 300 * k / n)
            c = Vector((math.cos(a) * TRACHEA_R, math.sin(a) * TRACHEA_R, 0))
            radial = Vector((math.cos(a), math.sin(a), 0))
            ring = [bm.verts.new(c + radial * math.cos(2 * math.pi * s / segs) * rr * 0.8 + Vector((0, 0, math.sin(2 * math.pi * s / segs) * rr * 1.4))) for s in range(segs)]
            verts.append(ring)
        for a, b in zip(verts, verts[1:]):
            for s in range(segs):
                bm.faces.new((a[s], a[(s + 1) % segs], b[(s + 1) % segs], b[s]))
        ob = _obj(f"Ring{i}", bm, ring_mat)
        ob.location = (0, TRACHEA_Y + 0.004 * (1 - (z - TRACHEA_BOTTOM) / (TRACHEA_TOP - TRACHEA_BOTTOM)), z)
        ob.parent = tube
        objs[f"ring{i}"] = ob
    # larynx (Adam's apple shield) on top
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=0.016)
    lar = _obj("Larynx", bm, ring_mat)
    lar.scale = (1.0, 0.75, 1.25)
    lar.location = (0, TRACHEA_Y - 0.004, TRACHEA_TOP + 0.014)
    lar.parent = tube
    objs["larynx"] = lar
    # the tear: thin glowing slit on the front of the tube
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.001)
    tear = _obj("Tear", bm, M.tear_slit())
    tear.location = (0.002, TRACHEA_Y - TRACHEA_R * 0.96, tear_z)
    tear.scale = (0.2, 0.6, 2.0)
    tear.parent = tube
    objs["tear"] = tear
    lt = bpy.data.lights.new("TearLight", "POINT")
    lt.energy, lt.color, lt.shadow_soft_size = 0.0, (1, 0.1, 0.05), 0.002
    lo = _link(bpy.data.objects.new("TearLight", lt))
    lo.location = tear.location + Vector((0, -0.006, 0))
    lo.parent = tube
    objs["tear_light"] = lo
    attach(tube, man, "neck01")
    return objs


def esophagus_and_spine(man=None):
    objs = {}
    pts = [Vector((0, -0.036, 0.48 + 0.26 * i / 10)) for i in range(11)]
    objs["esophagus"] = attach(_obj("Esophagus", tube_mesh(pts, 0.007, 20),
                                    M.principled("Esoph", (0.65, 0.28, 0.25), rough=0.4, sss=0.5, sss_scale=0.003)), man, "neck01")
    bone_mat = M.principled("Bone", (0.88, 0.84, 0.76), rough=0.4, sss=0.3, sss_scale=0.003, coat=0.2)
    for i in range(9):
        z = 0.56 + i * 0.022
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=2, use_grid_fill=True)
        bmesh.ops.bevel(bm, geom=bm.verts, offset=0.3, segments=3, affect="VERTICES") if False else None
        ob = _obj(f"Vert{i}", bm, bone_mat)
        ob.scale = (0.028, 0.022, 0.013)
        ob.location = (0, 0.005 + 0.004 * math.sin(i * 0.4), z)
        ss = ob.modifiers.new("ss", "SUBSURF"); ss.levels = ss.render_levels = 2
        attach(ob, man, "neck01" if z > 0.66 else "spine01")
        objs[f"vert{i}"] = ob
    return objs


def lungs(man=None):
    objs = {}
    mat = M.principled("Lung", (0.85, 0.36, 0.38), rough=0.45, sss=0.7, sss_radius=(1, 0.3, 0.3), sss_scale=0.01, bump=(60.0, 0.15, 3.0))
    for side in (-1, 1):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)
        for v in bm.verts:
            v.co.x *= 1.0 - 0.35 * max(0, -side * v.co.x)  # flatten the inner (heart) side
            v.co.z *= 1.0 + 0.25 * max(0, -v.co.z)
        ob = _obj(f"Lung{'L' if side > 0 else 'R'}", bm, mat)
        ob.scale = (0.065, 0.075, 0.13)
        ob.location = (side * 0.075, -0.005, 0.40)
        attach(ob, man, "spine02")
        objs["lungL" if side > 0 else "lungR"] = ob
    # bronchi: trachea splits into two tubes into the lungs
    tm = M.principled("Bronchus", (0.85, 0.80, 0.72), rough=0.3, sss=0.4, sss_scale=0.003, coat=0.4)
    for side in (-1, 1):
        pts = [Vector((0, TRACHEA_Y + 0.004, TRACHEA_BOTTOM + 0.005)), Vector((side * 0.02, TRACHEA_Y + 0.008, 0.47)),
               Vector((side * 0.05, TRACHEA_Y + 0.02, 0.44)), Vector((side * 0.065, -0.015, 0.41))]
        objs[f"bronchus{side}"] = attach(_obj(f"Bronchus{side}", tube_mesh(pts, [0.0085, 0.008, 0.0065, 0.005], 20), tm), man, "spine02")
    return objs


def ribs(man=None, n=7):
    """Glassy rib cage for torso x-rays."""
    mat = M.principled("Rib", (0.9, 0.86, 0.78), rough=0.35, sss=0.3, sss_scale=0.003, coat=0.3)
    objs = {}
    for i in range(n):
        z = 0.58 - i * 0.042
        w = 0.12 + 0.012 * min(i, 4)
        d = 0.10 + 0.006 * min(i, 4)
        for side in (-1, 1):
            pts = []
            for k in range(14):
                a = math.radians(-80 + 150 * k / 13)  # from spine (back) around the side to the front
                pts.append(Vector((side * w * math.cos(a) * 0.95, 0.02 - d * (math.sin(a) + 1) * 0.55, z - 0.03 * k / 13)))
            ob = _obj(f"Rib{i}{side}", tube_mesh(pts, 0.0045, 10), mat)
            attach(ob, man, "spine02" if z > 0.4 else "spine03")
            objs[f"rib{i}{side}"] = ob
    return objs


def skull_shell(man, inset=0.006, mat=None):
    """Bone-coloured inner shell of the head (skin pushed inward) for x-ray head shots."""
    src = man.body
    me = src.data
    bm = bmesh.new()
    bm.from_mesh(me)
    keep = {v for v in bm.verts if v.co.z > 0.70 and not (v.co.y < -0.10 and v.co.z < 0.76 and abs(v.co.x) < 0.04)}
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in keep], context="VERTS")
    for v in bm.verts:
        v.co -= v.normal * inset
    ob = _obj("Skull", bm, mat or M.principled("SkullBone", (0.9, 0.86, 0.78), rough=0.4, sss=0.2, sss_scale=0.003, alpha=1.0))
    for vg in src.vertex_groups:
        ob.vertex_groups.new(name=vg.name)
    vg = ob.vertex_groups.get("head") or ob.vertex_groups.new(name="head")
    vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    mod = ob.modifiers.new("Armature", "ARMATURE"); mod.object = man.rig
    ss = ob.modifiers.new("ss", "SUBSURF"); ss.levels = ss.render_levels = 1
    ob.parent = man.rig
    return ob


def airway_curve(name, pts, man=None, bone="neck01"):
    """A path the airflow particles follow (no render geometry)."""
    cd = bpy.data.curves.new(name, "CURVE")
    cd.dimensions = "3D"
    sp = cd.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (*c, 1)
    cd.use_path = True
    ob = _link(bpy.data.objects.new(name, cd))
    attach(ob, man, bone)
    return ob


def follow_particles(curve, n, mat, size=0.0025, start=1, end=60, spread=0.004, seed=1, offsets=(0.0, 1.0), stagger=0.6,
                     reverse_at=None, name="P"):
    """n small spheres flowing along curve: each one's path offset goes offsets[0]->offsets[1] over its life.
    reverse_at=(frame, back_to) bounces them back (pressure reflection)."""
    rnd = random.Random(seed)
    obs = []
    bm0 = bmesh.new()
    bmesh.ops.create_uvsphere(bm0, u_segments=10, v_segments=6, radius=size)
    me = bpy.data.meshes.new(name + "_mesh")
    bm0.to_mesh(me); bm0.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    dur = end - start
    for i in range(n):
        ob = _link(bpy.data.objects.new(f"{name}{i}", me))
        ob.location = (rnd.uniform(-spread, spread), rnd.uniform(-spread, spread), rnd.uniform(-spread, spread))
        s = rnd.uniform(0.6, 1.3)
        ob.scale = (s, s, s)
        c = ob.constraints.new("FOLLOW_PATH")
        c.target, c.use_fixed_location = curve, True
        f0 = start + int(rnd.uniform(0, stagger) * dur)
        life = max(6, int(dur * rnd.uniform(0.45, 0.8)))
        c.offset_factor = offsets[0]; c.keyframe_insert("offset_factor", frame=f0)
        if reverse_at:
            fr, back = reverse_at
            c.offset_factor = offsets[1] - rnd.uniform(0, 0.08); c.keyframe_insert("offset_factor", frame=max(f0 + 4, fr + rnd.randint(-3, 3)))
            c.offset_factor = back + rnd.uniform(0, 0.15); c.keyframe_insert("offset_factor", frame=end)
        else:
            c.offset_factor = offsets[1]; c.keyframe_insert("offset_factor", frame=f0 + life)
            # loop: respawn
            if f0 + life < end:
                c.offset_factor = offsets[0]; c.keyframe_insert("offset_factor", frame=f0 + life + 1)
                c.offset_factor = offsets[1]; c.keyframe_insert("offset_factor", frame=min(end + 30, f0 + 2 * life + 1))
        ob.hide_render = True; ob.keyframe_insert("hide_render", frame=start)
        ob.hide_render = False; ob.keyframe_insert("hide_render", frame=f0)
        obs.append(ob)
    return obs


def bubbles_from(origin, n, mat, frame0, frame1, radius=0.03, size=(0.0012, 0.003), seed=3, flatten_z=1.6, name="Bub"):
    """Bubbles seeping out of a point and spreading through surrounding tissue."""
    rnd = random.Random(seed)
    obs = []
    for i in range(n):
        bm = bmesh.new()
        r = rnd.uniform(*size)
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=r)
        ob = _obj(f"{name}{i}", bm, mat)
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 0.35), rnd.uniform(-1, 1) * flatten_z)).normalized()
        dist = radius * rnd.uniform(0.3, 1.0)
        t0 = frame0 + int((frame1 - frame0) * 0.7 * i / n)
        ob.location = origin; ob.scale = (0.01, 0.01, 0.01)
        ob.keyframe_insert("location", frame=t0); ob.keyframe_insert("scale", frame=t0)
        ob.location = origin + d * dist * 0.4; ob.scale = (1, 1, 1)
        ob.keyframe_insert("location", frame=t0 + 8); ob.keyframe_insert("scale", frame=t0 + 8)
        ob.location = origin + d * dist
        ob.keyframe_insert("location", frame=frame1)
        obs.append(ob)
    return obs


# ---------------------------------------------------------------- ear
def ear(man, side="R"):
    """Ear canal, eardrum (with a 'bulge' scale to animate) and a cochlea spiral, inside the head."""
    sx = 1 if side == "L" else -1
    objs = {}
    outer = Vector((sx * 0.072, -0.040, 0.783))
    drum = Vector((sx * 0.050, -0.038, 0.780))
    pts = [outer.lerp(drum, t) + Vector((0, 0.004 * math.sin(t * math.pi), 0.002 * math.sin(t * math.pi))) for t in [i / 8 for i in range(9)]]
    objs["canal"] = attach(_obj("EarCanal", tube_mesh(pts, [0.0045 - 0.001 * i / 8 for i in range(9)], 20),
                                M.principled("Canal", (0.8, 0.35, 0.32), rough=0.4, sss=0.5, sss_scale=0.003)), man, "head")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=0.0042)
    dr = _obj("Eardrum", bm, M.principled("DrumMat", (1.0, 0.75, 0.55), rough=0.3, sss=0.5, sss_scale=0.002,
                                         emission=(1.0, 0.55, 0.25), emission_strength=2.0))
    dr.scale = (0.18, 1.0, 1.0)
    dr.location = drum
    objs["drum"] = attach(dr, man, "head")
    # cochlea: small glowing spiral
    pts = []
    for k in range(40):
        a = k / 39 * 2.6 * 2 * math.pi
        r = 0.0045 * (1 - k / 48)
        pts.append(Vector((sx * 0.040, -0.030 + r * math.cos(a), 0.778 + r * math.sin(a))) + Vector((sx * 0.0001 * k, 0, 0)))
    objs["cochlea"] = attach(_obj("Cochlea", tube_mesh(pts, [0.0016 * (1 - k / 55) for k in range(40)], 10),
                                  M.principled("CochMat", (0.95, 0.85, 0.6), rough=0.3, coat=0.5)), man, "head")
    # eustachian tube toward the throat
    pts = [drum + Vector((-sx * 0.003, 0.0, -0.004)), Vector((sx * 0.03, -0.045, 0.76)), Vector((sx * 0.012, -0.060, 0.745))]
    objs["eust"] = attach(_obj("Eustachian", tube_mesh(pts, 0.0015, 10),
                               M.principled("EustMat", (0.85, 0.4, 0.35), rough=0.4, sss=0.4, sss_scale=0.002)), man, "head")
    return objs
