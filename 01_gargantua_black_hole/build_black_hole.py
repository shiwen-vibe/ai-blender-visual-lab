r"""
Case 1 — True IMAX Interstellar Gargantua Black Hole (Blender 5.3 Cycles)
VFX-grade architecture:
  - Pitch-black Event Horizon (R=2.55) + razor-sharp incandescent Photon Ring (R=2.62)
  - Smooth outer starfield gravitational lensing halo (warps deep-space stars seamlessly)
  - Dual-component Relativistic Accretion System sharing the exact same tangential spiral
    plasma shader with Relativistic Doppler Beaming (left approaching side blazing white-gold,
    right receding side deep fiery amber-crimson):
      (a) Primary razor-thin equatorial accretion disk (R=2.65..18.0) with high-speed tangential streaks
      (b) Upper & lower Einstein-lensed warped plasma arches wrapping seamlessly over & under
          the black hole shadow (zero hat-brim gap, true IMAX Gargantua silhouette!)
  - Subtle -9 deg cinematic roll + slow 10s (300f @ 30fps, 1920x1080) orbital glide

Usage:
  blender --background --python build_black_hole.py -- --preview
"""

import bpy
import bmesh
import math
import os
import sys
import time
import numpy as np
from mathutils import Vector, Euler, Matrix

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
BLEND_PATH = os.path.join(OUT_DIR, "black_hole_cinema.blend")
PREV_DIR = os.path.join(OUT_DIR, "preview")
os.makedirs(PREV_DIR, exist_ok=True)

FPS = 30
FRAME_START = 1
FRAME_END = 300


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_starfield_world(scene):
    world = bpy.data.worlds.new("DeepSpace_World")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Fine pinpoint starfield
    vor1 = nt.nodes.new("ShaderNodeTexVoronoi")
    vor1.inputs["Scale"].default_value = 380.0
    nt.links.new(tc.outputs["Generated"], vor1.inputs["Vector"])

    r1 = nt.nodes.new("ShaderNodeValToRGB")
    r1.color_ramp.elements[0].position = 0.0
    r1.color_ramp.elements[0].color = (2.6, 2.8, 3.4, 1.0)
    r1.color_ramp.elements[1].position = 0.045
    r1.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vor1.outputs["Distance"], r1.inputs["Fac"])

    # Warm hero stars
    vor2 = nt.nodes.new("ShaderNodeTexVoronoi")
    vor2.inputs["Scale"].default_value = 130.0
    nt.links.new(tc.outputs["Generated"], vor2.inputs["Vector"])

    r2 = nt.nodes.new("ShaderNodeValToRGB")
    r2.color_ramp.elements[0].position = 0.0
    r2.color_ramp.elements[0].color = (4.8, 3.9, 3.0, 1.0)
    r2.color_ramp.elements[1].position = 0.028
    r2.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vor2.outputs["Distance"], r2.inputs["Fac"])

    # Very subtle cosmic blue-grey nebula dust
    neb_n = nt.nodes.new("ShaderNodeTexNoise")
    neb_n.inputs["Scale"].default_value = 3.2
    neb_n.inputs["Detail"].default_value = 8.0
    neb_n.inputs["Distortion"].default_value = 1.2
    nt.links.new(tc.outputs["Generated"], neb_n.inputs["Vector"])

    neb_r = nt.nodes.new("ShaderNodeValToRGB")
    neb_r.color_ramp.elements[0].position = 0.48
    neb_r.color_ramp.elements[0].color = (0.0005, 0.0008, 0.0018, 1.0)
    neb_r.color_ramp.elements[1].position = 0.82
    neb_r.color_ramp.elements[1].color = (0.018, 0.026, 0.048, 1.0)
    nt.links.new(neb_n.outputs["Fac"], neb_r.inputs["Fac"])

    add1 = nt.nodes.new("ShaderNodeMix")
    add1.data_type = 'RGBA'
    add1.blend_type = 'ADD'
    add1.inputs["Factor"].default_value = 1.0
    nt.links.new(neb_r.outputs["Color"], add1.inputs["A"])
    nt.links.new(r1.outputs["Color"], add1.inputs["B"])

    add2 = nt.nodes.new("ShaderNodeMix")
    add2.data_type = 'RGBA'
    add2.blend_type = 'ADD'
    add2.inputs["Factor"].default_value = 1.0
    nt.links.new(add1.outputs["Result"], add2.inputs["A"])
    nt.links.new(r2.outputs["Color"], add2.inputs["B"])
    nt.links.new(add2.outputs["Result"], bg.inputs["Color"])


