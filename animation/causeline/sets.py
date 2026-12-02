"""Minimal stylized sets: car interior with a moving sunny exterior, hospital bed corner."""
from __future__ import annotations

import math
import random

import bmesh
import bpy
from mathutils import Vector

from . import materials as M


def _link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def rbox(name, size, loc, mat, bevel=0.02, rot=(0, 0, 0), seg=4):
    """Rounded box (bevelled cube)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.49), segments=seg, affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = _link(bpy.data.objects.new(name, me))
    ob.location, ob.rotation_euler = loc, [math.radians(a) for a in rot]
    ob.data.materials.append(mat)
    return ob


def torus(name, R, r, loc, rot, mat):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=64, minor_segments=16, location=loc,
                                     rotation=[math.radians(a) for a in rot])
    ob = bpy.context.active_object
    ob.name = name
    bpy.ops.object.shade_smooth()
    ob.data.materials.append(mat)
    return ob


def car_interior(seat_z=0.42, frames=(1, 200), speed=12.0, hips=Vector((0, 0.0, 0.5))):
    """Driver's seat at the origin facing -Y; driver's door/window on -X (left-hand drive).
    Returns dict of objects incl. 'wheel' (steering wheel) and 'wheel_grip' positions."""
    o = {}
    seat_m = M.principled("Seat", (0.035, 0.035, 0.04), rough=0.6, bump=(120, 0.2, 2))
    trim = M.principled("Trim", (0.07, 0.07, 0.075), rough=0.45, coat=0.2)
    dash_m = M.principled("Dash", (0.05, 0.05, 0.055), rough=0.5)
    o["cushion"] = rbox("SeatCushion", (0.52, 0.52, 0.12), (0, -0.02, seat_z - 0.06), seat_m, 0.05, rot=(-6, 0, 0))
    o["back"] = rbox("SeatBack", (0.52, 0.14, 0.72), (0, 0.27, seat_z + 0.33), seat_m, 0.06, rot=(-14, 0, 0))
    o["headrest"] = rbox("Headrest", (0.28, 0.12, 0.2), (0, 0.38, seat_z + 0.80), seat_m, 0.05, rot=(-12, 0, 0))
    o["dash"] = rbox("Dash", (1.9, 0.6, 0.25), (0.35, -0.98, seat_z + 0.32), dash_m, 0.08, rot=(-10, 0, 0))
    col = rbox("Column", (0.07, 0.35, 0.07), (0, -0.66, seat_z + 0.30), trim, 0.02, rot=(-28, 0, 0))
    o["column"] = col
    wc = Vector((0, -0.48, seat_z + 0.40))
    o["wheel"] = torus("Wheel", 0.17, 0.016, wc, (62, 0, 0), trim)
    o["hub"] = rbox("Hub", (0.11, 0.05, 0.09), wc + Vector((0, -0.01, -0.005)), trim, 0.03, rot=(-28, 0, 0))
    o["wheel_center"] = wc
    # door with window opening on -X, windshield frame
    door_m = M.principled("Door", (0.06, 0.06, 0.065), rough=0.5)
    o["door"] = rbox("Door", (0.1, 1.5, 0.55), (-0.52, -0.2, seat_z + 0.02), door_m, 0.04)
    o["pillarA"] = rbox("PillarA", (0.06, 0.07, 0.75), (-0.5, -0.88, seat_z + 0.62), trim, 0.02, rot=(-35, 0, 0))
    o["pillarB"] = rbox("PillarB", (0.06, 0.1, 0.7), (-0.5, 0.45, seat_z + 0.62), trim, 0.02)
    o["roof"] = rbox("Roof", (1.6, 1.6, 0.06), (0.3, -0.15, seat_z + 1.0), M.principled("Headliner", (0.25, 0.24, 0.22), rough=0.9), 0.03)
    # exterior: bright sky dome + sun + a stream of stylized roadside trees moving past (+Y)
    sc = bpy.context.scene
    bg = sc.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.42, 0.62, 0.95, 1)
    bg.inputs["Strength"].default_value = 0.8
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy, sun.color, sun.angle = 3.0, (1.0, 0.93, 0.8), math.radians(3)
    so = _link(bpy.data.objects.new("Sun", sun))
    so.rotation_euler = (math.radians(50), 0, math.radians(-60))
    o["sun"] = so
    ground = rbox("Ground", (60, 200, 0.1), (-30.6, 0, -0.1), M.principled("Grass", (0.12, 0.30, 0.06), rough=0.9), 0.01)
    road = rbox("Road", (7.0, 200, 0.1), (3.0, 0, -0.05), M.principled("Asphalt", (0.03, 0.03, 0.035), rough=0.8), 0.01)
    o["ground"], o["road"] = ground, road
    rnd = random.Random(7)
    leaf = M.principled("Leaf", (0.10, 0.33, 0.05), rough=0.7, sss=0.2, sss_scale=0.05)
    bark = M.principled("Bark", (0.12, 0.07, 0.04), rough=0.8)
    trees = []
    f0, f1 = frames
    span = speed * (f1 - f0) / 30.0
    for i in range(26):
        x = -rnd.uniform(3.0, 12.0)
        y = -40 + i * (span + 80) / 26
        trunk = rbox(f"Trunk{i}", (0.25, 0.25, 2.2), (x, y, 1.1), bark, 0.08)
        crown = bpy.data.objects.new(f"Crown{i}", None)
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        me = bpy.data.meshes.new(f"Crown{i}"); bm.to_mesh(me); bm.free()
        for p in me.polygons:
            p.use_smooth = True
        crown = _link(bpy.data.objects.new(f"Crown{i}", me)); crown.data.materials.append(leaf)
        s = rnd.uniform(1.2, 2.0)
        crown.scale = (s, s, s * 1.15)
        crown.location = (0, 0, 1.1 + s * 0.9)
        crown.parent = trunk
        trees.append(trunk)
        for f, dy in ((f0, 0.0), (f1, span)):
            trunk.location.y = y + dy
            trunk.keyframe_insert("location", index=1, frame=f)
        _linear(trunk)
    o["trees"] = trees
    return o


def _linear(ob):
    from .studio import linear_all
    linear_all(ob)


def hospital(bed_z=0.62):
    """Bed (mattress, pillow, blanket), heart monitor with an animated green trace, pale walls."""
    o = {}
    wall = M.principled("Wall", (0.42, 0.52, 0.55), rough=0.8)
    o["wall"] = rbox("Wall", (6, 0.1, 4), (0, 1.6, 2.0), wall, 0.01)
    o["floor"] = rbox("Floor", (6, 6, 0.1), (0, -1.4, -0.05), M.principled("Floor", (0.35, 0.36, 0.36), rough=0.35, coat=0.3), 0.01)
    frame_m = M.principled("BedFrame", (0.75, 0.76, 0.78), rough=0.3, metallic=0.6)
    sheet = M.principled("Sheet", (0.82, 0.86, 0.88), rough=0.85, bump=(40, 0.15, 3))
    o["frame"] = rbox("BedFrame", (1.0, 2.15, 0.12), (0, 0.0, bed_z - 0.2), frame_m, 0.03)
    o["mattress"] = rbox("Mattress", (0.95, 2.05, 0.18), (0, 0.0, bed_z - 0.06), sheet, 0.07)
    o["pillow"] = rbox("Pillow", (0.6, 0.38, 0.14), (0, 0.80, bed_z + 0.08), sheet, 0.07, rot=(18, 0, 0))
    o["blanket"] = rbox("Blanket", (0.98, 1.2, 0.06), (0, -0.45, bed_z + 0.18), M.principled("Blanket", (0.25, 0.42, 0.55), rough=0.9, bump=(60, 0.3, 3)), 0.03)
    # monitor
    case = M.principled("MonitorCase", (0.12, 0.12, 0.13), rough=0.4)
    o["monitor"] = rbox("Monitor", (0.42, 0.08, 0.32), (0.85, 0.95, bed_z + 0.85), case, 0.03, rot=(0, 0, -30))
    o["pole"] = rbox("Pole", (0.04, 0.04, 1.4), (0.85, 1.0, bed_z + 0.0), frame_m, 0.015)
    o["screen"] = monitor_screen((0.85, 0.95, bed_z + 0.85), -30)
    return o


def monitor_screen(loc, rot_z_deg):
    """Emissive screen with a scrolling ECG trace (shader-driven; animate node 'Scroll' value)."""
    bpy.ops.mesh.primitive_plane_add(size=1.0)
    ob = bpy.context.active_object
    ob.name = "Screen"
    ob.scale = (0.36, 0.26, 1)
    ob.rotation_euler = (math.radians(90), 0, math.radians(rot_z_deg))
    ob.location = Vector(loc) + Vector((math.sin(math.radians(rot_z_deg)) * 0.045, -math.cos(math.radians(rot_z_deg)) * 0.045, 0))
    mat = bpy.data.materials.new("ScreenMat"); mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["UV"], sep.inputs[0])
    scroll = nt.nodes.new("ShaderNodeValue"); scroll.name = "Scroll"; scroll.outputs[0].default_value = 0.0
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"
    nt.links.new(sep.outputs["X"], add.inputs[0]); nt.links.new(scroll.outputs[0], add.inputs[1])
    fr = nt.nodes.new("ShaderNodeMath"); fr.operation = "FRACT"; nt.links.new(add.outputs[0], fr.inputs[0])
    # ECG-ish: spike near phase 0.3, small bumps elsewhere -> y_target(x)
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 2.0
    nt.links.new(fr.outputs[0], mul.inputs[0])
    fr2 = nt.nodes.new("ShaderNodeMath"); fr2.operation = "FRACT"; nt.links.new(mul.outputs[0], fr2.inputs[0])
    ramp = nt.nodes.new("ShaderNodeFloatCurve")
    cv = ramp.mapping.curves[0]
    pts = [(0.0, 0.5), (0.25, 0.5), (0.3, 0.55), (0.35, 0.5), (0.42, 0.47), (0.45, 0.92), (0.48, 0.2), (0.51, 0.5), (0.65, 0.5), (0.72, 0.58), (0.8, 0.5), (1.0, 0.5)]
    cv.points[0].location = pts[0]; cv.points[1].location = pts[-1]
    for p in pts[1:-1]:
        cv.points.new(*p)
    for p in cv.points:
        p.handle_type = "VECTOR"
    ramp.mapping.update()
    nt.links.new(fr2.outputs[0], ramp.inputs["Value"])
    sub = nt.nodes.new("ShaderNodeMath"); sub.operation = "SUBTRACT"
    nt.links.new(sep.outputs["Y"], sub.inputs[0]); nt.links.new(ramp.outputs[0], sub.inputs[1])
    ab = nt.nodes.new("ShaderNodeMath"); ab.operation = "ABSOLUTE"; nt.links.new(sub.outputs[0], ab.inputs[0])
    lt = nt.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = 0.025
    nt.links.new(ab.outputs[0], lt.inputs[0])
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.2, 1.0, 0.35, 1)
    sm = nt.nodes.new("ShaderNodeMath"); sm.operation = "MULTIPLY_ADD"; sm.inputs[1].default_value = 12.0; sm.inputs[2].default_value = 0.15
    nt.links.new(lt.outputs[0], sm.inputs[0]); nt.links.new(sm.outputs[0], em.inputs["Strength"])
    out = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(em.outputs[0], out.inputs["Surface"])
    ob.data.materials.append(mat)
    return ob
