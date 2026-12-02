"""Build the channel's recurring stylized man from the MakeHuman base mesh, fully rigged.

Character = body (skin), eyes, brows, short hair, crew-neck t-shirt, jeans, shoes; every piece is
skinned to the MakeHuman default skeleton, so posing the armature moves everything together.
"""
from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import materials as M
from . import mh

FOOT_Z = 0.845  # lift so the soles sit on z=0


class Character:
    def __init__(self, rig, body, parts, base: mh.BaseMesh):
        self.rig, self.body, self.parts, self.base = rig, body, parts, base

    # ---------- posing helpers ----------
    def pb(self, name):
        return self.rig.pose.bones[name]

    def rot(self, bone, euler_deg, frame=None, mode="XYZ"):
        p = self.pb(bone)
        p.rotation_mode = mode
        p.rotation_euler = [np.radians(a) for a in euler_deg]
        if frame is not None:
            p.keyframe_insert("rotation_euler", frame=frame)

    def turn(self, bone, axis, deg, frame=None):
        """Rotate a bone about a WORLD-space axis as seen in rest pose (e.g. (1,0,0) pitches forward/back).
        Composes with any rotation already on the bone."""
        p = self.pb(bone)
        p.rotation_mode = "QUATERNION"
        rest = self.rig.data.bones[bone].matrix_local.to_3x3()
        ax = (rest.inverted() @ Vector(axis)).normalized()
        from mathutils import Quaternion
        p.rotation_quaternion = Quaternion(ax, np.radians(deg)) @ p.rotation_quaternion
        if frame is not None:
            p.keyframe_insert("rotation_quaternion", frame=frame)

    def reset(self, bone, frame=None):
        p = self.pb(bone)
        p.rotation_mode = "QUATERNION"
        p.rotation_quaternion = (1, 0, 0, 0)
        if frame is not None:
            p.keyframe_insert("rotation_quaternion", frame=frame)

    def keypose(self, bones, frame):
        for b in bones:
            p = self.pb(b)
            p.keyframe_insert("rotation_quaternion" if p.rotation_mode == "QUATERNION" else "rotation_euler", frame=frame)

    def scale(self, bone, s, frame=None):
        p = self.pb(bone)
        p.scale = (s, s, s) if np.isscalar(s) else s
        if frame is not None:
            p.keyframe_insert("scale", frame=frame)

    def loc(self, bone, xyz, frame=None):
        p = self.pb(bone)
        p.location = xyz
        if frame is not None:
            p.keyframe_insert("location", frame=frame)

    def shape(self, key, value, frame=None):
        kb = self.body.data.shape_keys.key_blocks[key]
        kb.value = value
        if frame is not None:
            kb.keyframe_insert("value", frame=frame)

    def joint_world(self, bone, end="head"):
        b = self.rig.data.bones[bone]
        return self.rig.matrix_world @ (b.head_local if end == "head" else b.tail_local)

    def bone_world(self, bone, end="head"):
        """Posed position (after current pose evaluation)."""
        pb = self.pb(bone)
        return self.rig.matrix_world @ (pb.head if end == "head" else pb.tail)

    def add_ik(self, side="R", chain=4):
        """IK on the arm: returns (hand_target_empty, elbow_pole_empty), both in world space."""
        tgt = bpy.data.objects.new(f"IK_hand.{side}", None)
        pole = bpy.data.objects.new(f"IK_pole.{side}", None)
        for o in (tgt, pole):
            bpy.context.scene.collection.objects.link(o)
            o.empty_display_size = 0.03
        tgt.location = self.joint_world(f"wrist.{side}")
        sx = -1 if side == "R" else 1
        pole.location = self.joint_world(f"lowerarm01.{side}") + Vector((sx * 0.25, 0.35, -0.1))
        c = self.pb(f"lowerarm02.{side}").constraints.new("IK")
        c.target, c.pole_target, c.chain_count = tgt, pole, chain
        c.pole_angle = np.radians(-90)
        return tgt, pole

    def curl_fingers(self, side, amounts, frame=None):
        """amounts: dict finger index (1=thumb..5) -> curl degrees applied to each segment."""
        for f, deg in amounts.items():
            for seg in (1, 2, 3):
                self.rot(f"finger{f}-{seg}.{side}", (deg if f != 1 else deg * 0.6, 0, 0), frame)