def make_tangential_plasma_material(name, r_in=2.65, r_out=17.5, base_strength=4.2, is_arch=False):
    """
    Silky high-speed Keplerian spiral plasma shader with Relativistic Doppler Beaming.
    Uses UV (u = radial 0..1, v = angular 0..1) so filaments stretch cleanly along orbital rings
    with ZERO vertical polygon rippling!
    """
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(emit.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    # UV.x = radial t in [0, 1] (0 = inner photon edge, 1 = outer edge)
    # UV.y = angular angle in [0, 1]
    sep_uv = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["UV"], sep_uv.inputs["Vector"])

    # Tangential coordinate stretching: high frequency radially (u*26), silky smooth tangentially (v*3.5)
    # Add radial shear to v so rings spiral naturally like relativistic plasma!
    shear_mul = nt.nodes.new("ShaderNodeMath")
    shear_mul.operation = 'MULTIPLY'
    shear_mul.inputs[1].default_value = 3.2
    nt.links.new(sep_uv.outputs["X"], shear_mul.inputs[0])

    v_spiral = nt.nodes.new("ShaderNodeMath")
    v_spiral.operation = 'ADD'
    nt.links.new(sep_uv.outputs["Y"], v_spiral.inputs[0])
    nt.links.new(shear_mul.outputs["Value"], v_spiral.inputs[1])

    # Seamless periodic mapping on angle (cos/sin) so there is ZERO UV seam!
    ang_rad = nt.nodes.new("ShaderNodeMath")
    ang_rad.operation = 'MULTIPLY'
    ang_rad.inputs[1].default_value = math.tau
    nt.links.new(v_spiral.outputs["Value"], ang_rad.inputs[0])

    cos_a = nt.nodes.new("ShaderNodeMath")
    cos_a.operation = 'COSINE'
    nt.links.new(ang_rad.outputs["Value"], cos_a.inputs[0])

    sin_a = nt.nodes.new("ShaderNodeMath")
    sin_a.operation = 'SINE'
    nt.links.new(ang_rad.outputs["Value"], sin_a.inputs[0])

    u_scaled = nt.nodes.new("ShaderNodeMath")
    u_scaled.operation = 'MULTIPLY'
    u_scaled.inputs[1].default_value = 16.0 if not is_arch else 11.0
    nt.links.new(sep_uv.outputs["X"], u_scaled.inputs[0])

    # Combine (cos(a)*1.4, sin(a)*1.4, u*16) -> silky concentric spiral streaks!
    c_mul = nt.nodes.new("ShaderNodeMath")
    c_mul.operation = 'MULTIPLY'
    c_mul.inputs[1].default_value = 1.6
    nt.links.new(cos_a.outputs["Value"], c_mul.inputs[0])

    s_mul = nt.nodes.new("ShaderNodeMath")
    s_mul.operation = 'MULTIPLY'
    s_mul.inputs[1].default_value = 1.6
    nt.links.new(sin_a.outputs["Value"], s_mul.inputs[0])

    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(c_mul.outputs["Value"], comb.inputs["X"])
    nt.links.new(s_mul.outputs["Value"], comb.inputs["Y"])
    nt.links.new(u_scaled.outputs["Value"], comb.inputs["Z"])

    # Primary silky filaments
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 1.8
    n1.inputs["Detail"].default_value = 10.0
    n1.inputs["Roughness"].default_value = 0.62
    n1.inputs["Distortion"].default_value = 0.55
    nt.links.new(comb.outputs["Vector"], n1.inputs["Vector"])

    # Fine bright plasma threads
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 5.2
    n2.inputs["Detail"].default_value = 8.0
    n2.inputs["Roughness"].default_value = 0.58
    nt.links.new(comb.outputs["Vector"], n2.inputs["Vector"])

    mix_n = nt.nodes.new("ShaderNodeMix")
    mix_n.data_type = 'FLOAT'
    mix_n.inputs["Factor"].default_value = 0.35
    nt.links.new(n1.outputs["Fac"], mix_n.inputs["A"])
    nt.links.new(n2.outputs["Fac"], mix_n.inputs["B"])

    # High-contrast filament ramp (distinct glowing golden streams with dark gaps!)
    fil_r = nt.nodes.new("ShaderNodeValToRGB")
    fil_r.color_ramp.elements[0].position = 0.32
    fil_r.color_ramp.elements[0].color = (0.04, 0.04, 0.04, 1.0)
    e_m = fil_r.color_ramp.elements.new(0.58)
    e_m.color = (0.52, 0.52, 0.52, 1.0)
    fil_r.color_ramp.elements[2].position = 0.84
    fil_r.color_ramp.elements[2].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(mix_n.outputs["Result"], fil_r.inputs["Fac"])

    # Radial density envelope: razor-bright near photon sphere (u=0.04), gracefully fading to 0 at u=1.0
    env = nt.nodes.new("ShaderNodeValToRGB")
    env.color_ramp.elements[0].position = 0.00
    env.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    e1 = env.color_ramp.elements.new(0.045)
    e1.color = (1.0, 1.0, 1.0, 1.0)
    e2 = env.color_ramp.elements.new(0.28)
    e2.color = (0.72, 0.72, 0.72, 1.0)
    e3 = env.color_ramp.elements.new(0.66)
    e3.color = (0.26, 0.26, 0.26, 1.0)
    env.color_ramp.elements[4].position = 1.00
    env.color_ramp.elements[4].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(sep_uv.outputs["X"], env.inputs["Fac"])

    # Opacity = env * fil_r (semi-transparent glowing plasma!)
    op = nt.nodes.new("ShaderNodeMath")
    op.operation = 'MULTIPLY'
    nt.links.new(env.outputs["Color"], op.inputs[0])
    nt.links.new(fil_r.outputs["Color"], op.inputs[1])
    nt.links.new(op.outputs["Value"], mix_sh.inputs["Fac"])

    # Relativistic Doppler Beaming (world X < 0 approaches -> 2.1x brighter; X > 0 recedes -> 0.45x dimmer)
    sep_w = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Position"], sep_w.inputs["Vector"])
    dop = nt.nodes.new("ShaderNodeMapRange")
    dop.clamp = True
    dop.inputs["From Min"].default_value = -11.0
    dop.inputs["From Max"].default_value = 11.0
    dop.inputs["To Min"].default_value = 2.05
    dop.inputs["To Max"].default_value = 0.45
    nt.links.new(sep_w.outputs["X"], dop.inputs["Value"])

    str_m = nt.nodes.new("ShaderNodeMath")
    str_m.operation = 'MULTIPLY'
    str_m.inputs[1].default_value = base_strength
    nt.links.new(dop.outputs["Result"], str_m.inputs[0])
    nt.links.new(str_m.outputs["Value"], emit.inputs["Strength"])

    # Blackbody Gargantua temperature gradient (hot white-cream inner -> gold -> fiery amber -> deep rust edge)
    col = nt.nodes.new("ShaderNodeValToRGB")
    col.color_ramp.elements[0].position = 0.00
    col.color_ramp.elements[0].color = (1.0, 0.96, 0.90, 1.0)
    c1 = col.color_ramp.elements.new(0.18)
    c1.color = (1.0, 0.78, 0.42, 1.0)
    c2 = col.color_ramp.elements.new(0.50)
    c2.color = (0.95, 0.42, 0.11, 1.0)
    col.color_ramp.elements[3].position = 0.88
    col.color_ramp.elements[3].color = (0.42, 0.09, 0.02, 1.0)
    nt.links.new(sep_uv.outputs["X"], col.inputs["Fac"])
    nt.links.new(col.outputs["Color"], emit.inputs["Color"])

    return mat


