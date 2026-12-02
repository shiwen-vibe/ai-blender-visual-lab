r"""
ARES-IX Cinema Lookdev v3 — Iterative Upgrade Driven by User Feedback + VFX Audit
  - Iteration 1: HDR sci-fi twilight sky (amber horizon glow + deep teal sky + starfield +
                 nebula + massive crescent ringed gas giant + Phobos moon), lifted exposure
                 (+0.30, AgX Medium High Contrast), radial luminous canyon-rim volumetric haze,
                 fixed shadowless light leaks, tightened rim light.
  - Iteration 2: Strip Wave Z-bands from terrain/rocks (fractal cliff rock + fractured basalt),
                 strip TexBrick from concrete pad/bunkers/rover (monumental poured concrete &
                 machined aerospace armor), add far-horizon jagged mega-peaks + distant comm
                 towers with red aviation beacons, refine core/bay emissive roll-off.
  - Iteration 3: Cycles + OIDN calibration (clamping, volume_step_rate, max_bounces, gentle
                 cinema grade) -> saves workstation-ready `mars_mech_breakdown_workstation_cycles.blend`.

Usage:
  blender --background mars_mech_breakdown.blend --python upgrade_lookdev.py -- --iter1
  blender --background mars_mech_breakdown.blend --python upgrade_lookdev.py -- --iter2
  blender --background mars_mech_breakdown.blend --python upgrade_lookdev.py -- --iter3-cycles
"""

import bpy
import bmesh
import os
import sys
import math
import time
import random
import numpy as np
from mathutils import Vector, Euler, Matrix

random.seed(108)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIR_PREVIEW = os.path.join(BASE_DIR, "preview_v3")
WORKSTATION_BLEND = os.path.join(BASE_DIR, "mars_mech_breakdown_workstation_cycles.blend")
os.makedirs(DIR_PREVIEW, exist_ok=True)