def _mesh_from(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def _sub(base: mh.BaseMesh, faces):
    """Return (local verts, remapped faces, original index array) for a face subset."""
    idx = np.array(sorted({i for f in faces for i in f}), dtype=int)
    remap = {o: n for n, o in enumerate(idx)}
    return base.verts[idx], [[remap[i] for i in f] for f in faces], idx


def _skin(ob, base: mh.BaseMesh, orig_idx, rig, rigid_bone=None):
    if rigid_bone:
        vg = ob.vertex_groups.new(name=rigid_bone)
        vg.add(list(range(len(orig_idx))), 1.0, "REPLACE")
    else:
        lookup = {o: n for n, o in enumerate(orig_idx)}
        for bone, pairs in base.weights.items():
            hits = [(lookup[i], w) for i, w in pairs if i in lookup]
            if not hits:
                continue
            vg = ob.vertex_groups.new(name=bone)
            for i, w in hits:
                vg.add([i], w, "ADD")
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig


def _build_rig(base: mh.BaseMesh):
    arm = bpy.data.armatures.new("ManRig")
    rig = bpy.data.objects.new("ManRig", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = {}
    for name, b in base.bones.items():
        eb = arm.edit_bones.new(name)
        eb.head = Vector(base.joints[b["head"]])
        eb.tail = Vector(base.joints[b["tail"]])
        if (eb.tail - eb.head).length < 1e-4:
            eb.tail = eb.head + Vector((0, 0, 0.01))
        pl = base.planes.get(b.get("rotation_plane") or "")
        if pl:
            p1, p2, p3 = (Vector(base.joints[j]) for j in pl)
            n = (p2 - p1).cross(p3 - p2)
            if n.length > 1e-6:
                eb.align_roll(n.normalized())
        ebs[name] = eb
    for name, b in base.bones.items():
        if b["parent"]:
            ebs[name].parent = ebs[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def _neckline(ob, cv):
    """Snap the collar edge onto a smooth crew-neck curve (the shell's own edge is jagged)."""
    bm = bmesh.new(); bm.from_mesh(ob.data)
    for v in bm.verts:
        if v.is_boundary and v.co.z > 0.58 and abs(v.co.x) < 0.12:
            front = max(0.0, -(v.co.y + 0.0) / 0.12)
            v.co.z = 0.632 - 0.03 * front ** 1.5
    bm.to_mesh(ob.data); bm.free()


def _cheek_puff_key(body, base: mh.BaseMesh):
    """Shape key 'puff': cheeks and lips inflate (holding air in)."""
    v = base.verts[:13380]
    me = body.data
    if not me.shape_keys:
        body.shape_key_add(name="Basis")
    sk = body.shape_key_add(name="puff")
    sk_closed = body.shape_key_add(name="squint")
    sk_wince = body.shape_key_add(name="lips_press")
    mouth = np.array([0.0, -0.150, 0.738])
    normals = np.array([vx.normal[:] for vx in me.vertices])
    for side in (-1, 1):
        c = np.array([side * 0.040, -0.120, 0.745])
        d = np.linalg.norm((v - c) * np.array([1.0, 1.4, 1.1]), axis=1)
        w = np.clip(1 - d / 0.038, 0, 1) ** 2 * (normals[:, 1] < 0.4)
        for i in np.nonzero(w)[0]:
            sk.data[i].co = Vector(v[i] + normals[i] * 0.017 * w[i])
    d = np.linalg.norm((v - mouth) * np.array([1.0, 1.0, 1.6]), axis=1)
    w = np.clip(1 - d / 0.022, 0, 1) ** 2 * (normals[:, 1] < 0)
    for i in np.nonzero(w)[0]:
        sk.data[i].co = Vector(sk.data[i].co) + Vector(normals[i] * 0.004 * w[i])
    # lips pressed: pull lips toward the mouth line and tuck them slightly in
    d = np.linalg.norm((v - mouth) * np.array([0.8, 1.0, 1.0]), axis=1)
    w = np.clip(1 - d / 0.02, 0, 1) * (normals[:, 1] < 0)
    for i in np.nonzero(w)[0]:
        t = v[i].copy()
        t[2] = t[2] + (mouth[2] - t[2]) * 0.45 * w[i]
        t[1] += 0.002 * w[i]
        sk_wince.data[i].co = Vector(t)
    for kb in (sk, sk_closed, sk_wince):
        kb.value = 0.0
        kb.slider_min, kb.slider_max = -1.0, 1.5
    # squint: eyelids close toward each eye's horizontal midline
    for side in (-1, 1):
        e = base.joints[f"eye.{'L' if side > 0 else 'R'}____head"]
        rel = v - e
        ell = (rel[:, 0] / 0.026) ** 2 + (rel[:, 2] / 0.016) ** 2
        front = rel[:, 1] < -0.004
        w = np.clip(1 - ell, 0, 1) ** 0.7 * front
        for i in np.nonzero(w)[0]:
            t = v[i].copy()
            t[2] = e[2] - 0.002 + rel[i, 2] * (1 - 0.9 * w[i])
            t[1] -= 0.002 * w[i]
            sk_closed.data[i].co = Vector(t)


def build(skin_tone=(0.56, 0.29, 0.165), shirt=(0.11, 0.12, 0.13), jeans=(0.05, 0.08, 0.15), hair=(0.05, 0.035, 0.025),
          iris=(0.20, 0.12, 0.06), name="Man", lift=True, mat_prefix="") -> Character:
    base = mh.load()
    rig = _build_rig(base)
    V = base.verts
    parts = {}

    # body
    bverts, bfaces, bidx = _sub(base, base.groups["body"])
    body = _mesh_from(name, bverts, bfaces)
    _cheek_puff_key(body, base)
    _skin(body, base, bidx, rig)
    body.data.materials.append(M.skin(name=mat_prefix + "Skin", tone=skin_tone))
    body.data.materials.append(M.principled(mat_prefix + "Shoe", (0.04, 0.04, 0.045), rough=0.35, coat=0.3))
    for p in body.data.polygons:
        if all(body.data.vertices[i].co.z < -0.715 for i in p.vertices):
            p.material_index = 1
    # hide skin under the shirt / jeans
    hidden = body.vertex_groups.new(name="covered")
    eL, eR = base.joints["upperarm02.L____tail"], base.joints["upperarm02.R____tail"]
    sL, sR = base.joints["upperarm01.L____head"], base.joints["upperarm01.R____head"]

    def sleeve_t(p):
        s, e = (sL, eL) if p[0] > 0 else (sR, eR)
        d = e - s
        return np.dot(p - s, d) / np.dot(d, d)

    def in_shirt(p, margin=0.0):
        if p[2] < 0.12 + margin or p[2] > 0.640 - margin:
            return False
        if abs(p[0]) > 0.19:
            return sleeve_t(p) < 0.42 - margin * 4
        return True

    def in_jeans(p, margin=0.0):
        return -0.755 + margin < p[2] < 0.165 - margin

    cov = [i for i in range(len(bverts)) if (in_shirt(bverts[i], 0.018) and bverts[i][2] < 0.585) or in_jeans(bverts[i], 0.02)]
    hidden.add(cov, 1.0, "REPLACE")
    mask = body.modifiers.new("HideCovered", "MASK")
    mask.vertex_group, mask.invert_vertex_group = "covered", True
    body.modifiers.move(len(body.modifiers) - 1, 0)
    sub = body.modifiers.new("Subsurf", "SUBSURF"); sub.levels, sub.render_levels = 1, 2
    parts["body"] = body

    # clothes from the "tights" helper shell
    tights = base.groups["helper-tights"]
    for cname, pred, color, thick, rough in [
        ("Shirt", lambda p: in_shirt(p), shirt, 0.006, 0.8),
        ("Jeans", lambda p: in_jeans(p), jeans, 0.007, 0.75),
    ]:
        faces = [f for f in tights if all(pred(V[i]) for i in f)]
        cv, cf, ci = _sub(base, faces)
        ob = _mesh_from(mat_prefix + cname, cv, cf)
        if cname == "Shirt":
            _neckline(ob, cv)
        _skin(ob, base, ci, rig)
        so = ob.modifiers.new("Solid", "SOLIDIFY"); so.thickness, so.offset = thick, 1.0
        ss = ob.modifiers.new("Subsurf", "SUBSURF"); ss.levels, ss.render_levels = 1, 2
        ob.data.materials.append(M.principled(mat_prefix + cname, color, rough=rough, sss=0.0, bump=(180.0, 0.15, 2.0)))
        parts[cname.lower()] = ob

    # short clay-style hair: scalp skin above the hairline, lifted off the head
    ez = base.joints["eye.L____head"][2]
    bf_all = base.groups["body"]

    def scalp(c):
        x, y, z = c
        ax = abs(x)
        hairline = ez + 0.072 - 0.25 * max(0.0, ax - 0.035)        # forehead line, receding to the temples
        if y < -0.085:                                              # front of head
            return z > hairline
        if y < 0.0:                                                 # sides: sideburn down to mid-ear
            return z > ez + 0.012 - 0.18 * max(0.0, -0.05 - y) and not (ax > 0.07 and z < ez + 0.03 and y > -0.045)
        return z > ez - 0.045 + 0.25 * max(0.0, ax - 0.04)          # back: down to the nape
    hfaces = [f for f in bf_all if scalp(V[f].mean(axis=0)) and V[f].mean(axis=0)[2] > ez - 0.07]
    hv, hf, hi = _sub(base, hfaces)
    hair_ob = _mesh_from("Hair", hv, hf)
    _skin(hair_ob, base, hi, rig)
    sm = hair_ob.modifiers.new("Smooth", "LAPLACIANSMOOTH"); sm.iterations, sm.lambda_factor, sm.lambda_border = 6, 0.0, 0.6
    so = hair_ob.modifiers.new("Solid", "SOLIDIFY"); so.thickness, so.offset = 0.009, 1.0
    so.use_rim = True
    ss = hair_ob.modifiers.new("Subsurf", "SUBSURF"); ss.levels, ss.render_levels = 2, 2
    hair_ob.data.materials.append(M.principled(mat_prefix + "Hair", hair, rough=0.6, bump=(250.0, 0.35, 2.0), coat=0.15))
    parts["hair"] = hair_ob

    # eyebrows: thin strip of forehead skin above each eye, lifted off the face
    brow_faces = []
    for f in base.groups["body"]:
        c = V[f].mean(axis=0)
        for side in (-1, 1):
            e = base.joints[f"eye.{'L' if side > 0 else 'R'}____head"]
            dx = (c[0] - e[0]) * side
            top = e[2] + 0.0185 + 0.004 * np.cos(np.clip(dx / 0.03, -1.5, 1.5))
            if -0.014 < dx < 0.025 and top - 0.0042 < c[2] < top and c[1] < e[1] - 0.005:
                brow_faces.append(f)
    if brow_faces:
        bv, bf, bi = _sub(base, brow_faces)
        brows = _mesh_from("Brows", bv, bf)
        _skin(brows, base, bi, rig)
        sm = brows.modifiers.new("Smooth", "LAPLACIANSMOOTH"); sm.iterations, sm.lambda_factor, sm.lambda_border = 8, 0.0, 0.8
        so = brows.modifiers.new("Solid", "SOLIDIFY"); so.thickness, so.offset = 0.0018, 1.0
        brows.modifiers.new("Subsurf", "SUBSURF")
        brows.data.materials.append(M.principled(mat_prefix + "Brow", hair, rough=0.8))
        parts["brows"] = brows

    # eyeballs: spheres skinned rigidly to the eye bones
    for side in ("L", "R"):
        hv = V[base.group_verts(f"helper-{side.lower()}-eye")]
        ctr, rad = base.joints[f"eye.{side}____head"], (hv[:, 0].max() - hv[:, 0].min()) / 2 * 0.98
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=rad)
        me = bpy.data.meshes.new(f"Eye.{side}")
        bm.to_mesh(me); bm.free()
        for p in me.polygons:
            p.use_smooth = True
        ob = bpy.data.objects.new(f"Eye.{side}", me)
        bpy.context.scene.collection.objects.link(ob)
        me.transform(Matrix.Translation(Vector(ctr)))
        # object origin stays at world origin; shader uses object coords, so recenter via origin
        ob.data.transform(Matrix.Translation(-Vector(ctr)))
        ob.location = Vector(ctr)
        ob.data.materials.append(M.eye(name=mat_prefix + "Eye", iris=iris))
        ob.parent = rig
        ob.parent_type = "BONE"
        ob.parent_bone = f"eye.{side}"
        bpy.context.view_layer.update()
        ob.matrix_world = Matrix.Translation(Vector(ctr))
        parts[f"eye{side}"] = ob

    if lift:
        rig.location.z = FOOT_Z
    for ob in parts.values():
        if ob.parent is None:
            ob.parent = rig
    bpy.context.view_layer.update()
    return Character(rig, body, parts, base)


def nose_tip(man):
    """World position of the nose tip (rest-pose vertex, mapped through the rig object)."""
    V = man.base.verts[:13380]
    sel = np.nonzero((abs(V[:, 0]) < 0.01) & (V[:, 2] > 0.73) & (V[:, 2] < 0.80))[0]
    return Vector(V[sel[V[sel, 1].argmin()]])


def _posed_world_vertex(man, idx):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = man.body.evaluated_get(dg)
    me = ev.to_mesh()
    co = man.body.matrix_world @ me.vertices[idx].co
    ev.to_mesh_clear()
    return co


def solve_pinch(man, side="R", iters=60, frame=None):
    """Place an IK'd hand so thumb and index tips pinch the nose. Returns (target_empty, pole, solution dict).
    Works on the current pose (head/neck rotations are respected)."""
    tgt, pole = man.add_ik(side, chain=4)
    sx = -1 if side == "R" else 1
    bpy.context.view_layer.update()
    # nose in posed world space: track the head bone
    hb = man.pb("head")
    rest_head = man.rig.data.bones["head"].matrix_local
    nose_rest = nose_tip(man)
    nose = man.rig.matrix_world @ (hb.matrix @ rest_head.inverted() @ nose_rest)
    head_rot = (man.rig.matrix_world.to_3x3() @ hb.matrix.to_3x3() @ rest_head.to_3x3().inverted())
    side_vec = head_rot @ Vector((1, 0, 0))
    fwd = head_rot @ Vector((0, -1, 0))
    up = head_rot @ Vector((0, 0, 1))
    goal_thumb = nose - side_vec * sx * -0.012 + fwd * -0.006 + up * 0.004   # thumb on the hand's own side
    goal_index = nose + side_vec * sx * -0.012 + fwd * -0.006 + up * 0.004
    pole.location = nose + side_vec * sx * 0.45 + fwd * 0.15 - up * 0.45
    man.curl_fingers(side, {1: 15, 2: 30, 3: 70, 4: 72, 5: 72})
    x = np.array([*(nose + fwd * 0.07 - up * 0.10 + side_vec * sx * 0.03), 0.0, 0.0, 0.0, 30.0, 0.0, 0.0])

    def apply(x):
        tgt.location = Vector(x[:3])
        man.rot(f"wrist.{side}", tuple(x[3:6]))
        for seg in (1, 2, 3):
            man.rot(f"finger2-{seg}.{side}", (x[6], 0, 0))
        man.rot(f"finger1-1.{side}", (x[7], 0, x[8]))
        man.rot(f"finger1-2.{side}", (x[7] * 0.5, 0, 0))
        bpy.context.view_layer.update()

    def cost(x):
        apply(x)
        th = man.bone_world(f"finger1-3.{side}", "tail")
        ix = man.bone_world(f"finger2-3.{side}", "tail")
        wr = man.bone_world(f"wrist.{side}", "head")
        c = (th - goal_thumb).length_squared + (ix - goal_index).length_squared
        c += 1e-6 * (max(0.0, abs(x[6] - 45) - 45) ** 2 + max(0.0, abs(x[7]) - 50) ** 2 + max(0.0, abs(x[8]) - 50) ** 2)
        # keep the wrist below and in front of the nose, palm toward the face
        c += 0.2 * max(0.0, (wr - nose).dot(up) + 0.06) ** 2 + 0.2 * max(0.0, 0.04 - (wr - nose).dot(fwd)) ** 2
        return c

    def descend(x, iters):
        steps = np.array([0.02, 0.02, 0.02, 20.0, 20.0, 20.0, 15.0, 15.0, 15.0])
        best = cost(x)
        for _ in range(iters):
            improved = False
            for k in range(9):
                for d in (1, -1):
                    y = x.copy(); y[k] += d * steps[k]
                    c = cost(y)
                    if c < best:
                        best, x, improved = c, y, True
            if not improved:
                steps *= 0.6
                if steps[0] < 2e-4:
                    break
        return best, x

    starts = [np.array([*x[:3], a, b, c, 30.0, 0.0, 0.0]) for a in (-70, 0, 70) for b in (-70, 0, 70) for c in (-70, 0, 70)]
    scored = sorted(((cost(s0), i) for i, s0 in enumerate(starts)))[:6]
    best, x = min((descend(starts[i], iters) for _, i in scored), key=lambda r: r[0])
    apply(x)
    return tgt, pole, {"target": Vector(x[:3]), "wrist": tuple(x[3:6]), "fingers": tuple(x[6:9]), "err": math.sqrt(best), "nose": nose, "fwd": fwd, "up": up}


def solve_touch(man, side, point, wrist_pos, iters=40):
    """Rotate the wrist (IK already placing it at wrist_pos) so the index/middle fingertips touch `point`."""
    point = Vector(point)

    def cost(x):
        man.rot(f"wrist.{side}", tuple(x))
        bpy.context.view_layer.update()
        a = man.bone_world(f"finger2-3.{side}", "tail")
        b = man.bone_world(f"finger3-3.{side}", "tail")
        return ((a + b) / 2 - point).length_squared

    best_x, best = None, float("inf")
    for a in (-60, 0, 60):
        for b in (-60, 0, 60):
            for c in (-60, 0, 60):
                x = np.array([a, b, c], dtype=float)
                cc = cost(x)
                if cc < best:
                    best, best_x = cc, x
    x, step = best_x, 15.0
    for _ in range(iters):
        improved = False
        for k in range(3):
            for d in (1, -1):
                y = x.copy(); y[k] += d * step
                cc = cost(y)
                if cc < best:
                    best, x, improved = cc, y, True
        if not improved:
            step *= 0.6
            if step < 0.3:
                break
    cost(x)
    return tuple(x), math.sqrt(best)