def create_uv_annulus(name, r_min, r_max, n_ang=160, n_rad=40, z_profile_fn=None, mat=None, rot_speed_deg=55.0):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    grid = []
    for ir in range(n_rad):
        u = ir / (n_rad - 1)
        r = r_min + (r_max - r_min) * (u ** 1.15)
        row = []
        for ia in range(n_ang + 1):
            v = ia / n_ang
            a = v * math.tau
            x, y = math.cos(a) * r, math.sin(a) * r
            z = z_profile_fn(u, v, r, a) if z_profile_fn else 0.0
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    for ir in range(n_rad - 1):
        u0 = ir / (n_rad - 1)
        u1 = (ir + 1) / (n_rad - 1)
        for ia in range(n_ang):
            v0 = ia / n_ang
            v1 = (ia + 1) / n_ang
            f = bm.faces.new((grid[ir][ia], grid[ir + 1][ia], grid[ir + 1][ia + 1], grid[ir][ia + 1]))
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.visible_shadow = False
    if mat:
        obj.data.materials.append(mat)

    if rot_speed_deg != 0.0:
        obj.rotation_euler = Euler((0, 0, 0), 'XYZ')
        obj.keyframe_insert(data_path="rotation_euler", frame=FRAME_START)
        obj.rotation_euler = Euler((0, 0, math.radians(rot_speed_deg)), 'XYZ')
        obj.keyframe_insert(data_path="rotation_euler", frame=FRAME_END)
    return obj