def get_or_make_col(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def link_only(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


# ==============================================================================
# ITERATION 1: EPIC HDR TWILIGHT SKY, RINGED PLANET, EXPOSURE & VOLUMETRIC HAZE
# ==============================================================================
def build_epic_world_sky(scene):
    """
    High-dynamic-range sci-fi twilight sky:
      - Luminous amber-gold Martian horizon band (backlights base & rings!)
      - Rich deep teal/cobalt mid-sky (Teal-Orange cinema separation)
      - Deep cosmic navy zenith with crisp starfield & subtle nebula dust lane
      - Directional solar glow halo aligned with Sun_Mars_Key
    """
    world = scene.world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.78  # Crisp metallic reflections without washing out shadows!
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    # Remap camera ray Z from [-0.06 .. +0.08] -> [0 .. 1] so high-angle camera actually sees
    # the dramatic horizon glow -> deep cosmic teal-navy sky -> starfield transition!
    mr_sky = nt.nodes.new("ShaderNodeMapRange")
    mr_sky.clamp = True
    mr_sky.inputs["From Min"].default_value = -0.055
    mr_sky.inputs["From Max"].default_value = 0.085
    mr_sky.inputs["To Min"].default_value = 0.0
    mr_sky.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["Z"], mr_sky.inputs["Value"])

    ramp_sky = nt.nodes.new("ShaderNodeValToRGB")
    ramp_sky.color_ramp.elements[0].position = 0.00
    ramp_sky.color_ramp.elements[0].color = (0.78, 0.34, 0.13, 1.0)  # glowing warm amber horizon rim
    e1 = ramp_sky.color_ramp.elements.new(0.24)
    e1.color = (0.18, 0.14, 0.20, 1.0)  # dusk violet-slate transition
    e2 = ramp_sky.color_ramp.elements.new(0.55)
    e2.color = (0.016, 0.058, 0.135, 1.0)  # rich deep cosmic teal-navy (makes planet rings & stars POP!)
    ramp_sky.color_ramp.elements[3].position = 0.92
    ramp_sky.color_ramp.elements[3].color = (0.004, 0.012, 0.036, 1.0)  # deep space zenith
    nt.links.new(mr_sky.outputs["Result"], ramp_sky.inputs["Fac"])

    # Directional Sun Horizon Glow (behind the base in (-X, +Y) direction -> backlights antenna & rings!)
    sun_dir_node = nt.nodes.new("ShaderNodeCombineXYZ")
    sun_dir_node.inputs["X"].default_value = -0.62
    sun_dir_node.inputs["Y"].default_value = 0.74
    sun_dir_node.inputs["Z"].default_value = 0.22

    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = 'DOT_PRODUCT'
    nt.links.new(tc.outputs["Generated"], dot.inputs[0])
    nt.links.new(sun_dir_node.outputs["Vector"], dot.inputs[1])

    clamp_dot = nt.nodes.new("ShaderNodeMapRange")
    clamp_dot.clamp = True
    clamp_dot.inputs["From Min"].default_value = 0.35
    clamp_dot.inputs["From Max"].default_value = 1.0
    nt.links.new(dot.outputs["Value"], clamp_dot.inputs["Value"])

    pow_sun = nt.nodes.new("ShaderNodeMath")
    pow_sun.operation = 'POWER'
    pow_sun.inputs[1].default_value = 4.5
    nt.links.new(clamp_dot.outputs["Result"], pow_sun.inputs[0])

    mix_sun = nt.nodes.new("ShaderNodeMix")
    mix_sun.data_type = 'RGBA'
    mix_sun.blend_type = 'ADD'
    mix_sun.inputs["B"].default_value = (1.6, 0.85, 0.38, 1.0)  # bright golden atmospheric sun-bloom
    nt.links.new(pow_sun.outputs["Value"], mix_sun.inputs["Factor"])
    nt.links.new(ramp_sky.outputs["Color"], mix_sun.inputs["A"])

    # Subtle cosmic nebula band in upper sky
    neb_noise = nt.nodes.new("ShaderNodeTexNoise")
    neb_noise.inputs["Scale"].default_value = 4.5
    neb_noise.inputs["Detail"].default_value = 8.0
    neb_noise.inputs["Distortion"].default_value = 1.6
    nt.links.new(tc.outputs["Generated"], neb_noise.inputs["Vector"])

    neb_ramp = nt.nodes.new("ShaderNodeValToRGB")
    neb_ramp.color_ramp.elements[0].position = 0.48
    neb_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    neb_ramp.color_ramp.elements[1].position = 0.78
    neb_ramp.color_ramp.elements[1].color = (0.08, 0.24, 0.34, 1.0)
    nt.links.new(neb_noise.outputs["Fac"], neb_ramp.inputs["Fac"])

    # Fade nebula & stars in right above the mountain horizon band
    z_mask = nt.nodes.new("ShaderNodeMapRange")
    z_mask.clamp = True
    z_mask.inputs["From Min"].default_value = 0.28
    z_mask.inputs["From Max"].default_value = 0.65
    nt.links.new(mr_sky.outputs["Result"], z_mask.inputs["Value"])

    mix_neb = nt.nodes.new("ShaderNodeMix")
    mix_neb.data_type = 'RGBA'
    mix_neb.blend_type = 'ADD'
    nt.links.new(z_mask.outputs["Result"], mix_neb.inputs["Factor"])
    nt.links.new(mix_sun.outputs["Result"], mix_neb.inputs["A"])
    nt.links.new(neb_ramp.outputs["Color"], mix_neb.inputs["B"])

    # Crisp procedural starfield in upper sky
    vor_stars = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_stars.inputs["Scale"].default_value = 220.0
    nt.links.new(tc.outputs["Generated"], vor_stars.inputs["Vector"])

    star_ramp = nt.nodes.new("ShaderNodeValToRGB")
    star_ramp.color_ramp.elements[0].position = 0.0
    star_ramp.color_ramp.elements[0].color = (1.8, 2.0, 2.4, 1.0)
    star_ramp.color_ramp.elements[1].position = 0.075
    star_ramp.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(vor_stars.outputs["Distance"], star_ramp.inputs["Fac"])

    mix_stars = nt.nodes.new("ShaderNodeMix")
    mix_stars.data_type = 'RGBA'
    mix_stars.blend_type = 'ADD'
    nt.links.new(z_mask.outputs["Result"], mix_stars.inputs["Factor"])
    nt.links.new(mix_neb.outputs["Result"], mix_stars.inputs["A"])
    nt.links.new(star_ramp.outputs["Color"], mix_stars.inputs["B"])

    nt.links.new(mix_stars.outputs["Result"], bg.inputs["Color"])


def build_celestial_backdrop(col):
    """
    Massive low-hanging ringed gas giant + small rocky moon in the upper-right sky
    (visible cleanly behind the base across the entire camera orbit!).
    """
    for name in ("Sky_Ringed_Planet", "Sky_Planet_Rings", "Sky_Moon_Phobos"):
        if name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)

    # Place ringed planet low in the dramatic canyon vista along (-X, +Y) so it sits cleanly inside the top 25% of frame!
    planet_loc = Vector((-145.0, 185.0, 12.0))

    # 1. Gas Giant Sphere (crescent-lit atmospheric bands)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=32.0, location=planet_loc)
    planet = bpy.context.active_object
    planet.name = "Sky_Ringed_Planet"
    planet.data.polygons.foreach_set("use_smooth", [True] * len(planet.data.polygons))
    planet.visible_shadow = False
    link_only(planet, col)

    p_mat = bpy.data.materials.new("Mat_Sky_Planet")
    nt = p_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.65
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    # Crescent terminator aligned with Sun (-0.62, 0.74, 0.22) + subtle atmospheric banded clouds
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Subtle photorealistic Saturn/Titan atmospheric bands (NO harsh zebra stripes!)
    p_noise = nt.nodes.new("ShaderNodeTexNoise")
    p_noise.inputs["Scale"].default_value = 0.045
    p_noise.inputs["Detail"].default_value = 8.0
    p_noise.inputs["Roughness"].default_value = 0.55
    p_noise.inputs["Distortion"].default_value = 0.8
    nt.links.new(tc.outputs["Object"], p_noise.inputs["Vector"])

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'Z'
    wave.inputs["Scale"].default_value = 0.032
    wave.inputs["Distortion"].default_value = 1.4
    wave.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])

    mix_swirl = nt.nodes.new("ShaderNodeMix")
    mix_swirl.data_type = 'FLOAT'
    mix_swirl.inputs["Factor"].default_value = 0.55
    nt.links.new(wave.outputs["Fac"], mix_swirl.inputs["A"])
    nt.links.new(p_noise.outputs["Fac"], mix_swirl.inputs["B"])

    band_ramp = nt.nodes.new("ShaderNodeValToRGB")
    band_ramp.color_ramp.elements[0].position = 0.18
    band_ramp.color_ramp.elements[0].color = (0.34, 0.36, 0.44, 1.0)  # muted slate cloud deck
    e1 = band_ramp.color_ramp.elements.new(0.50)
    e1.color = (0.58, 0.48, 0.38, 1.0)  # soft dusty tan atmosphere
    e2 = band_ramp.color_ramp.elements.new(0.78)
    e2.color = (0.76, 0.64, 0.52, 1.0)  # warm pale ochre
    band_ramp.color_ramp.elements[3].position = 0.94
    band_ramp.color_ramp.elements[3].color = (0.88, 0.80, 0.70, 1.0)  # soft cream cloud highlights
    nt.links.new(mix_swirl.outputs["Result"], band_ramp.inputs["Fac"])

    # Crescent lit mask (Normal dot SunDir)
    sdir = nt.nodes.new("ShaderNodeCombineXYZ")
    sdir.inputs["X"].default_value = -0.55
    sdir.inputs["Y"].default_value = -0.60
    sdir.inputs["Z"].default_value = 0.58
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = 'DOT_PRODUCT'
    nt.links.new(geom.outputs["Normal"], dot.inputs[0])
    nt.links.new(sdir.outputs["Vector"], dot.inputs[1])

    lit_ramp = nt.nodes.new("ShaderNodeValToRGB")
    lit_ramp.color_ramp.elements[0].position = -0.15
    lit_ramp.color_ramp.elements[0].color = (0.04, 0.08, 0.14, 1.0)  # night side blends into twilight sky!
    lit_ramp.color_ramp.elements[1].position = 0.65
    lit_ramp.color_ramp.elements[1].color = (1.0, 0.96, 0.90, 1.0)
    nt.links.new(dot.outputs["Value"], lit_ramp.inputs["Fac"])

    mix_p = nt.nodes.new("ShaderNodeMix")
    mix_p.data_type = 'RGBA'
    mix_p.blend_type = 'MULTIPLY'
    mix_p.inputs["Factor"].default_value = 1.0
    nt.links.new(band_ramp.outputs["Color"], mix_p.inputs["A"])
    nt.links.new(lit_ramp.outputs["Color"], mix_p.inputs["B"])
    nt.links.new(mix_p.outputs["Result"], emit.inputs["Color"])
    planet.data.materials.append(p_mat)

    # 2. Translucent Planetary Rings (tilted dramatically across the sky!)
    bm_r = bmesh.new()
    segs = 72
    r_in, r_out = 43.0, 78.0
    v_in = []
    v_out = []
    for i in range(segs):
        a = i * (math.tau / segs)
        v_in.append(bm_r.verts.new((math.cos(a) * r_in, math.sin(a) * r_in, 0.0)))
        v_out.append(bm_r.verts.new((math.cos(a) * r_out, math.sin(a) * r_out, 0.0)))
    for i in range(segs):
        j = (i + 1) % segs
        bm_r.faces.new((v_in[i], v_out[i], v_out[j], v_in[j]))
    mesh_r = bpy.data.meshes.new("Sky_Planet_Rings_Mesh")
    bm_r.to_mesh(mesh_r)
    bm_r.free()
    rings = bpy.data.objects.new("Sky_Planet_Rings", mesh_r)
    rings.location = planet_loc
    rings.rotation_euler = Euler((math.radians(78), math.radians(-16), math.radians(22)), 'XYZ')
    rings.visible_shadow = False
    link_only(rings, col)

    r_mat = bpy.data.materials.new("Mat_Sky_Rings")
    r_mat.blend_method = 'BLEND' if hasattr(r_mat, "blend_method") else 'HASHED'
    rnt = r_mat.node_tree
    rnt.nodes.clear()
    r_out_n = rnt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = rnt.nodes.new("ShaderNodeMixShader")
    transp = rnt.nodes.new("ShaderNodeBsdfTransparent")
    r_emit = rnt.nodes.new("ShaderNodeEmission")
    r_emit.inputs["Color"].default_value = (0.86, 0.74, 0.58, 1.0)
    r_emit.inputs["Strength"].default_value = 0.95
    rnt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    rnt.links.new(r_emit.outputs["Emission"], mix_sh.inputs[2])
    rnt.links.new(mix_sh.outputs["Shader"], r_out_n.inputs["Surface"])

    # Fine delicate Saturn icy dust rings (high frequency subtle opacity, NOT thick candy stripes!)
    rtc = rnt.nodes.new("ShaderNodeTexCoord")
    rwave = rnt.nodes.new("ShaderNodeTexWave")
    rwave.wave_type = 'RINGS'
    rwave.inputs["Scale"].default_value = 0.48
    rwave.inputs["Distortion"].default_value = 0.15
    rnt.links.new(rtc.outputs["Object"], rwave.inputs["Vector"])

    rramp = rnt.nodes.new("ShaderNodeValToRGB")
    rramp.color_ramp.elements[0].position = 0.15
    rramp.color_ramp.elements[0].color = (0.02, 0.02, 0.02, 1.0)
    rramp.color_ramp.elements[1].position = 0.85
    rramp.color_ramp.elements[1].color = (0.36, 0.36, 0.36, 1.0)
    rnt.links.new(rwave.outputs["Fac"], rramp.inputs["Fac"])
    rnt.links.new(rramp.outputs["Color"], mix_sh.inputs["Fac"])
    rings.data.materials.append(r_mat)

    return planet, rings


