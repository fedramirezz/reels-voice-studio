"""Shaders for the channel look: soft clay skin with subsurface, glossy eyes, x-ray glass, glows."""
from __future__ import annotations

import bpy


def _new(name: str):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat, None
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return mat, nt


def _out(nt, shader):
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(shader.outputs[0], out.inputs["Surface"])
    return out


def _bump(nt, bsdf, scale=60.0, strength=0.08, detail=4.0):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return noise


def principled(name, color, rough=0.5, sss=0.0, sss_radius=(1.0, 0.35, 0.2), sss_scale=0.012, coat=0.0,
               metallic=0.0, bump=None, emission=None, emission_strength=0.0, alpha=1.0, transmission=0.0, ior=1.45):
    mat, nt = _new(name)
    if nt is None:
        return mat
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["IOR"].default_value = ior
    if sss:
        b.subsurface_method = "BURLEY"
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = sss_radius
        b.inputs["Subsurface Scale"].default_value = sss_scale
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.08
    if transmission:
        b.inputs["Transmission Weight"].default_value = transmission
    if emission:
        b.inputs["Emission Color"].default_value = (*emission, 1.0)
        b.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
    if bump:
        _bump(nt, b, *bump)
    _out(nt, b)
    return mat


def skin(name="Skin", tone=(0.78, 0.52, 0.40)):
    """Clay-like stylized skin: warm, soft subsurface, low-frequency bump, no pores."""
    return principled(name, tone, rough=0.48, sss=0.35, sss_radius=(1.0, 0.4, 0.25), sss_scale=0.004, bump=(35.0, 0.05, 3.0))


def eye(name="Eye", iris=(0.18, 0.11, 0.06)):
    """Sclera / iris / pupil drawn procedurally around the object's -Y axis, under a glossy coat."""
    mat, nt = _new(name)
    if nt is None:
        return mat
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Roughness"].default_value = 0.25
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.02
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    # angle from the -Y axis, normalized: r = sqrt(x^2+z^2)/|v|
    vl = nt.nodes.new("ShaderNodeVectorMath"); vl.operation = "LENGTH"
    nt.links.new(tc.outputs["Object"], vl.inputs[0])
    xz = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], xz.inputs["X"]); nt.links.new(sep.outputs["Z"], xz.inputs["Y"])
    xzl = nt.nodes.new("ShaderNodeVectorMath"); xzl.operation = "LENGTH"
    nt.links.new(xz.outputs[0], xzl.inputs[0])
    div = nt.nodes.new("ShaderNodeMath"); div.operation = "DIVIDE"
    nt.links.new(xzl.outputs["Value"], div.inputs[0]); nt.links.new(vl.outputs["Value"], div.inputs[1])
    # back hemisphere (y>0) -> treat as sclera
    gt = nt.nodes.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = 0.0
    nt.links.new(sep.outputs["Y"], gt.inputs[0])
    r = nt.nodes.new("ShaderNodeMath"); r.operation = "ADD"
    nt.links.new(div.outputs[0], r.inputs[0]); nt.links.new(gt.outputs[0], r.inputs[1])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "LINEAR"
    cr.elements[0].position = 0.0; cr.elements[0].color = (0.01, 0.01, 0.01, 1)
    cr.elements[1].position = 0.17; cr.elements[1].color = (0.01, 0.01, 0.01, 1)
    for pos, col in [(0.19, (*[c * 0.6 for c in iris], 1)), (0.33, (*iris, 1)), (0.40, (*[c * 0.4 for c in iris], 1)),
                     (0.43, (0.92, 0.88, 0.85, 1)), (0.95, (0.85, 0.72, 0.68, 1))]:
        e = cr.elements.new(pos); e.color = col
    nt.links.new(r.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    _out(nt, b)
    return mat


def xray(name="XRay", color=(0.0, 0.82, 1.0), strength=1.2, edge=2.5):
    """Translucent shell: fresnel-weighted cyan glow over near-full transparency (x-ray cutaway skin)."""
    mat, nt = _new(name)
    if nt is None:
        return mat
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = edge
    nt.links.new(lw.outputs["Facing"], pw.inputs[0])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(pw.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    _out(nt, mix)
    return mat


def glow(name, color, strength=8.0):
    mat, nt = _new(name)
    if nt is None:
        return mat
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    _out(nt, em)
    return mat


def backdrop(name="Backdrop", color=(0.055, 0.058, 0.065)):
    return principled(name, color, rough=0.85, bump=(8.0, 0.02, 2.0))


def make_xrayable(mat, empty, radius=0.05, soft=0.35, color=(0.0, 0.82, 1.0), strength=1.2):
    """Give a material an x-ray window: inside a sphere around `empty` (scale the empty to grow it)
    the surface turns into a cyan fresnel glass. Returns the Value node 'XrayAll' (0..1): keyframe its
    output default_value to turn the whole surface to x-ray."""
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    surf_link = out.inputs["Surface"].links[0]
    src = surf_link.from_socket
    nt.links.remove(surf_link)
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.object = empty
    ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
    nt.links.new(tc.outputs["Object"], ln.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = radius * (1 - soft)
    mr.inputs["From Max"].default_value = radius
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.0
    nt.links.new(ln.outputs["Value"], mr.inputs["Value"])
    allv = nt.nodes.new("ShaderNodeValue"); allv.name = "XrayAll"; allv.outputs[0].default_value = 0.0
    mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
    nt.links.new(mr.outputs["Result"], mx.inputs[0]); nt.links.new(allv.outputs[0], mx.inputs[1])
    # x-ray shader
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*color, 1); em.inputs["Strength"].default_value = strength
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.2
    nt.links.new(lw.outputs["Facing"], pw.inputs[0])
    xm = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(pw.outputs[0], xm.inputs["Fac"]); nt.links.new(tr.outputs[0], xm.inputs[1]); nt.links.new(em.outputs[0], xm.inputs[2])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mx.outputs[0], mix.inputs["Fac"])
    nt.links.new(src, mix.inputs[1]); nt.links.new(xm.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return allv


def tear_slit(name="TearGlow"):
    """A split in tissue: dark core, hot red glowing lips (fresnel)."""
    mat, nt = _new(name)
    if nt is None:
        return mat
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25; ramp.color_ramp.elements[0].color = (0.02, 0.0, 0.0, 1)
    ramp.color_ramp.elements[1].position = 0.75; ramp.color_ramp.elements[1].color = (1.0, 0.02, 0.0, 1)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 4.0
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    _out(nt, em)
    return mat