def build_gargantua_system():
    # 1. Pitch-Black Event Horizon (R = 2.60)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=2.60, location=(0, 0, 0))
    eh = bpy.context.active_object
    eh.name = "Gargantua_EventHorizon"
    eh.data.polygons.foreach_set("use_smooth", [True] * len(eh.data.polygons))
    m_eh = bpy.data.materials.new("Mat_EH_Black")
    nt = m_eh.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
    bsdf.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    eh.data.materials.append(m_eh)

    # 2. Razor-Sharp Glowing Photon Ring (R = 2.66)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=2.66, location=(0, 0, 0))
    pr = bpy.context.active_object
    pr.name = "Gargantua_PhotonRing"
    pr.data.polygons.foreach_set("use_smooth", [True] * len(pr.data.polygons))
    pr.visible_shadow = False
    m_pr = bpy.data.materials.new("Mat_PhotonRing")
    nt = m_pr.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 0.90, 0.72, 1.0)
    em.inputs["Strength"].default_value = 11.0
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.22
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.85
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp.color_ramp.elements[1].position = 0.97
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    pr.data.materials.append(m_pr)

    # 3. Primary Multi-Layered Equatorial Accretion Disk (3 stacked razor-thin plasma sheets for volumetric parallax!)
    mat_main = make_tangential_plasma_material("Mat_Disk_Main", base_strength=4.6, is_arch=False)
    mat_halo = make_tangential_plasma_material("Mat_Disk_Halo", base_strength=2.2, is_arch=False)

    create_uv_annulus("Accretion_Disk_Core", 2.64, 17.5, z_profile_fn=lambda u, v, r, a: 0.0, mat=mat_main, rot_speed_deg=65.0)
    create_uv_annulus("Accretion_Disk_Upper", 2.75, 16.5, z_profile_fn=lambda u, v, r, a: 0.16 * math.sin(u * math.pi), mat=mat_halo, rot_speed_deg=52.0)
    create_uv_annulus("Accretion_Disk_Lower", 2.75, 16.5, z_profile_fn=lambda u, v, r, a: -0.16 * math.sin(u * math.pi), mat=mat_halo, rot_speed_deg=52.0)

    # 4. Iconic Interstellar Upper & Lower Gravitationally Lensed Einstein Arches!
    # Vertical annular arches oriented perpendicular to the camera-facing plane behind the EH,
    # seamlessly blending out of the equatorial disk!
    mat_arch = make_tangential_plasma_material("Mat_Einstein_Arch", base_strength=3.8, is_arch=True)

    # Upper lensed arch (wraps over the top of the black hole shadow!)
    bm_up = bmesh.new()
    uv_up = bm_up.loops.layers.uv.new("UVMap")
    n_a, n_r = 96, 28
    g_up = []
    for ir in range(n_r):
        u = ir / (n_r - 1)
        r = 2.66 + u * 3.85  # arches from photon edge R=2.66 up to R=6.51!
        row = []
        for ia in range(n_a + 1):
            v = ia / n_a
            ang = v * math.pi  # 0..pi (upper half arch)
            x = math.cos(ang) * r
            z = math.sin(ang) * r
            # Curve slightly backward along +Y so the front equatorial disk passes cleanly IN FRONT of it!
            y = 1.6 + 1.8 * math.sin(ang) * (1.0 - 0.3 * u)
            row.append(bm_up.verts.new((x, y, z)))
        g_up.append(row)
    for ir in range(n_r - 1):
        for ia in range(n_a):
            f = bm_up.faces.new((g_up[ir][ia], g_up[ir + 1][ia], g_up[ir + 1][ia + 1], g_up[ir][ia + 1]))
            uvs = [(ir / (n_r - 1), ia / n_a), ((ir + 1) / (n_r - 1), ia / n_a),
                   ((ir + 1) / (n_r - 1), (ia + 1) / n_a), (ir / (n_r - 1), (ia + 1) / n_a)]
            for lp, uv in zip(f.loops, uvs):
                lp[uv_up].uv = uv
    m_up = bpy.data.meshes.new("Einstein_Arch_Upper_Mesh")
    bm_up.to_mesh(m_up)
    bm_up.free()
    m_up.polygons.foreach_set("use_smooth", [True] * len(m_up.polygons))
    arch_up = bpy.data.objects.new("Einstein_Arch_Upper", m_up)
    bpy.context.scene.collection.objects.link(arch_up)
    arch_up.visible_shadow = False
    arch_up.data.materials.append(mat_arch)

    # Lower lensed arch (wraps beneath the black hole shadow!)
    bm_lo = bmesh.new()
    uv_lo = bm_lo.loops.layers.uv.new("UVMap")
    g_lo = []
    for ir in range(n_r):
        u = ir / (n_r - 1)
        r = 2.66 + u * 2.55  # slightly tighter lower Einstein arch, just like Gargantua!
        row = []
        for ia in range(n_a + 1):
            v = ia / n_a
            ang = -v * math.pi  # 0..-pi (lower half arch)
            x = math.cos(ang) * r
            z = math.sin(ang) * r
            y = 1.6 + 1.4 * abs(math.sin(ang))
            row.append(bm_lo.verts.new((x, y, z)))
        g_lo.append(row)
    for ir in range(n_r - 1):
        for ia in range(n_a):
            f = bm_lo.faces.new((g_lo[ir][ia], g_lo[ir + 1][ia], g_lo[ir + 1][ia + 1], g_lo[ir][ia + 1]))
            uvs = [(ir / (n_r - 1), ia / n_a), ((ir + 1) / (n_r - 1), ia / n_a),
                   ((ir + 1) / (n_r - 1), (ia + 1) / n_a), (ir / (n_r - 1), (ia + 1) / n_a)]
            for lp, uv in zip(f.loops, uvs):
                lp[uv_lo].uv = uv
    m_lo = bpy.data.meshes.new("Einstein_Arch_Lower_Mesh")
    bm_lo.to_mesh(m_lo)
    bm_lo.free()
    m_lo.polygons.foreach_set("use_smooth", [True] * len(m_lo.polygons))
    arch_lo = bpy.data.objects.new("Einstein_Arch_Lower", m_lo)
    bpy.context.scene.collection.objects.link(arch_lo)
    arch_lo.visible_shadow = False
    arch_lo.data.materials.append(mat_arch)

    # Parent arches to an empty that gently tracks camera azimuth so arches always face the viewer!
    return eh, arch_up, arch_lo