def upgrade_lighting_iter1(scene):
    rig_col = get_or_make_col("07_Lights_Camera")

    # Remove old fog & shadowless warm bounce leaks
    for name in ("Atmo_Volume_Fog", "Point_Bunker_Warm_0", "Point_Bunker_Warm_1"):
        if name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)

    # Radial Canyon-Rim Atmospheric Mist (keeps hero crystal clear, makes distant cliffs recede into luminous haze!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 16.0))
    fog = bpy.context.active_object
    fog.name = "Atmo_Volume_Fog"
    fog.scale = (260.0, 260.0, 56.0)
    fog_mat = bpy.data.materials.new("Mat_Radial_Canyon_Haze")
    fnt = fog_mat.node_tree
    fnt.nodes.clear()
    f_out = fnt.nodes.new("ShaderNodeOutputMaterial")
    vol = fnt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.28, 0.42, 0.60, 1.0)  # cool atmospheric teal-slate aerial perspective!
    vol.inputs["Anisotropy"].default_value = 0.45

    # Height falloff * Radial falloff (subtle crisp depth haze, zero milky washout!)
    f_geom = fnt.nodes.new("ShaderNodeNewGeometry")
    f_sep = fnt.nodes.new("ShaderNodeSeparateXYZ")
    fnt.links.new(f_geom.outputs["Position"], f_sep.inputs["Vector"])

    # Height factor: 1.0 at Z=0 -> 0.0 at Z=28
    mr_z = fnt.nodes.new("ShaderNodeMapRange")
    mr_z.clamp = True
    mr_z.inputs["From Min"].default_value = 0.0
    mr_z.inputs["From Max"].default_value = 28.0
    mr_z.inputs["To Min"].default_value = 1.0
    mr_z.inputs["To Max"].default_value = 0.02
    fnt.links.new(f_sep.outputs["Z"], mr_z.inputs["Value"])

    # Radial factor from (0,0,0): ultra-clear at center -> gentle cool mist on distant ridges
    v_xy = fnt.nodes.new("ShaderNodeCombineXYZ")
    fnt.links.new(f_sep.outputs["X"], v_xy.inputs["X"])
    fnt.links.new(f_sep.outputs["Y"], v_xy.inputs["Y"])
    v_len = fnt.nodes.new("ShaderNodeVectorMath")
    v_len.operation = 'LENGTH'
    fnt.links.new(v_xy.outputs["Vector"], v_len.inputs[0])

    mr_r = fnt.nodes.new("ShaderNodeMapRange")
    mr_r.clamp = True
    mr_r.inputs["From Min"].default_value = 22.0
    mr_r.inputs["From Max"].default_value = 75.0
    mr_r.inputs["To Min"].default_value = 0.0004
    mr_r.inputs["To Max"].default_value = 0.0018
    fnt.links.new(v_len.outputs["Value"], mr_r.inputs["Value"])

    mul_d = fnt.nodes.new("ShaderNodeMath")
    mul_d.operation = 'MULTIPLY'
    fnt.links.new(mr_z.outputs["Result"], mul_d.inputs[0])
    fnt.links.new(mr_r.outputs["Result"], mul_d.inputs[1])

    fnt.links.new(mul_d.outputs["Value"], vol.inputs["Density"])
    fnt.links.new(vol.outputs["Volume"], f_out.inputs["Volume"])
    fog.data.materials.append(fog_mat)
    link_only(fog, rig_col)

    # Tune Lights for High-Contrast Cinema Blockbuster (rich shadows + golden key + cyan core/rim)
    for obj in bpy.data.objects:
        if obj.type != 'LIGHT':
            continue
        if obj.name == "Sun_Mars_Key":
            obj.data.energy = 6.5
            obj.data.color = (1.0, 0.78, 0.54)
            obj.data.angle = math.radians(0.95)
            obj.rotation_euler = Euler((math.radians(72), math.radians(8), math.radians(-126)), 'XYZ')
        elif obj.name == "Area_Cool_Rim":
            obj.data.energy = 12000.0
            obj.data.color = (0.32, 0.72, 1.0)
            obj.data.size = 14.0
            if hasattr(obj.data, "spread"):
                obj.data.spread = math.radians(44.0)
            obj.location = (-26.0, -18.0, 22.0)
            obj.rotation_euler = Euler((math.radians(56), 0, math.radians(-52)), 'XYZ')
        elif obj.name == "Point_Reactor_Core":
            obj.data.energy = 24000.0
            obj.data.color = (0.10, 0.86, 1.0)
            obj.data.shadow_soft_size = 2.4
            obj.data.use_shadow = True
        elif obj.name == "Point_Rover_Accent":
            obj.data.energy = 1500.0
            obj.data.color = (1.0, 0.72, 0.44)
            obj.data.shadow_soft_size = 1.6
            obj.data.use_shadow = True
            obj.location = (16.5, -13.5, 6.2)

    # Color Management: Balanced cinematic exposure (target median luma ~0.26..0.34)
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - High Contrast'
    except Exception:
        try:
            scene.view_settings.look = 'AgX - Punchy'
        except Exception:
            pass
    scene.view_settings.exposure = 0.18


