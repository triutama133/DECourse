"""Shared building blocks for the DataForge pictures (Blender 5.x, run with `blender -b --python <file>`).

Everything in the pictures is built from code: no downloaded models, textures or fonts.
"""
import math

import bmesh
import bpy
from mathutils import Vector

_mats = {}


def reset(w, h, transparent=True, samples=32):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE"
    s.eevee.taa_render_samples = samples
    s.eevee.use_raytracing = True
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.film_transparent = transparent
    s.view_settings.view_transform = "Standard"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    world = bpy.data.worlds.new("w")
    s.world = world
    world.use_nodes = True
    light(world, "#dfe8f5", 0.55)
    return s


def light(world, color, strength):
    bg = world.node_tree.nodes.get("Background") or world.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value = rgb(color)
    bg.inputs[1].default_value = strength


def rgb(h):
    h = h.lstrip("#")
    return tuple(((c / 12.92) if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))) + (1.0,)


def mat(color, rough=0.6, emit=0.0, metal=0.0, sss=0.0, alpha=1.0):
    key = (color, rough, emit, metal, sss, alpha)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(str(key))
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = rgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = 0.35
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.3, 0.12, 0.08)
    if emit:
        b.inputs["Emission Color"].default_value = rgb(color)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    _mats[key] = m
    return m


def _add(mesh, name, m, loc, scale, rot, parent, smooth):
    o = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(o)
    o.location, o.scale, o.rotation_euler = loc, scale, rot
    if m:
        mesh.materials.append(m)
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    o.parent = parent
    return o


def ball(loc, scale=(1, 1, 1), m=None, parent=None, rot=(0, 0, 0), seg=40, keep=None, thick=0, shape=None):
    """A smooth sphere. keep(x, y, z) on the unit sphere removes the other vertices (hair, beards, scarves)."""
    if isinstance(scale, (int, float)):
        scale = (scale,) * 3
    me = bpy.data.meshes.new("ball")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg if not keep else 200, v_segments=seg // 2 if not keep else 120, radius=1)
    if keep:
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not keep(*v.co)], context="VERTS")
    if shape:
        for v in bm.verts:
            v.co = shape(*v.co)
    bm.to_mesh(me)
    bm.free()
    o = _add(me, "ball", m, loc, scale, rot, parent, True)
    if thick:
        s = o.modifiers.new("s", "SOLIDIFY")
        s.thickness, s.offset = thick, 1
        sm = o.modifiers.new("m", "SMOOTH")
        sm.factor, sm.iterations = 0.5, 30
    return o


def box(loc, size, m=None, parent=None, rot=(0, 0, 0), bevel=0.04):
    me = bpy.data.meshes.new("box")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    o = _add(me, "box", m, loc, (1, 1, 1), rot, parent, True)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.limit_method = min(bevel, min(size) * 0.49), 3, "ANGLE"
        b.harden_normals = True
    return o


def cyl(loc, r, h, m=None, parent=None, rot=(0, 0, 0), r2=None, seg=40, bevel=0.02):
    me = bpy.data.meshes.new("cyl")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    bm.to_mesh(me)
    bm.free()
    o = _add(me, "cyl", m, loc, (1, 1, 1), rot, parent, True)
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments, b.limit_method, b.harden_normals = max(bevel, 0.001), 3, "ANGLE", True
    return o


def tube(points, r, m=None, parent=None, loc=(0, 0, 0), cyclic=False):
    cu = bpy.data.curves.new("tube", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", r, 6, True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(points) - 1)
    for p, c in zip(sp.points, points):
        p.co = (*c, 1)
    sp.use_endpoint_u, sp.use_cyclic_u, sp.order_u, sp.resolution_u = not cyclic, cyclic, 4, 16
    if m:
        cu.materials.append(m)
    o = bpy.data.objects.new("tube", cu)
    bpy.context.collection.objects.link(o)
    o.location, o.parent = loc, parent
    return o


def ring(loc, R, r, m, parent=None, rot=(math.pi / 2, 0, 0), scale=(1, 1, 1)):
    pts = [(R * math.cos(a), R * math.sin(a), 0) for a in (i * math.tau / 16 for i in range(16))]
    o = tube(pts, r, m, parent, loc, cyclic=True)
    o.rotation_euler, o.scale = rot, scale
    return o


def empty(loc=(0, 0, 0), scale=1.0, rot=(0, 0, 0), parent=None):
    o = bpy.data.objects.new("e", None)
    bpy.context.collection.objects.link(o)
    o.location, o.scale, o.rotation_euler, o.parent = loc, (scale,) * 3, rot, parent
    return o


def lamp(loc, target, energy, size=3.0, color="#ffffff"):
    d = bpy.data.lights.new("l", "AREA")
    d.energy, d.size, d.color = energy, size, rgb(color)[:3]
    o = bpy.data.objects.new("l", d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def sun(rot, energy, color="#fff4e0", angle=0.1):
    d = bpy.data.lights.new("s", "SUN")
    d.energy, d.color, d.angle = energy, rgb(color)[:3], angle
    o = bpy.data.objects.new("s", d)
    bpy.context.collection.objects.link(o)
    o.rotation_euler = rot
    return o


def camera(loc, target, lens=50, ortho=None):
    d = bpy.data.cameras.new("c")
    d.lens = lens
    if ortho:
        d.type, d.ortho_scale = "ORTHO", ortho
    o = bpy.data.objects.new("c", d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = o
    return o


def render(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