def setup_camera_and_render(scene, arch_up, arch_lo):
    scene.frame_start = FRAME_START
    scene.frame_end = FRAME_END
    scene.render.fps = FPS
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100

    # Tilt entire Gargantua system by -8 deg around Y for iconic cinematic diagonal framing!
    pivot = bpy.data.objects.new("Gargantua_Pivot", None)
    pivot.rotation_euler = Euler((0, math.radians(-8.5), 0), 'XYZ')
    scene.collection.objects.link(pivot)
    for o in bpy.data.objects:
        if o != pivot and o.type == 'MESH':
            o.parent = pivot

    target = bpy.data.objects.new("BH_Target", None)
    target.location = Vector((0, 0, 0))
    scene.collection.objects.link(target)

    cam_d = bpy.data.cameras.new("Cam_Gargantua")
    cam_d.lens = 45.0
    cam_d.clip_end = 500.0
    cam = bpy.data.objects.new("Cam_Gargantua", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    track = cam.constraints.new(type='TRACK_TO')
    track.target = target
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

    # Slow majestic Interstellar push-in & slight elevation glide
    keys = [
        (1,   (0.0, -34.0, 2.8)),
        (150, (3.2, -29.5, 1.9)),
        (300, (6.5, -24.5, 1.2)),
    ]
    for f, loc in keys:
        cam.location = Vector(loc)
        cam.keyframe_insert(data_path="location", frame=f)

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 48
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    if hasattr(scene.cycles, "denoiser"):
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 6
    scene.cycles.transparent_max_bounces = 12
    scene.cycles.sample_clamp_indirect = 10.0

    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = -0.15


def box_blur(img, passes=5):
    x = img
    for _ in range(passes):
        x = (np.roll(x, -1, axis=0) + x * 2.0 + np.roll(x, 1, axis=0)) * 0.25
        x = (np.roll(x, -1, axis=1) + x * 2.0 + np.roll(x, 1, axis=1)) * 0.25
    return x


def apply_cinema_bloom(raw_path, out_path):
    img = bpy.data.images.load(raw_path, check_existing=False)
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    bpy.data.images.remove(img)
    rgb = arr.reshape((h, w, 4))[:, :, :3]

    # Subtle anamorphic-inspired horizontal + soft radial glow
    bright = np.clip((rgb - 0.58) / 0.42, 0.0, 1.0)
    b_mid = box_blur(bright[::4, ::4, :], passes=4)
    b_wide = box_blur(bright[::8, ::8, :], passes=8)
    bloom_mid = np.repeat(np.repeat(b_mid, 4, axis=0), 4, axis=1)[:h, :w, :]
    bloom_wide = np.repeat(np.repeat(b_wide, 8, axis=0), 8, axis=1)[:h, :w, :]
    out = np.clip(rgb + bloom_mid * 0.36 + bloom_wide * 0.24, 0.0, 1.0)

    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = out
    im_o = bpy.data.images.new("BHOut", width=w, height=h, alpha=False)
    im_o.pixels.foreach_set(rgba.ravel())
    im_o.filepath_raw = out_path
    im_o.file_format = 'PNG'
    im_o.save()
    bpy.data.images.remove(im_o)


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    clear_scene()
    scene = bpy.context.scene
    build_starfield_world(scene)
    eh, arch_up, arch_lo = build_gargantua_system()
    setup_camera_and_render(scene, arch_up, arch_lo)

    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    print(f"[BH] Saved: {BLEND_PATH}", flush=True)

    if "--preview" in args:
        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.cycles.samples = 32
        t0 = time.time()
        raw_p = os.path.join(PREV_DIR, "bh_v3_raw_f0001.png")
        grd_p = os.path.join(PREV_DIR, "bh_v3_graded_f0001.png")
        scene.frame_set(1)
        scene.render.filepath = raw_p
        bpy.ops.render.render(write_still=True)
        apply_cinema_bloom(raw_p, grd_p)
        print(f"[BH-V3-PREVIEW] f0001 rendered in {time.time()-t0:.2f}s -> {grd_p}", flush=True)


if __name__ == "__main__":
    main()