# ==============================================================================
# ITERATION 2: CLEAN GEOLOGY, MONUMENTAL MATERIALS & FAR-HORIZON MEGA-PEAKS
# ==============================================================================
def build_v3_terrain_shader(mat, is_rock=False):
    """Zero horizontal cake stripes! Genuine multi-scale fractured Martian rock + slope dust."""
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep_nrm = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep_nrm.inputs["Vector"])

    # Multi-scale FBM crag noise
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 0.075 if not is_rock else 0.85
    n_macro.inputs["Detail"].default_value = 12.0
    n_macro.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])

    n_mid = nt.nodes.new("ShaderNodeTexNoise")
    n_mid.inputs["Scale"].default_value = 0.35 if not is_rock else 2.4
    n_mid.inputs["Detail"].default_value = 10.0
    n_mid.inputs["Roughness"].default_value = 0.68
    nt.links.new(tc.outputs["Object"], n_mid.inputs["Vector"])

    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.inputs["Scale"].default_value = 3.5 if not is_rock else 10.0
    n_micro.inputs["Detail"].default_value = 12.0
    n_micro.inputs["Roughness"].default_value = 0.78
    nt.links.new(tc.outputs["Object"], n_micro.inputs["Vector"])

    # Slope mask: flat floor (Normal.Z > 0.78) gets dusty Martian ochre; steep cliffs get dark basalt rock
    slope_ramp = nt.nodes.new("ShaderNodeValToRGB")
    slope_ramp.color_ramp.elements[0].position = 0.58
    slope_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    slope_ramp.color_ramp.elements[1].position = 0.88
    slope_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(sep_nrm.outputs["Z"], slope_ramp.inputs["Fac"])

    # Steep cliff color (weathered dark basalt-slate)
    r_cliff = nt.nodes.new("ShaderNodeValToRGB")
    r_cliff.color_ramp.elements[0].position = 0.25
    r_cliff.color_ramp.elements[0].color = (0.065, 0.052, 0.050, 1.0)
    r_cliff.color_ramp.elements[1].position = 0.80
    r_cliff.color_ramp.elements[1].color = (0.19, 0.125, 0.095, 1.0)
    nt.links.new(n_macro.outputs["Fac"], r_cliff.inputs["Fac"])

    # Flat dusty regolith color (rich dusty Mars terracotta-tan)
    r_dust = nt.nodes.new("ShaderNodeValToRGB")
    r_dust.color_ramp.elements[0].position = 0.25
    r_dust.color_ramp.elements[0].color = (0.18, 0.098, 0.062, 1.0)
    r_dust.color_ramp.elements[1].position = 0.82
    r_dust.color_ramp.elements[1].color = (0.34, 0.195, 0.120, 1.0)
    nt.links.new(n_mid.outputs["Fac"], r_dust.inputs["Fac"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = 'RGBA'
    nt.links.new(slope_ramp.outputs["Color"], mix_col.inputs["Factor"])
    nt.links.new(r_cliff.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(r_dust.outputs["Color"], mix_col.inputs["B"])

    # AO contact grounding
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 4.5
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = 'RGBA'
    mix_ao.blend_type = 'MULTIPLY'
    mix_ao.inputs["Factor"].default_value = 0.65
    nt.links.new(mix_col.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao.outputs["AO"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.80
    mr.inputs["To Max"].default_value = 0.98
    nt.links.new(n_micro.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    # Clean multi-scale rock bump (zero horizontal stripes!)
    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.65 if is_rock else 0.55
    b1.inputs["Distance"].default_value = 0.30
    nt.links.new(n_macro.outputs["Fac"], b1.inputs["Height"])

    b2 = nt.nodes.new("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.42
    b2.inputs["Distance"].default_value = 0.12
    nt.links.new(n_mid.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])

    b3 = nt.nodes.new("ShaderNodeBump")
    b3.inputs["Strength"].default_value = 0.25
    b3.inputs["Distance"].default_value = 0.03
    nt.links.new(n_micro.outputs["Fac"], b3.inputs["Height"])
    nt.links.new(b2.outputs["Normal"], b3.inputs["Normal"])
    nt.links.new(b3.outputs["Normal"], bsdf.inputs["Normal"])


def build_v3_metal_or_concrete(mat, base_col, dark_col, metallic=0.80, rough_min=0.18, rough_max=0.42,
                               dust=0.16, bump_str=0.18, ao_strength=0.65):
    """Monumental weathered concrete / machined aerospace metal — ZERO brick-patio look!"""
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.12 if metallic > 0.5 else 0.04
        bsdf.inputs["Coat Roughness"].default_value = 0.28
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Large weathering patches + fine brushed/cast micro-detail
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 0.65
    n_macro.inputs["Detail"].default_value = 8.0
    n_macro.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])

    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.inputs["Scale"].default_value = 6.5
    n_micro.inputs["Detail"].default_value = 10.0
    n_micro.inputs["Roughness"].default_value = 0.70
    nt.links.new(tc.outputs["Object"], n_micro.inputs["Vector"])

    ramp_c = nt.nodes.new("ShaderNodeValToRGB")
    ramp_c.color_ramp.elements[0].position = 0.25
    ramp_c.color_ramp.elements[0].color = (*dark_col, 1.0)
    ramp_c.color_ramp.elements[1].position = 0.78
    ramp_c.color_ramp.elements[1].color = (*base_col, 1.0)
    nt.links.new(n_macro.outputs["Fac"], ramp_c.inputs["Fac"])

    # AO crevice grounding (moderate so darks stay rich, not crushed black!)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 2.0
    ramp_ao = nt.nodes.new("ShaderNodeValToRGB")
    ramp_ao.color_ramp.elements[0].position = 0.18
    ramp_ao.color_ramp.elements[0].color = (0.30, 0.29, 0.28, 1.0)
    ramp_ao.color_ramp.elements[1].position = 0.85
    ramp_ao.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs["AO"], ramp_ao.inputs["Fac"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = 'RGBA'
    mix_ao.blend_type = 'MULTIPLY'
    mix_ao.inputs["Factor"].default_value = ao_strength
    nt.links.new(ramp_c.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(ramp_ao.outputs["Color"], mix_ao.inputs["B"])

    # Martian dust settled on upward faces
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Normal"], sep.inputs["Vector"])
    r_d = nt.nodes.new("ShaderNodeValToRGB")
    r_d.color_ramp.elements[0].position = 0.65
    r_d.color_ramp.elements[0].color = (0, 0, 0, 1)
    r_d.color_ramp.elements[1].position = 0.96
    r_d.color_ramp.elements[1].color = (dust, dust, dust, 1)
    nt.links.new(sep.outputs["Z"], r_d.inputs["Fac"])

    mix_d = nt.nodes.new("ShaderNodeMix")
    mix_d.data_type = 'RGBA'
    mix_d.inputs["B"].default_value = (0.30, 0.17, 0.105, 1.0)
    nt.links.new(r_d.outputs["Color"], mix_d.inputs["Factor"])
    nt.links.new(mix_ao.outputs["Result"], mix_d.inputs["A"])
    nt.links.new(mix_d.outputs["Result"], bsdf.inputs["Base Color"])

    # Crisp specular roughness variation
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = rough_min
    mr.inputs["To Max"].default_value = rough_max
    nt.links.new(n_macro.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_str
    bump.inputs["Distance"].default_value = 0.03
    nt.links.new(n_micro.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def build_refined_emission(mat, core_col, edge_col, strength=13.0, wave_scale=6.0):
    """Rich emissive glow with louver bars & Fresnel color roll-off (no flat white clipping!)."""
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.05, 0.05, 0.06, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.85
    bsdf.inputs["Roughness"].default_value = 0.32
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = 'RGBA'
    mix_col.inputs["A"].default_value = (*core_col, 1.0)
    mix_col.inputs["B"].default_value = (*edge_col, 1.0)
    nt.links.new(lw.outputs["Facing"], mix_col.inputs["Factor"])

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'Z'
    wave.inputs["Scale"].default_value = wave_scale
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.14
    ramp.color_ramp.elements[0].color = (0.06, 0.06, 0.06, 1.0)
    ramp.color_ramp.elements[1].position = 0.26
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])

    mix_e = nt.nodes.new("ShaderNodeMix")
    mix_e.data_type = 'RGBA'
    mix_e.inputs["A"].default_value = (0.0, 0.0, 0.0, 1.0)
    nt.links.new(ramp.outputs["Color"], mix_e.inputs["Factor"])
    nt.links.new(mix_col.outputs["Result"], mix_e.inputs["B"])

    if "Emission Color" in bsdf.inputs:
        nt.links.new(mix_e.outputs["Result"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = strength


def build_far_horizon_vista(col):
    """
    Carve a dramatic canyon gorge opening in the far-back rim + build jagged distant mega-peaks
    framing the low-hanging Ringed Gas Giant + 3 silhouetted distant comm-towers with red beacons!
    """
    for name in list(bpy.data.objects.keys()):
        if name.startswith("Vista_"):
            bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)

    # Carve a dramatic V-canyon gorge opening in the far-back crater wall (dist > 28m, angle ~128°)
    # so the distant cosmic twilight sky & Ringed Planet open up heroically behind the reactor tower!
    terr = bpy.data.objects.get("Terrain_Mars_Crater")
    if terr and terr.type == 'MESH':
        for v in terr.data.vertices:
            r = math.hypot(v.co.x, v.co.y)
            if r > 28.0:
                ang_deg = math.degrees(math.atan2(v.co.y, v.co.x))
                gorge = math.exp(-((ang_deg - 128.0) ** 2) / 950.0)
                t_r = min(1.0, (r - 28.0) / 18.0)
                v.co.z = v.co.z * (1.0 - 0.72 * gorge * t_r)
        terr.data.update()

    # 1. Flanking dramatic jagged mountain spires framing the gorge at R = 90..165m
    bm = bmesh.new()
    n_ang = 96
    n_rad = 18
    verts_grid = []
    for ir in range(n_rad):
        row = []
        r = 76.0 + (ir / (n_rad - 1)) * 95.0
        for ia in range(n_ang):
            ang = math.radians(30.0 + (ia / (n_ang - 1)) * 200.0)
            x = math.cos(ang) * r
            y = math.sin(ang) * r
            t_r = ir / (n_rad - 1)
            envelope = math.sin(t_r * math.pi)
            # Deep dramatic V-gorge around 128° so the Ringed Gas Giant hangs right between two mega-peaks!
            saddle = 1.0 - 0.88 * math.exp(-((math.degrees(ang) - 128.0) ** 2) / 520.0)
            peak_h = (
                24.0 * abs(math.sin(ang * 5.0 + 0.6))
                + 14.0 * abs(math.cos(ang * 10.5 - 0.4))
                + 7.0 * math.sin(r * 0.09 + ang * 14.0)
            ) * envelope * saddle
            z = -2.0 + peak_h + t_r * 4.0 * saddle
            row.append(bm.verts.new((x, y, z)))
        verts_grid.append(row)

    for ir in range(n_rad - 1):
        for ia in range(n_ang - 1):
            bm.faces.new((
                verts_grid[ir][ia],
                verts_grid[ir + 1][ia],
                verts_grid[ir + 1][ia + 1],
                verts_grid[ir][ia + 1],
            ))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Vista_MegaPeaks_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    peaks = bpy.data.objects.new("Vista_MegaPeaks", mesh)
    mat_t = bpy.data.materials.get("Mat_Mars_Terrain")
    if mat_t:
        peaks.data.materials.append(mat_t)
    link_only(peaks, col)

    # 2. 3 Distant Silhouetted Outpost Comm-Towers with Red Aviation Beacons on the far ridges
    tower_specs = [
        (math.radians(78), 118.0, 26.0),
        (math.radians(164), 128.0, 30.0),
        (math.radians(196), 112.0, 24.0),
    ]
    mat_steel = bpy.data.materials.get("Mat_Dark_Steel")
    mat_red = bpy.data.materials.get("Mat_Emit_Red")
    for idx, (ang, dist, z_base) in enumerate(tower_specs):
        tx, ty = math.cos(ang) * dist, math.sin(ang) * dist
        bm_t = bmesh.new()
        bmesh.ops.create_cone(bm_t, cap_ends=True, segments=6, radius1=1.4, radius2=0.25, depth=18.0,
                              matrix=Matrix.Translation((0, 0, 9.0)))
        mt = bpy.data.meshes.new(f"Vista_Tower_{idx}_Mesh")
        bm_t.to_mesh(mt)
        bm_t.free()
        to = bpy.data.objects.new(f"Vista_Tower_{idx}", mt)
        to.location = Vector((tx, ty, z_base))
        if mat_steel:
            to.data.materials.append(mat_steel)
        link_only(to, col)

        bm_b = bmesh.new()
        bmesh.ops.create_icosphere(bm_b, subdivisions=2, radius=0.55)
        mb = bpy.data.meshes.new(f"Vista_Beacon_{idx}_Mesh")
        bm_b.to_mesh(mb)
        bm_b.free()
        bo = bpy.data.objects.new(f"Vista_Beacon_{idx}", mb)
        bo.location = Vector((tx, ty, z_base + 18.5))
        if mat_red:
            bo.data.materials.append(mat_red)
        link_only(bo, col)


def upgrade_materials_iter2():
    m = bpy.data.materials
    if "Mat_Mars_Terrain" in m:
        build_v3_terrain_shader(m["Mat_Mars_Terrain"], is_rock=False)
    if "Mat_Mars_Rock" in m:
        build_v3_terrain_shader(m["Mat_Mars_Rock"], is_rock=True)
    if "Mat_Concrete_Armor" in m:
        build_v3_metal_or_concrete(
            m["Mat_Concrete_Armor"],
            base_col=(0.28, 0.29, 0.30), dark_col=(0.15, 0.16, 0.17),
            metallic=0.14, rough_min=0.52, rough_max=0.82, dust=0.22, bump_str=0.22, ao_strength=0.68
        )
    if "Mat_Dark_Steel" in m:
        # Lifted gunmetal steel so metallic highlights & sky reflections pop crisply!
        build_v3_metal_or_concrete(
            m["Mat_Dark_Steel"],
            base_col=(0.18, 0.20, 0.23), dark_col=(0.09, 0.10, 0.12),
            metallic=0.90, rough_min=0.18, rough_max=0.38, dust=0.10, bump_str=0.15, ao_strength=0.55
        )
    if "Mat_Titanium_Panel" in m:
        build_v3_metal_or_concrete(
            m["Mat_Titanium_Panel"],
            base_col=(0.50, 0.53, 0.57), dark_col=(0.30, 0.33, 0.36),
            metallic=0.86, rough_min=0.16, rough_max=0.36, dust=0.12, bump_str=0.16, ao_strength=0.55
        )
    if "Mat_Rover_White" in m:
        build_v3_metal_or_concrete(
            m["Mat_Rover_White"],
            base_col=(0.76, 0.75, 0.72), dark_col=(0.56, 0.55, 0.52),
            metallic=0.18, rough_min=0.24, rough_max=0.46, dust=0.14, bump_str=0.10, ao_strength=0.55
        )
    if "Mat_Hazard_Orange" in m:
        build_v3_metal_or_concrete(
            m["Mat_Hazard_Orange"],
            base_col=(0.76, 0.28, 0.045), dark_col=(0.48, 0.15, 0.025),
            metallic=0.28, rough_min=0.24, rough_max=0.46, dust=0.12, bump_str=0.14, ao_strength=0.55
        )
    if "Mat_Emit_Amber" in m:
        build_refined_emission(m["Mat_Emit_Amber"], (1.0, 0.62, 0.20), (1.0, 0.34, 0.04), strength=13.5, wave_scale=4.5)
    if "Mat_Emit_Cyan" in m:
        build_refined_emission(m["Mat_Emit_Cyan"], (0.42, 0.94, 1.0), (0.06, 0.68, 1.0), strength=15.0, wave_scale=7.0)


# ==============================================================================
# POST-GRADE (Tamed Vignette >= 0.86, Soft Emissive Bloom, Crisp Contrast)
# ==============================================================================
def load_png_rgb(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    bpy.data.images.remove(img)
    return arr.reshape((h, w, 4))[:, :, :3]


def save_png_rgb(arr, path):
    h, w, _ = arr.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr, 0.0, 1.0)
    img = bpy.data.images.new("V3Out", width=w, height=h, alpha=False)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


def box_blur(img, passes=4):
    x = img
    for _ in range(passes):
        x = (np.roll(x, -1, axis=0) + x * 2.0 + np.roll(x, 1, axis=0)) * 0.25
        x = (np.roll(x, -1, axis=1) + x * 2.0 + np.roll(x, 1, axis=1)) * 0.25
    return x


def cinema_grade_v3(arr, seed=1):
    h, w, _ = arr.shape
    # 1. Soft dual-scale bloom on true highlights (> 0.78)
    bright = np.clip((arr - 0.78) / 0.22, 0.0, 1.0)
    b_mid = box_blur(bright[::4, ::4, :], passes=4)
    b_wide = box_blur(bright[::8, ::8, :], passes=6)
    bloom_mid = np.repeat(np.repeat(b_mid, 4, axis=0), 4, axis=1)[:h, :w, :]
    bloom_wide = np.repeat(np.repeat(b_wide, 8, axis=0), 8, axis=1)[:h, :w, :]
    out = arr + bloom_mid * 0.28 + bloom_wide * 0.16

    # 2. Gentle S-curve (0.14 blend — preserves shadow detail!)
    out = np.clip(out, 0.0, 1.0)
    out = out * out * (3.0 - 2.0 * out) * 0.14 + out * 0.86

    # 3. Gentle vignette (>= 0.86 — never kills corners!)
    ys = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xs = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    rad2 = xs * xs + ys * ys * 0.85
    vig = np.clip(1.0 - 0.12 * np.clip(rad2 - 0.45, 0.0, 2.0), 0.86, 1.0)[:, :, None]
    out = out * vig

    # 4. Fine 35mm film grain
    rng = np.random.default_rng(seed)
    grain = rng.normal(0.0, 0.006, size=(h, w, 1)).astype(np.float32)
    return np.clip(out + grain, 0.0, 1.0)


def configure_cycles_workstation(scene, samples=64):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    if hasattr(scene.cycles, "denoiser"):
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.cycles.volume_bounces = 1
    scene.cycles.sample_clamp_indirect = 8.0
    if hasattr(scene.cycles, "volume_step_rate"):
        scene.cycles.volume_step_rate = 1.5


def render_preview_pair(scene, tag):
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    for f in (1, 350):
        t0 = time.time()
        raw_p = os.path.join(DIR_PREVIEW, f"{tag}_raw_f{f:04d}.png")
        grd_p = os.path.join(DIR_PREVIEW, f"{tag}_graded_f{f:04d}.png")
        scene.frame_set(f)
        scene.render.filepath = raw_p
        bpy.ops.render.render(write_still=True)
        arr = cinema_grade_v3(load_png_rgb(raw_p), seed=f)
        save_png_rgb(arr, grd_p)
        luma = float(np.median(0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]))
        print(f"[{tag}] f{f:04d} rendered in {time.time()-t0:.2f}s | median_luma={luma:.3f} -> {grd_p}", flush=True)


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    scene = bpy.context.scene
    sky_col = get_or_make_col("08_Sky_Vista")

    # Apply Iteration 1 always
    build_epic_world_sky(scene)
    build_celestial_backdrop(sky_col)
    upgrade_lighting_iter1(scene)

    if "--iter1" in args:
        scene.render.engine = 'BLENDER_EEVEE'
        scene.eevee.taa_render_samples = 24
        if hasattr(scene.eevee, "use_raytracing"):
            scene.eevee.use_raytracing = True
        render_preview_pair(scene, "iter1")
        return

    # Apply Iteration 2 on top of Iteration 1
    upgrade_materials_iter2()
    build_far_horizon_vista(sky_col)

    if "--iter2" in args:
        scene.render.engine = 'BLENDER_EEVEE'
        scene.eevee.taa_render_samples = 24
        if hasattr(scene.eevee, "use_raytracing"):
            scene.eevee.use_raytracing = True
        bpy.ops.wm.save_as_mainfile(filepath=WORKSTATION_BLEND)
        render_preview_pair(scene, "iter2")
        return

    # Eliminate Cycles shadow terminator artifacts on smooth Martian terrain & vista peaks
    for tname in ("Terrain_Mars_Crater", "Vista_MegaPeaks"):
        tobj = bpy.data.objects.get(tname)
        if tobj and tobj.type == 'MESH':
            if hasattr(tobj, "shadow_terminator_geometry_offset"):
                tobj.shadow_terminator_geometry_offset = 0.18
            if hasattr(tobj, "shadow_terminator_shading_offset"):
                tobj.shadow_terminator_shading_offset = 0.28
            if tname == "Terrain_Mars_Crater" and "SmoothSubdiv" not in tobj.modifiers:
                sub = tobj.modifiers.new(name="SmoothSubdiv", type='SUBSURF')
                sub.levels = 1
                sub.render_levels = 1

    if "--iter3-cycles" in args:
        configure_cycles_workstation(scene, samples=32)
        bpy.ops.wm.save_as_mainfile(filepath=WORKSTATION_BLEND)
        print(f"[ITER3] Saved Cycles workstation blend: {WORKSTATION_BLEND}", flush=True)
        # Verify f0001 in Cycles (f0350 shares identical lookdev)
        scene.render.resolution_x = 1920
        scene.render.resolution_y = 1080
        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.color_mode = 'RGB'
        t0 = time.time()
        raw_p = os.path.join(DIR_PREVIEW, "iter3_cycles_v2_raw_f0001.png")
        grd_p = os.path.join(DIR_PREVIEW, "iter3_cycles_v2_graded_f0001.png")
        scene.frame_set(1)
        scene.render.filepath = raw_p
        bpy.ops.render.render(write_still=True)
        arr = cinema_grade_v3(load_png_rgb(raw_p), seed=1)
        save_png_rgb(arr, grd_p)
        luma = float(np.median(0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]))
        print(f"[iter3_cycles_v2] f0001 rendered in {time.time()-t0:.2f}s | median_luma={luma:.3f} -> {grd_p}", flush=True)


if __name__ == "__main__":
    main()
