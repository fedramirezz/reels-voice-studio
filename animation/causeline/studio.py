"""Scene, render settings, studio lighting, backdrop and camera helpers for 9:16 shorts."""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Vector

from . import materials as M

FPS = 30


def new_scene(res=(1080, 1920), pct=100, samples=48, fps=FPS):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.03
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 4
    sc.cycles.transparent_max_bounces = 10
    sc.cycles.use_fast_gi = True
    sc.cycles.ao_bounces_render = 1
    sc.cycles.blur_glossy = 1.0
    sc.cycles.sample_clamp_indirect = 8.0
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = pct
    sc.render.fps = fps
    sc.render.use_persistent_data = True
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.012, 0.013, 0.016, 1)
    bg.inputs["Strength"].default_value = 1.0
    sc.world = world
    world.light_settings.distance = 1.5
    return sc


def area_light(name, loc, target, energy, color=(1, 1, 1), size=1.0, shape="RECTANGLE", size_y=None, spread=180):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.color, ld.shape, ld.size = energy, color, shape, size
    ld.spread = math.radians(spread)
    if size_y:
        ld.size_y = size_y
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    look_at(ob, target)
    return ob


def look_at(ob, target):
    d = Vector(target) - Vector(ob.location)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def studio_lights(target, scale=1.0, key=(1.0, 0.86, 0.72), rim=(0.55, 0.78, 1.0), rim_side=1, intensity=1.0):
    """Warm soft key front-left, strong cool rim from behind, faint fill; scale = subject size in m."""
    t = Vector(target)
    s = scale
    area_light("Key", t + Vector((-1.6, -2.0, 1.2)) * s, t, 70 * s * s * intensity, key, size=1.6 * s)
    area_light("Rim", t + Vector((1.3 * rim_side, 2.3, 1.0)) * s, t, 75 * s * s * intensity, rim, size=0.5 * s, size_y=1.6 * s, spread=60)
    area_light("Rim2", t + Vector((-1.2 * rim_side, 2.3, 0.6)) * s, t, 40 * s * s * intensity, rim, size=0.4 * s, size_y=1.2 * s, spread=60)
    area_light("Fill", t + Vector((1.8, -1.6, -0.2)) * s, t, 10 * s * s * intensity, (0.8, 0.85, 1.0), size=2.0 * s)


def cyclorama(width=8.0, depth=6.0, height=5.0, radius=1.2, y_back=2.0, z=0.0, mat=None):
    """Seamless floor-to-wall backdrop curving up behind the subject."""
    bm = bmesh.new()
    y0 = y_back - radius
    prof = [(-depth + i * (y0 + depth) / 8, z) for i in range(9)]
    prof += [(y0 + radius * math.sin(i / 12 * math.pi / 2), z + radius - radius * math.cos(i / 12 * math.pi / 2)) for i in range(1, 13)]
    prof += [(y_back, z + radius + (height - radius) * i / 4) for i in range(1, 5)]
    cols = 8
    verts = []
    for py, pz in prof:
        verts.append([bm.verts.new((-width / 2 + width * xi / cols, py, pz)) for xi in range(cols + 1)])
    for r in range(len(verts) - 1):
        for c in range(cols):
            bm.faces.new((verts[r][c], verts[r][c + 1], verts[r + 1][c + 1], verts[r + 1][c]))
    me = bpy.data.meshes.new("Cyc")
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new("Cyc", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat or M.backdrop())
    return ob


def camera(loc, target, lens=85, fstop=2.8, focus=None, name="Cam", sensor=36):
    cd = bpy.data.cameras.new(name)
    cd.lens, cd.sensor_width, cd.sensor_fit = lens, sensor, "VERTICAL"
    cd.dof.use_dof = fstop is not None
    if fstop:
        cd.dof.aperture_fstop = fstop
    cd.clip_start = 0.005
    ob = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    look_at(ob, target)
    bpy.context.scene.camera = ob
    tgt = bpy.data.objects.new(name + "_aim", None)
    bpy.context.scene.collection.objects.link(tgt)
    tgt.location = target
    c = ob.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
    cd.dof.focus_object = focus or tgt
    return ob, tgt


def key(ob, path, frame, value=None, interp="BEZIER"):
    if value is not None:
        setattr(ob, path, value)
    ob.keyframe_insert(path, frame=frame)
    ad = ob.animation_data
    if ad and ad.action:
        for fc in _fcurves(ad.action):
            if fc.data_path == path:
                for kp in fc.keyframe_points:
                    kp.interpolation = interp


def _fcurves(action):
    if hasattr(action, "fcurves") and action.fcurves is not None:
        try:
            return list(action.fcurves)
        except TypeError:
            pass
    out = []
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


def ease_all(ob, ease="EASE_IN_OUT"):
    ad = ob.animation_data
    if ad and ad.action:
        for fc in _fcurves(ad.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.easing = "AUTO"


def linear_all(ob):
    ad = ob.animation_data
    if ad and ad.action:
        for fc in _fcurves(ad.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def render(path_prefix, start, end):
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = start, end
    sc.render.filepath = path_prefix
    bpy.ops.render.render(animation=True)


def still(path, frame):
    sc = bpy.context.scene
    sc.frame_set(frame)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
