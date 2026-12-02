"""
ARES-IX Mars Deep-Core Reactor Base & Heavy Mech-Rover
High-density procedural Blender 5.x scene builder with semantic collections,
explodable modular hierarchy, PBR materials, cinematic camera rig, and
staggered exploded-view disassembly + reassembly animation (16:9, 30fps, 450f).
"""

import bpy
import bmesh
import math
import os
import random
from mathutils import Vector, Euler, Matrix

# ==============================================================================
# 0. SCENE RESET & GLOBALS
# ==============================================================================
random.seed(42)
OUTPUT_BLEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mars_mech_breakdown.blend")

FPS = 30
FRAME_START = 1
FRAME_END = 450  # 15.0 seconds @ 30fps

# Explode animation keyframe timings
# f1..120   : assembled (hero hook + wipe to clay/wire)
# f121..210 : staggered outward/upward explosion
# f211..245 : floating exploded hold (slow drift)
# f246..345 : staggered spring reassembly
# f346..450 : assembled (wipe back to final + hero settle)
EXPLODE_START = 120
EXPLODE_PEAK = 215
HOLD_END = 245
REASSEMBLE_END = 345


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_obj(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


# ==============================================================================
# 1. PROCEDURAL PBR MATERIALS
# ==============================================================================
def create_materials():
    mats = {}

    def new_pbr(name, base_color, metallic=0.0, roughness=0.5, dust_amount=0.25,
                noise_scale=12.0, bump_strength=0.15, emission=None, emission_strength=0.0):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (600, 0)

        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (260, 0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        if emission is not None and emission_strength > 0.0:
            bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
                bsdf.inputs["Emission Strength"].default_value = emission_strength
            return mat

        # Procedural micro-variation + Martian dust on upward faces
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-820, 0)

        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.location = (-580, 120)
        noise.inputs["Scale"].default_value = noise_scale
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.65
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

        # Base color variation
        mix_var = nt.nodes.new("ShaderNodeMix")
        mix_var.data_type = 'RGBA'
        mix_var.location = (-280, 220)
        c_dark = tuple(max(0.0, c * 0.72) for c in base_color)
        mix_var.inputs["A"].default_value = (*c_dark, 1.0)
        mix_var.inputs["B"].default_value = (*base_color, 1.0)
        nt.links.new(noise.outputs["Fac"], mix_var.inputs["Factor"])

        # Martian dust on top-facing normals
        if dust_amount > 0.0:
            geom = nt.nodes.new("ShaderNodeNewGeometry")
            geom.location = (-820, -220)
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            sep.location = (-600, -220)
            nt.links.new(geom.outputs["Normal"], sep.inputs["Vector"])

            ramp = nt.nodes.new("ShaderNodeValToRGB")
            ramp.location = (-380, -220)
            ramp.color_ramp.elements[0].position = 0.55
            ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
            ramp.color_ramp.elements[1].position = 0.92
            ramp.color_ramp.elements[1].color = (dust_amount, dust_amount, dust_amount, 1)
            nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])

            mix_dust = nt.nodes.new("ShaderNodeMix")
            mix_dust.data_type = 'RGBA'
            mix_dust.location = (-40, 180)
            mix_dust.inputs["B"].default_value = (0.42, 0.19, 0.11, 1.0)  # Martian iron-oxide dust
            nt.links.new(ramp.outputs["Color"], mix_dust.inputs["Factor"])
            nt.links.new(mix_var.outputs["Result"], mix_dust.inputs["A"])
            nt.links.new(mix_dust.outputs["Result"], bsdf.inputs["Base Color"])
        else:
            nt.links.new(mix_var.outputs["Result"], bsdf.inputs["Base Color"])

        # Roughness variation
        map_r = nt.nodes.new("ShaderNodeMapRange")
        map_r.location = (-120, -20)
        map_r.inputs["To Min"].default_value = max(0.08, roughness - 0.18)
        map_r.inputs["To Max"].default_value = min(0.98, roughness + 0.18)
        nt.links.new(noise.outputs["Fac"], map_r.inputs["Value"])
        nt.links.new(map_r.outputs["Result"], bsdf.inputs["Roughness"])

        # Micro bump
        if bump_strength > 0.0:
            bump = nt.nodes.new("ShaderNodeBump")
            bump.location = (20, -200)
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.05
            nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        return mat

    # Terrain: layered Martian rust rock & dust
    mats["mars_terrain"] = new_pbr("Mat_Mars_Terrain", (0.36, 0.14, 0.075), metallic=0.0,
                                   roughness=0.92, dust_amount=0.35, noise_scale=2.2, bump_strength=0.45)
    mats["mars_rock"] = new_pbr("Mat_Mars_Rock", (0.20, 0.09, 0.055), metallic=0.0,
                                roughness=0.88, dust_amount=0.40, noise_scale=5.0, bump_strength=0.55)
    # Structural metals & concrete
    mats["concrete_armor"] = new_pbr("Mat_Concrete_Armor", (0.32, 0.30, 0.28), metallic=0.10,
                                     roughness=0.72, dust_amount=0.30, noise_scale=4.5, bump_strength=0.22)
    mats["dark_steel"] = new_pbr("Mat_Dark_Steel", (0.11, 0.12, 0.13), metallic=0.88,
                                 roughness=0.38, dust_amount=0.18, noise_scale=8.0, bump_strength=0.12)
    mats["titanium_panel"] = new_pbr("Mat_Titanium_Panel", (0.52, 0.54, 0.56), metallic=0.82,
                                     roughness=0.34, dust_amount=0.20, noise_scale=6.0, bump_strength=0.10)
    mats["nasa_white"] = new_pbr("Mat_Rover_White", (0.76, 0.74, 0.70), metallic=0.15,
                                 roughness=0.42, dust_amount=0.22, noise_scale=10.0, bump_strength=0.08)
    mats["hazard_orange"] = new_pbr("Mat_Hazard_Orange", (0.78, 0.28, 0.04), metallic=0.25,
                                    roughness=0.45, dust_amount=0.18, noise_scale=9.0, bump_strength=0.10)
    mats["gold_foil"] = new_pbr("Mat_Gold_Foil", (0.85, 0.60, 0.14), metallic=0.95,
                                roughness=0.24, dust_amount=0.05, noise_scale=18.0, bump_strength=0.35)
    mats["rubber_tire"] = new_pbr("Mat_Rubber_Tire", (0.06, 0.055, 0.055), metallic=0.05,
                                  roughness=0.82, dust_amount=0.45, noise_scale=16.0, bump_strength=0.25)
    mats["solar_blue"] = new_pbr("Mat_Solar_Panel", (0.04, 0.09, 0.22), metallic=0.75,
                                 roughness=0.16, dust_amount=0.08, noise_scale=24.0, bump_strength=0.05)

    # Emissive accents (warm amber bays + cyan reactor core + red beacons)
    mats["emit_amber"] = new_pbr("Mat_Emit_Amber", (1.0, 0.55, 0.14),
                                 emission=(1.0, 0.48, 0.10), emission_strength=14.0)
    mats["emit_cyan"] = new_pbr("Mat_Emit_Cyan", (0.18, 0.85, 1.0),
                                emission=(0.12, 0.78, 1.0), emission_strength=18.0)
    mats["emit_white"] = new_pbr("Mat_Emit_White", (1.0, 0.96, 0.88),
                                 emission=(1.0, 0.95, 0.85), emission_strength=16.0)
    mats["emit_red"] = new_pbr("Mat_Emit_Red", (1.0, 0.12, 0.08),
                               emission=(1.0, 0.10, 0.05), emission_strength=12.0)

    return mats


# ==============================================================================
# 2. GEOMETRY HELPERS (HIGH-DENSITY HARD-SURFACE PRIMITIVES)
# ==============================================================================
def create_mesh_obj(name, bm, col, mat, location=(0, 0, 0), rotation=(0, 0, 0), bevel_width=0.0, smooth=False):
    if bevel_width > 0.0 and len(bm.edges) > 0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel_width,
            segments=2,
            affect='EDGES',
            clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(rotation, 'XYZ')
    if mat is not None:
        obj.data.materials.append(mat)
    link_obj(obj, col)
    return obj


def add_box(bm, size=(1, 1, 1), center=(0, 0, 0), rot=(0, 0, 0)):
    mat = Matrix.Translation(Vector(center)) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    mat = mat @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def add_cyl(bm, radius=1.0, depth=1.0, segs=16, center=(0, 0, 0), rot=(0, 0, 0)):
    mat = Matrix.Translation(Vector(center)) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius, radius2=radius, depth=depth, matrix=mat
    )


def add_frustum(bm, r1=1.0, r2=0.7, depth=1.0, segs=16, center=(0, 0, 0), rot=(0, 0, 0)):
    mat = Matrix.Translation(Vector(center)) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth, matrix=mat
    )


def add_beam_between(bm, p1, p2, thickness=0.14):
    v1 = Vector(p1)
    v2 = Vector(p2)
    diff = v2 - v1
    length = diff.length
    if length < 1e-4:
        return
    mid = (v1 + v2) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(diff.normalized())
    mat = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    mat = mat @ Matrix.Diagonal((thickness, thickness, length, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def add_truss_span(bm, p1, p2, width=1.4, height=1.2, bays=6, chord_t=0.14, diag_t=0.09):
    """Build a genuine 3D open-web lattice truss bridge between two points."""
    v1 = Vector(p1)
    v2 = Vector(p2)
    axis = v2 - v1
    length = axis.length
    if length < 0.2:
        return
    fwd = axis.normalized()
    up = Vector((0, 0, 1))
    right = fwd.cross(up)
    if right.length < 1e-3:
        right = Vector((1, 0, 0))
    else:
        right.normalize()
    up = right.cross(fwd).normalized()

    hw = width * 0.5
    hh = height * 0.5

    # 4 longitudinal main chords
    corners = [(-hw, -hh), (hw, -hh), (-hw, hh), (hw, hh)]
    for cx, cz in corners:
        off = right * cx + up * cz
        add_beam_between(bm, v1 + off, v2 + off, chord_t)

    # Vertical posts, cross-braces, and Warren diagonals
    for i in range(bays + 1):
        t = i / bays
        c = v1.lerp(v2, t)
        bl = c - right * hw - up * hh
        br = c + right * hw - up * hh
        tl = c - right * hw + up * hh
        tr = c + right * hw + up * hh
        add_beam_between(bm, bl, br, diag_t * 1.1)
        add_beam_between(bm, tl, tr, diag_t * 0.9)
        add_beam_between(bm, bl, tl, diag_t)
        add_beam_between(bm, br, tr, diag_t)

        if i < bays:
            c2 = v1.lerp(v2, (i + 1) / bays)
            bl2 = c2 - right * hw - up * hh
            br2 = c2 + right * hw - up * hh
            tl2 = c2 - right * hw + up * hh
            tr2 = c2 + right * hw + up * hh
            if i % 2 == 0:
                add_beam_between(bm, bl, tl2, diag_t)
                add_beam_between(bm, br, tr2, diag_t)
                add_beam_between(bm, bl, br2, diag_t * 0.8)
            else:
                add_beam_between(bm, tl, bl2, diag_t)
                add_beam_between(bm, tr, br2, diag_t)
                add_beam_between(bm, br, bl2, diag_t * 0.8)


def tag_explodable(obj, offset_vec, rot_deg=(0, 0, 0), wave=0.0):
    """Store disassembly metadata on object so animation pass can bake clean keyframes."""
    obj["exp_dx"] = float(offset_vec[0])
    obj["exp_dy"] = float(offset_vec[1])
    obj["exp_dz"] = float(offset_vec[2])
    obj["exp_rx"] = float(math.radians(rot_deg[0]))
    obj["exp_ry"] = float(math.radians(rot_deg[1]))
    obj["exp_rz"] = float(math.radians(rot_deg[2]))
    obj["exp_wave"] = float(wave)  # 0.0 (first out / last in) .. 0.45 (last out / first in)


# ==============================================================================
# 3. BUILD 01_TERRAIN — MARTIAN CRATER BASIN & BLAST APRON
# ==============================================================================
def build_terrain(col, mats):
    # High-res crater floor with terraced canyon rim walls
    bm = bmesh.new()
    grid_n = 110
    size = 130.0
    bmesh.ops.create_grid(bm, x_segments=grid_n, y_segments=grid_n, size=size * 0.5)

    for v in bm.verts:
        x, y = v.co.x, v.co.y
        r = math.hypot(x, y)
        # Flat central basin (r < 22m), steep terraced Martian canyon walls outside
        if r < 18.0:
            z = -0.35 + 0.08 * math.sin(x * 0.35) * math.cos(y * 0.35)
        else:
            t = min(1.0, (r - 18.0) / 36.0)
            ridge = (t ** 1.65) * 18.0
            # Canyon corridor opening slightly on front-right (+X, -Y) for dramatic camera sightline
            angle = math.atan2(y, x)
            cam_gap = math.exp(-((angle + 0.85) ** 2) / 0.35)
            ridge *= (1.0 - 0.65 * cam_gap)
            # Layered Martian sedimentary strata + rough noise
            strata = 0.75 * math.sin(ridge * 1.45)
            rough = (
                0.65 * math.sin(x * 0.23 + y * 0.19)
                + 0.35 * math.cos(x * 0.51 - y * 0.43)
                + 0.18 * math.sin(x * 1.15 + y * 0.95)
            )
            z = -0.35 + ridge + strata * 0.4 + rough * t
        v.co.z = z

    terrain = create_mesh_obj("Terrain_Mars_Crater", bm, col, mats["mars_terrain"], smooth=True)

    # Central reinforced concrete blast apron & foundation pad
    bm_pad = bmesh.new()
    add_cyl(bm_pad, radius=14.5, depth=0.6, segs=32, center=(0, 0, -0.25))
    add_cyl(bm_pad, radius=6.8, depth=0.9, segs=24, center=(0, 0, -0.05))
    # Front rover staging causeway apron (+X, -Y direction)
    add_box(bm_pad, size=(12.0, 6.2, 0.45), center=(11.5, -10.5, -0.15), rot=(0, 0, -math.radians(42)))
    pad = create_mesh_obj("Terrain_Concrete_Pad", bm_pad, col, mats["concrete_armor"], bevel_width=0.05)

    # Scattered basalt boulders around crater basin
    bm_rocks = bmesh.new()
    for i in range(55):
        ang = random.uniform(0, math.tau)
        dist = random.uniform(16.5, 42.0)
        rx = math.cos(ang) * dist
        ry = math.sin(ang) * dist
        # Keep front camera corridor clean
        if abs(ang + 0.85) < 0.38 and dist < 28.0:
            continue
        rad = random.uniform(0.45, 2.2)
        rz = -0.2 + max(0.0, (dist - 18.0) / 36.0) ** 1.65 * 14.0
        mat = (
            Matrix.Translation(Vector((rx, ry, rz)))
            @ Euler((random.uniform(0, 3), random.uniform(0, 3), random.uniform(0, 3)), 'XYZ').to_matrix().to_4x4()
            @ Matrix.Diagonal((rad * random.uniform(0.8, 1.4), rad * random.uniform(0.7, 1.3), rad * random.uniform(0.5, 0.9), 1.0))
        )
        bmesh.ops.create_icosphere(bm_rocks, subdivisions=2, radius=1.0, matrix=mat)
    create_mesh_obj("Terrain_Basalt_Boulders", bm_rocks, col, mats["mars_rock"], smooth=True)
    return terrain, pad


# ==============================================================================
# 4. BUILD 02_CORE_REACTOR — CENTRAL MAGNETIC-CONFINEMENT TOWER
# ==============================================================================
def build_core_reactor(col, mats):
    objs = []

    # 2A. Inner Glowing Plasma Column (stays anchored at center as visual heart)
    bm_core = bmesh.new()
    add_cyl(bm_core, radius=1.15, depth=18.5, segs=24, center=(0, 0, 9.6))
    core_plasma = create_mesh_obj("Core_Plasma_Column", bm_core, col, mats["emit_cyan"])
    tag_explodable(core_plasma, (0, 0, 0.0), wave=0.45)
    objs.append(core_plasma)

    # 2B. Stacked Toroidal Accelerator Coils (explode vertically along Z!)
    for idx in range(7):
        z = 2.2 + idx * 2.45
        bm_coil = bmesh.new()
        r_outer = 2.55 if idx % 2 == 0 else 2.25
        add_cyl(bm_coil, radius=r_outer, depth=0.58, segs=24, center=(0, 0, 0))
        # 8 bolted clamp lugs around each coil
        for k in range(8):
            a = k * (math.tau / 8.0)
            add_box(bm_coil, size=(0.48, 0.36, 0.85),
                    center=(math.cos(a) * r_outer, math.sin(a) * r_outer, 0), rot=(0, 0, a))
        coil = create_mesh_obj(f"Core_Accel_Coil_{idx:02d}", bm_coil, col,
                               mats["titanium_panel"] if idx % 2 == 0 else mats["gold_foil"],
                               location=(0, 0, z), bevel_width=0.03)
        tag_explodable(coil, (0, 0, (idx - 2.5) * 1.15 + 2.0), rot_deg=(0, 0, 22 if idx % 2 == 0 else -22), wave=0.32)
        objs.append(coil)

    # 2C. 6 Radial Armored Cooling Fins & Vertical Cryo Manifolds (split radially!)
    for i in range(6):
        ang = i * (math.tau / 6.0)
        ca, sa = math.cos(ang), math.sin(ang)
        bm_fin = bmesh.new()
        # Main vertical armored spine
        add_box(bm_fin, size=(1.6, 0.55, 16.5), center=(3.15, 0, 8.8))
        # Horizontal radiator louvers along spine
        for j in range(14):
            add_box(bm_fin, size=(1.95, 0.82, 0.22), center=(3.35, 0, 2.0 + j * 1.05))
        # Twin cryogenic pipes beside the spine
        add_cyl(bm_fin, radius=0.16, depth=15.5, segs=12, center=(2.45, 0.45, 8.5))
        add_cyl(bm_fin, radius=0.16, depth=15.5, segs=12, center=(2.45, -0.45, 8.5))
        # Base foot anchor
        add_box(bm_fin, size=(2.6, 1.3, 1.8), center=(3.7, 0, 0.9))

        fin = create_mesh_obj(f"Core_Armor_Fin_{i:02d}", bm_fin, col, mats["dark_steel"],
                              location=(0, 0, 0), rotation=(0, 0, ang), bevel_width=0.03)
        tag_explodable(fin, (ca * 4.8, sa * 4.8, 1.4), wave=0.38)
        objs.append(fin)

        # Emissive vertical status strip on each fin
        bm_strip = bmesh.new()
        add_box(bm_strip, size=(0.14, 0.16, 13.5), center=(4.15, 0, 8.8))
        strip = create_mesh_obj(f"Core_Fin_Light_{i:02d}", bm_strip, col, mats["emit_amber"],
                                location=(0, 0, 0), rotation=(0, 0, ang))
        tag_explodable(strip, (ca * 5.6, sa * 5.6, 1.8), wave=0.28)
        objs.append(strip)

    # 2D. Upper Lattice Crown & Telemetry Mast (lifts high upward!)
    bm_mast = bmesh.new()
    # 4-legged tapered lattice spire
    h0, h1 = 18.5, 29.5
    r0, r1 = 2.4, 0.55
    for k in range(4):
        a = k * (math.tau / 4.0) + math.pi / 4.0
        a_next = (k + 1) * (math.tau / 4.0) + math.pi / 4.0
        p0 = (math.cos(a) * r0, math.sin(a) * r0, h0)
        p1 = (math.cos(a) * r1, math.sin(a) * r1, h1)
        add_beam_between(bm_mast, p0, p1, 0.22)
        # Cross bracing along 5 tiers
        for tier in range(5):
            t0 = tier / 5.0
            t1 = (tier + 1) / 5.0
            ra = r0 + (r1 - r0) * t0
            rb = r0 + (r1 - r0) * t1
            za = h0 + (h1 - h0) * t0
            zb = h0 + (h1 - h0) * t1
            q0 = (math.cos(a) * ra, math.sin(a) * ra, za)
            q1 = (math.cos(a_next) * ra, math.sin(a_next) * ra, za)
            q2 = (math.cos(a_next) * rb, math.sin(a_next) * rb, zb)
            add_beam_between(bm_mast, q0, q1, 0.12)
            add_beam_between(bm_mast, q0, q2, 0.10)
    # Dish & beacon mount
    add_cyl(bm_mast, radius=1.9, depth=0.35, segs=18, center=(0, 0, 19.0))
    add_cyl(bm_mast, radius=0.14, depth=4.5, segs=10, center=(0, 0, 31.2))
    # Tilted radar dish
    add_frustum(bm_mast, r1=1.8, r2=0.35, depth=0.65, segs=20, center=(1.4, 0, 25.2), rot=(0, math.radians(58), 0))
    mast = create_mesh_obj("Core_Lattice_Mast", bm_mast, col, mats["dark_steel"], bevel_width=0.02)
    tag_explodable(mast, (0, 0, 5.8), rot_deg=(0, 0, 22), wave=0.18)
    objs.append(mast)

    # Top red warning beacon
    bm_bcn = bmesh.new()
    add_cyl(bm_bcn, radius=0.32, depth=0.45, segs=12, center=(0, 0, 33.5))
    bcn = create_mesh_obj("Core_Top_Beacon", bm_bcn, col, mats["emit_red"])
    tag_explodable(bcn, (0, 0, 7.2), wave=0.10)
    objs.append(bcn)

    return objs


# ==============================================================================
# 5. BUILD 03_CONCENTRIC_RINGS — DOUBLE-DECK SUSPENDED INDUSTRIAL RINGS
# ==============================================================================
def build_concentric_rings(col, mats):
    """
    Two stacked concentric segmented rings (inspired by the X tweet):
    - Lower Heavy Ring: R=10.5m, Z=5.8m, 12 explodable armored deck sectors + under-truss
    - Upper Operations Ring: R=14.2m, Z=12.4m, 16 explodable sectors + railings + radial spoke trusses
    """
    objs = []

    ring_specs = [
        {"name": "Lower", "radius": 10.2, "width": 2.6, "thick": 0.95, "z": 5.6, "sectors": 12, "dz_exp": 3.2, "dr_exp": 4.2, "wave": 0.25},
        {"name": "Upper", "radius": 13.8, "width": 3.0, "thick": 1.15, "z": 12.2, "sectors": 16, "dz_exp": 7.8, "dr_exp": 5.6, "wave": 0.14},
    ]

    for spec in ring_specs:
        R = spec["radius"]
        W = spec["width"]
        H = spec["thick"]
        Z = spec["z"]
        N = spec["sectors"]
        d_ang = math.tau / N

        for i in range(N):
            ang = i * d_ang
            ca, sa = math.cos(ang), math.sin(ang)
            arc_len = R * d_ang * 0.91  # small crisp panel seam gap between sectors

            bm = bmesh.new()
            # Main armored deck slab
            add_box(bm, size=(W, arc_len, H * 0.55), center=(0, 0, 0))
            # Recessed top walkway grating strip
            add_box(bm, size=(W * 0.52, arc_len * 0.94, H * 0.22), center=(0, 0, H * 0.34))
            # Outer & inner armored curb walls
            add_box(bm, size=(0.35, arc_len, H * 0.95), center=(W * 0.45, 0, H * 0.12))
            add_box(bm, size=(0.35, arc_len, H * 0.85), center=(-W * 0.45, 0, H * 0.08))
            # Under-deck structural ribs & pressure tanks
            for r_off in (-arc_len * 0.32, 0.0, arc_len * 0.32):
                add_box(bm, size=(W * 0.95, 0.24, H * 0.68), center=(0, r_off, -H * 0.48))
            add_cyl(bm, radius=0.32, depth=arc_len * 0.72, segs=10, center=(0, 0, -H * 0.65), rot=(math.pi / 2, 0, 0))

            # Safety railings on outer edge
            for post_y in (-arc_len * 0.4, 0.0, arc_len * 0.4):
                add_box(bm, size=(0.07, 0.07, 0.95), center=(W * 0.48, post_y, H * 0.85))
            add_box(bm, size=(0.06, arc_len * 0.95, 0.06), center=(W * 0.48, 0, H * 1.28))
            add_box(bm, size=(0.06, arc_len * 0.95, 0.06), center=(W * 0.48, 0, H * 0.88))

            mat = mats["concrete_armor"] if i % 3 != 0 else mats["titanium_panel"]
            sec = create_mesh_obj(
                f"Ring_{spec['name']}_Sector_{i:02d}", bm, col, mat,
                location=(ca * R, sa * R, Z), rotation=(0, 0, ang), bevel_width=0.03
            )
            # Alternate subtle Z stagger so exploded ring looks dynamic & sculptural
            z_jitter = 1.1 if i % 2 == 0 else -0.4
            tag_explodable(
                sec,
                (ca * spec["dr_exp"], sa * spec["dr_exp"], spec["dz_exp"] + z_jitter),
                rot_deg=(0, -8 if spec["name"] == "Upper" else 5, 0),
                wave=spec["wave"] + (i % 4) * 0.025,
            )
            objs.append(sec)

            # Rim warning light bar on every second sector
            if i % 2 == 0:
                bm_l = bmesh.new()
                add_box(bm_l, size=(0.12, arc_len * 0.42, 0.14), center=(W * 0.64, 0, 0.0))
                l_obj = create_mesh_obj(
                    f"Ring_{spec['name']}_Light_{i:02d}", bm_l, col, mats["emit_amber"],
                    location=(ca * R, sa * R, Z), rotation=(0, 0, ang)
                )
                tag_explodable(l_obj, (ca * (spec["dr_exp"] + 1.4), sa * (spec["dr_exp"] + 1.4), spec["dz_exp"] + z_jitter), wave=spec["wave"] - 0.04)
                objs.append(l_obj)

        # 6 Radial Open-Web Spoke Trusses connecting Central Core to this Ring
        for s_idx in range(6):
            ang = s_idx * (math.tau / 6.0) + (math.pi / 6.0 if spec["name"] == "Upper" else 0.0)
            ca, sa = math.cos(ang), math.sin(ang)
            bm_sp = bmesh.new()
            p_in = (ca * 3.8, sa * 3.8, Z - 0.4)
            p_out = (ca * (R - W * 0.5), sa * (R - W * 0.5), Z - 0.4)
            add_truss_span(bm_sp, p_in, p_out, width=1.1, height=1.0, bays=5, chord_t=0.14, diag_t=0.08)
            sp = create_mesh_obj(f"Ring_{spec['name']}_Spoke_{s_idx:02d}", bm_sp, col, mats["dark_steel"])
            tag_explodable(sp, (ca * (spec["dr_exp"] * 0.55), sa * (spec["dr_exp"] * 0.55), spec["dz_exp"] - 1.2), wave=spec["wave"] + 0.06)
            objs.append(sp)

    # Vertical heavy support columns linking Lower Ring to Upper Ring (6 pylons)
    for k in range(6):
        ang = k * (math.tau / 6.0)
        ca, sa = math.cos(ang), math.sin(ang)
        bm_col = bmesh.new()
        add_truss_span(bm_col, (ca * 10.6, sa * 10.6, 0.0), (ca * 13.0, sa * 13.0, 12.0),
                       width=1.0, height=1.0, bays=6, chord_t=0.16, diag_t=0.09)
        pylon = create_mesh_obj(f"Ring_Support_Pylon_{k:02d}", bm_col, col, mats["dark_steel"])
        tag_explodable(pylon, (ca * 3.6, sa * 3.6, 2.2), wave=0.30)
        objs.append(pylon)

    return objs


# ==============================================================================
# 6. BUILD 04_PERIMETER_BUNKERS — 4 INDUSTRIAL HABITAT BAYS & TRUSS BRIDGES
# ==============================================================================
def build_perimeter_bunkers(col, mats):
    objs = []
    # 4 angular cliffside industrial modules around the basin (leaving front-right open for Rover & Camera)
    bunker_angles = [math.radians(28), math.radians(118), math.radians(205), math.radians(268)]

    for idx, ang in enumerate(bunker_angles):
        ca, sa = math.cos(ang), math.sin(ang)
        dist = 23.5
        bx, by = ca * dist, sa * dist
        bz = 2.8 if idx % 2 == 0 else 4.2

        # Main brutalist bunker shell
        bm = bmesh.new()
        add_box(bm, size=(8.2, 10.8, 6.2), center=(0, 0, 3.1))
        # Upper stepped command deck
        add_box(bm, size=(5.6, 7.2, 2.8), center=(0.9, 0.5, 7.5))
        # Sloped armored buttresses
        for sy in (-4.4, -1.6, 1.6, 4.4):
            add_box(bm, size=(2.4, 0.75, 5.4), center=(-4.2, sy, 2.4), rot=(0, math.radians(18), 0))
        # Roof HVAC cooling units & exhaust stacks
        add_box(bm, size=(2.2, 3.4, 1.1), center=(1.4, -1.8, 9.4))
        add_cyl(bm, radius=0.45, depth=2.8, segs=12, center=(2.4, 2.2, 10.1))
        add_cyl(bm, radius=0.45, depth=2.8, segs=12, center=(2.4, 0.9, 10.1))

        bunker = create_mesh_obj(
            f"Bunker_Shell_{idx:02d}", bm, col, mats["concrete_armor"],
            location=(bx, by, bz), rotation=(0, 0, ang), bevel_width=0.08
        )
        tag_explodable(bunker, (ca * 7.5, sa * 7.5, 3.2), wave=0.35)
        objs.append(bunker)

        # Glowing warm amber interior hangar bay window (signature X-tweet cold/warm contrast!)
        bm_win = bmesh.new()
        add_box(bm_win, size=(0.45, 5.8, 2.4), center=(-4.15, 0, 3.2))
        add_box(bm_win, size=(0.35, 3.6, 0.9), center=(-1.95, 0.5, 7.6))
        win = create_mesh_obj(
            f"Bunker_EmissiveBay_{idx:02d}", bm_win, col, mats["emit_amber"],
            location=(bx, by, bz), rotation=(0, 0, ang)
        )
        tag_explodable(win, (ca * 6.2, sa * 6.2, 3.8), wave=0.28)
        objs.append(win)

        # Roof solar/radiator wing array (pops straight up!)
        bm_sol = bmesh.new()
        for k in range(3):
            add_box(bm_sol, size=(2.8, 1.4, 0.10), center=(0.4, -2.5 + k * 2.5, 9.6), rot=(0, math.radians(-22), 0))
        sol = create_mesh_obj(
            f"Bunker_SolarArray_{idx:02d}", bm_sol, col, mats["solar_blue"],
            location=(bx, by, bz), rotation=(0, 0, ang)
        )
        tag_explodable(sol, (ca * 7.5, sa * 7.5, 8.4), wave=0.12)
        objs.append(sol)

        # Truss bridge linking bunker to Upper or Lower Ring
        z_ring = 12.0 if idx % 2 == 1 else 5.8
        r_ring = 15.0 if idx % 2 == 1 else 11.4
        bm_br = bmesh.new()
        p1 = (ca * r_ring, sa * r_ring, z_ring)
        p2 = (ca * (dist - 4.0), sa * (dist - 4.0), bz + 3.2)
        add_truss_span(bm_br, p1, p2, width=1.6, height=1.4, bays=6, chord_t=0.15, diag_t=0.09)
        br = create_mesh_obj(f"Bunker_Bridge_{idx:02d}", bm_br, col, mats["dark_steel"])
        tag_explodable(br, (ca * 5.2, sa * 5.2, 4.8), wave=0.22)
        objs.append(br)

    return objs


# ==============================================================================
# 7. BUILD 05_HEAVY_ROVER — HERO 6-WHEEL HARD-SURFACE MARS MECH-ROVER
# ==============================================================================
def build_heavy_rover(col, mats):
    """
    Detailed multi-part heavy Mars exploration rover staged on the front apron
    (centered around (11.5, -10.5, 0.1), rotated toward camera for dramatic readability).
    Every subsystem (chassis, armor shell, 6 wheels, suspension, RTG pack, drill arm, dish)
    explodes independently!
    """
    objs = []
    base_pos = Vector((11.5, -10.5, 0.12))
    base_rot = Euler((0, 0, math.radians(-130)), 'XYZ')
    rot_m = base_rot.to_matrix()

    def local_to_world(v):
        return base_pos + rot_m @ Vector(v)

    def dir_to_world(v):
        return rot_m @ Vector(v)

    # 5A. Inner Structural Frame & Battery Core
    bm_ch = bmesh.new()
    add_box(bm_ch, size=(4.6, 2.2, 0.72), center=(0, 0, 1.35))
    add_box(bm_ch, size=(2.6, 2.5, 0.42), center=(-0.4, 0, 1.05))
    # Front bumper bull-bar
    add_box(bm_ch, size=(0.25, 2.6, 0.35), center=(2.6, 0, 1.25))
    ch = create_mesh_obj("Rover_Core_Chassis", bm_ch, col, mats["dark_steel"],
                         location=base_pos, rotation=base_rot, bevel_width=0.04)
    tag_explodable(ch, (0, 0, 1.8), wave=0.26)
    objs.append(ch)

    # 5B. Faceted Pressurized Armored Cockpit Hull (lifts up cleanly!)
    bm_hull = bmesh.new()
    add_box(bm_hull, size=(3.8, 2.55, 1.35), center=(0.35, 0, 2.35))
    # Sloped armored nose cowling
    add_box(bm_hull, size=(1.55, 2.25, 0.95), center=(2.35, 0, 2.05), rot=(0, math.radians(24), 0))
    # Roof equipment rack & side stowage pods
    add_box(bm_hull, size=(2.4, 1.9, 0.25), center=(-0.2, 0, 3.18))
    add_box(bm_hull, size=(1.6, 0.42, 0.75), center=(-0.2, 1.42, 2.15))
    add_box(bm_hull, size=(1.6, 0.42, 0.75), center=(-0.2, -1.42, 2.15))
    hull = create_mesh_obj("Rover_Armored_Hull", bm_hull, col, mats["nasa_white"],
                           location=base_pos, rotation=base_rot, bevel_width=0.07)
    tag_explodable(hull, (0, 0, 5.2), wave=0.10)
    objs.append(hull)

    # 5C. Glowing Cockpit Visor & Twin LED Headlights
    bm_vis = bmesh.new()
    add_box(bm_vis, size=(0.32, 1.85, 0.52), center=(2.45, 0, 2.48), rot=(0, math.radians(24), 0))
    add_cyl(bm_vis, radius=0.16, depth=0.14, segs=12, center=(2.75, 0.85, 1.32), rot=(0, math.pi / 2, 0))
    add_cyl(bm_vis, radius=0.16, depth=0.14, segs=12, center=(2.75, -0.85, 1.32), rot=(0, math.pi / 2, 0))
    vis = create_mesh_obj("Rover_Visor_Lights", bm_vis, col, mats["emit_white"],
                          location=base_pos, rotation=base_rot)
    tag_explodable(vis, dir_to_world((1.6, 0, 5.8)), wave=0.06)
    objs.append(vis)

    # 5D. 6 Heavy Lugged Wheels + Rocker-Bogie Suspension Arms (explode laterally!)
    wheel_x = [-1.85, 0.0, 1.85]
    for side in (-1, 1):
        # Rocker-bogie suspension linkage per side
        bm_sus = bmesh.new()
        y_arm = side * 1.48
        add_beam_between(bm_sus, (-1.85, y_arm, 0.78), (-0.85, y_arm, 1.48), 0.16)
        add_beam_between(bm_sus, (-0.85, y_arm, 1.48), (0.0, y_arm, 0.78), 0.16)
        add_beam_between(bm_sus, (-0.85, y_arm, 1.48), (1.85, y_arm, 0.78), 0.18)
        add_beam_between(bm_sus, (0.0, side * 1.1, 1.35), (0.0, y_arm, 1.35), 0.22)
        sus = create_mesh_obj(f"Rover_Suspension_{'L' if side > 0 else 'R'}", bm_sus, col, mats["hazard_orange"],
                              location=base_pos, rotation=base_rot, bevel_width=0.02)
        tag_explodable(sus, dir_to_world((0, side * 2.4, 1.2)), wave=0.18)
        objs.append(sus)

        for w_i, wx in enumerate(wheel_x):
            bm_w = bmesh.new()
            # Main tire drum
            add_cyl(bm_w, radius=0.76, depth=0.58, segs=24, center=(0, 0, 0), rot=(math.pi / 2, 0, 0))
            # 12 mechanical traction grousers/treads
            for t_i in range(12):
                ta = t_i * (math.tau / 12.0)
                add_box(bm_w, size=(0.12, 0.62, 0.10),
                        center=(math.cos(ta) * 0.78, 0, math.sin(ta) * 0.78), rot=(0, -ta, 0))
            # Armored wheel hub
            add_cyl(bm_w, radius=0.38, depth=0.68, segs=12, center=(0, 0, 0), rot=(math.pi / 2, 0, 0))

            w_world = local_to_world((wx, side * 1.72, 0.78))
            w_obj = create_mesh_obj(
                f"Rover_Wheel_{'L' if side > 0 else 'R'}_{w_i}", bm_w, col, mats["rubber_tire"],
                location=w_world, rotation=base_rot, bevel_width=0.02
            )
            tag_explodable(w_obj, dir_to_world((wx * 0.45, side * 3.8, 0.65)), rot_deg=(0, 35, 0), wave=0.08 + w_i * 0.03)
            objs.append(w_obj)

    # 5E. Rear RTG Nuclear Power Pack with Radial Cooling Fins
    bm_rtg = bmesh.new()
    add_cyl(bm_rtg, radius=0.52, depth=1.8, segs=14, center=(-2.45, 0, 2.25), rot=(0, math.radians(-32), 0))
    for f_i in range(8):
        fa = f_i * (math.tau / 8.0)
        add_box(bm_rtg, size=(1.5, 0.08, 0.36),
                center=(-2.45, math.sin(fa) * 0.62, 2.25 + math.cos(fa) * 0.62), rot=(fa, math.radians(-32), 0))
    rtg = create_mesh_obj("Rover_RTG_Pack", bm_rtg, col, mats["gold_foil"],
                          location=base_pos, rotation=base_rot, bevel_width=0.02)
    tag_explodable(rtg, dir_to_world((-3.2, 0, 3.8)), wave=0.12)
    objs.append(rtg)

    # 5F. Articulated Robotic Drill/Sensor Arm & High-Gain Dish
    bm_arm = bmesh.new()
    add_cyl(bm_arm, radius=0.22, depth=0.45, segs=12, center=(2.2, 0.95, 2.2))
    add_beam_between(bm_arm, (2.2, 0.95, 2.35), (3.4, 1.35, 3.15), 0.16)
    add_beam_between(bm_arm, (3.4, 1.35, 3.15), (4.3, 0.85, 2.25), 0.13)
    # Drill turret head
    add_frustum(bm_arm, r1=0.22, r2=0.04, depth=0.75, segs=12, center=(4.55, 0.72, 1.95), rot=(0, math.radians(130), 0))
    # High-gain comms dish on roof
    add_cyl(bm_arm, radius=0.10, depth=1.2, segs=10, center=(-1.1, -0.75, 3.7))
    add_frustum(bm_arm, r1=0.85, r2=0.15, depth=0.35, segs=18, center=(-1.1, -0.75, 4.45), rot=(math.radians(32), 0, 0))
    arm = create_mesh_obj("Rover_MechArm_Dish", bm_arm, col, mats["titanium_panel"],
                          location=base_pos, rotation=base_rot, bevel_width=0.02)
    tag_explodable(arm, dir_to_world((2.4, 1.2, 6.8)), wave=0.04)
    objs.append(arm)

    return objs


# ==============================================================================
# 8. BUILD 06_MICRO_GREEBLES — CRANE, CATENARY CABLES, CRYO TANKS & MASTS
# ==============================================================================
def build_micro_greebles(col, mats):
    objs = []

    # 6A. Overhead Gantry Crane & Suspended Cargo Pod on Upper Ring
    crane_ang = math.radians(-22)
    ca, sa = math.cos(crane_ang), math.sin(crane_ang)
    bm_crane = bmesh.new()
    add_truss_span(bm_crane, (0, 0, 0), (0, 0, 5.8), width=0.9, height=0.9, bays=4, chord_t=0.12, diag_t=0.07)
    add_truss_span(bm_crane, (0, 0, 5.6), (-5.2, 0, 6.4), width=0.8, height=0.8, bays=4, chord_t=0.11, diag_t=0.07)
    # Hoist cable + suspended pressurized cargo pod
    add_beam_between(bm_crane, (-4.4, 0, 6.0), (-4.4, 0, 2.2), 0.06)
    add_box(bm_crane, size=(2.2, 1.4, 1.5), center=(-4.4, 0, 1.4))
    crane = create_mesh_obj("Greeble_Gantry_Crane", bm_crane, col, mats["hazard_orange"],
                            location=(ca * 14.0, sa * 14.0, 12.6), rotation=(0, 0, crane_ang), bevel_width=0.02)
    tag_explodable(crane, (ca * 6.5, sa * 6.5, 11.2), wave=0.05)
    objs.append(crane)

    # 6B. Hanging Catenary Power Conduits (between Core, Rings & Bunkers)
    bm_cab = bmesh.new()
    for i in range(12):
        ang = i * (math.tau / 12.0) + 0.12
        ca, sa = math.cos(ang), math.sin(ang)
        p_start = Vector((ca * 3.6, sa * 3.6, 16.0))
        p_end = Vector((ca * 13.4, sa * 13.4, 12.5))
        segs = 10
        prev = p_start
        for s in range(1, segs + 1):
            t = s / segs
            pt = p_start.lerp(p_end, t)
            pt.z -= math.sin(t * math.pi) * 1.65  # natural catenary sag
            add_beam_between(bm_cab, prev, pt, 0.08)
            prev = pt
    cables = create_mesh_obj("Greeble_Catenary_Cables", bm_cab, col, mats["dark_steel"])
    tag_explodable(cables, (0, 0, 10.5), wave=0.04)
    objs.append(cables)

    # 6C. Cluster of 3 Spherical Cryogenic Fuel Tanks with Support Legs
    tank_center = Vector((-9.5, -12.2, 0.0))
    for t_i in range(3):
        ta = t_i * (math.tau / 3.0)
        tx = tank_center.x + math.cos(ta) * 2.4
        ty = tank_center.y + math.sin(ta) * 2.4
        bm_tk = bmesh.new()
        bmesh.ops.create_uvsphere(bm_tk, u_segments=20, v_segments=14, radius=1.55,
                                  matrix=Matrix.Translation((0, 0, 2.3)))
        for leg in range(4):
            la = leg * (math.tau / 4.0)
            add_beam_between(bm_tk, (math.cos(la) * 1.3, math.sin(la) * 1.3, 0.0),
                             (math.cos(la) * 1.0, math.sin(la) * 1.0, 2.0), 0.14)
        tk = create_mesh_obj(f"Greeble_CryoTank_{t_i:02d}", bm_tk, col, mats["nasa_white"],
                             location=(tx, ty, 0.0), smooth=True)
        tag_explodable(tk, (-3.5, -4.5, 4.2 + t_i * 1.1), wave=0.16 + t_i * 0.03)
        objs.append(tk)

    # 6D. 6 Perimeter Floodlight & Telemetry Masts
    for m_i in range(6):
        ang = m_i * (math.tau / 6.0) + 0.35
        ca, sa = math.cos(ang), math.sin(ang)
        bm_m = bmesh.new()
        add_cyl(bm_m, radius=0.16, depth=6.5, segs=8, center=(0, 0, 3.25))
        add_box(bm_m, size=(0.8, 1.4, 0.45), center=(-0.25, 0, 6.4), rot=(0, math.radians(28), 0))
        mast = create_mesh_obj(f"Greeble_LightMast_{m_i:02d}", bm_m, col, mats["titanium_panel"],
                               location=(ca * 16.5, sa * 16.5, 0.0), rotation=(0, 0, ang))
        tag_explodable(mast, (ca * 5.0, sa * 5.0, 5.5), wave=0.10)
        objs.append(mast)

    return objs


# ==============================================================================
# 9. EXPLODED DISASSEMBLY + SPRING REASSEMBLY ANIMATION
# ==============================================================================
def ease_out_back(t, s=1.35):
    t = max(0.0, min(1.0, t))
    t1 = t - 1.0
    return 1.0 + t1 * t1 * ((s + 1.0) * t1 + s)


def ease_in_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


def animate_explodables():
    """Bake crisp per-frame exploded/reassembled curves for every tagged modular object."""
    # Sample every 3 frames during motion for super-smooth custom easing without manual handle drift
    motion_frames = (
        [FRAME_START, EXPLODE_START]
        + list(range(EXPLODE_START + 2, REASSEMBLE_END, 3))
        + [REASSEMBLE_END, FRAME_END]
    )

    count = 0
    for obj in bpy.data.objects:
        if "exp_dx" not in obj:
            continue
        count += 1
        home_loc = obj.location.copy()
        home_rot = Vector(obj.rotation_euler)
        off_loc = Vector((obj["exp_dx"], obj["exp_dy"], obj["exp_dz"]))
        off_rot = Vector((obj["exp_rx"], obj["exp_ry"], obj["exp_rz"]))
        wave = float(obj["exp_wave"])  # 0.0 .. 0.45

        # Staggered sub-windows
        e_t0 = EXPLODE_START + wave * 36.0
        e_t1 = min(EXPLODE_PEAK, e_t0 + 62.0)

        # Reverse order on reassembly (inner/high-wave locks in FIRST, outer/low-wave snaps in LAST!)
        r_t0 = HOLD_END + (0.45 - wave) * 44.0
        r_t1 = min(REASSEMBLE_END, r_t0 + 62.0)

        for f in motion_frames:
            if f <= e_t0:
                fac = 0.0
            elif f < e_t1:
                u = (f - e_t0) / max(1.0, e_t1 - e_t0)
                fac = ease_out_back(u, s=0.85)
            elif f <= r_t0:
                # Subtle zero-gravity floating hover while exploded
                hover = 0.035 * math.sin((f - e_t1) * 0.14 + wave * 12.0)
                fac = 1.0 + hover
            elif f < r_t1:
                u = (f - r_t0) / max(1.0, r_t1 - r_t0)
                # Snap-in with subtle mechanical settle overshoot
                fac = 1.0 - ease_out_back(u, s=1.15)
            else:
                fac = 0.0

            obj.location = home_loc + off_loc * fac
            obj.rotation_euler = Euler((
                home_rot.x + off_rot.x * fac,
                home_rot.y + off_rot.y * fac,
                home_rot.z + off_rot.z * fac,
            ), 'XYZ')
            obj.keyframe_insert(data_path="location", frame=f)
            obj.keyframe_insert(data_path="rotation_euler", frame=f)

    return count


# ==============================================================================
# 10. LIGHTING, ATMOSPHERE & CINEMATIC CAMERA RIG
# ==============================================================================
def setup_lighting_and_camera(col):
    scene = bpy.context.scene
    scene.frame_start = FRAME_START
    scene.frame_end = FRAME_END
    scene.render.fps = FPS
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100

    # World: Martian dusty atmospheric sky (cool slate upper sky + dusty ochre horizon)
    world = bpy.data.worlds.new("Mars_Atmosphere")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.55

    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.32, 0.13, 0.07, 1.0)  # dusty rust horizon
    e_mid = ramp.color_ramp.elements.new(0.28)
    e_mid.color = (0.14, 0.11, 0.13, 1.0)
    ramp.color_ramp.elements[2].position = 0.72
    ramp.color_ramp.elements[2].color = (0.045, 0.065, 0.11, 1.0)  # cold deep-blue zenith

    nt.links.new(tex.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Key Sun: Low dramatic Martian sunlight raking across trusses & craters
    sun_data = bpy.data.lights.new("Sun_Mars_Key", type='SUN')
    sun_data.energy = 4.8
    sun_data.color = (1.0, 0.80, 0.62)
    sun_data.angle = math.radians(1.2)
    sun = bpy.data.objects.new("Sun_Mars_Key", sun_data)
    sun.rotation_euler = Euler((math.radians(58), math.radians(12), math.radians(-128)), 'XYZ')
    link_obj(sun, col)

    # Cool Rim/Fill Area Light for metallic edge highlights
    rim_data = bpy.data.lights.new("Area_Cool_Rim", type='AREA')
    rim_data.energy = 38000.0
    rim_data.color = (0.48, 0.72, 1.0)
    rim_data.size = 24.0
    rim = bpy.data.objects.new("Area_Cool_Rim", rim_data)
    rim.location = (-28.0, 26.0, 28.0)
    rim.rotation_euler = Euler((math.radians(48), 0, math.radians(-135)), 'XYZ')
    link_obj(rim, col)

    # Reactor Core Cyan Point Light
    core_l = bpy.data.lights.new("Point_Reactor_Core", type='POINT')
    core_l.energy = 28000.0
    core_l.color = (0.18, 0.84, 1.0)
    core_l.shadow_soft_size = 2.5
    core_l_obj = bpy.data.objects.new("Point_Reactor_Core", core_l)
    core_l_obj.location = (0, 0, 10.5)
    link_obj(core_l_obj, col)

    # Warm Amber Accent near Rover & Front Pad
    rover_l = bpy.data.lights.new("Point_Rover_Accent", type='POINT')
    rover_l.energy = 6500.0
    rover_l.color = (1.0, 0.58, 0.22)
    rover_l.shadow_soft_size = 2.0
    rover_l_obj = bpy.data.objects.new("Point_Rover_Accent", rover_l)
    rover_l_obj.location = (13.0, -7.0, 5.5)
    link_obj(rover_l_obj, col)

    # Camera Target Empty (smoothly shifts slightly toward Rover mid-orbit then back to full Base)
    target = bpy.data.objects.new("Cam_Target", None)
    target.location = Vector((2.5, -2.5, 7.5))
    link_obj(target, col)

    # Cinematic Hero Camera (16:9, 28mm wide-hero lens for full base + rover framing)
    cam_data = bpy.data.cameras.new("Cam_Hero_16x9")
    cam_data.lens = 28.0
    cam_data.clip_start = 0.2
    cam_data.clip_end = 400.0
    cam = bpy.data.objects.new("Cam_Hero_16x9", cam_data)
    link_obj(cam, col)
    scene.camera = cam

    # Track-To constraint so framing stays rock-solid
    track = cam.constraints.new(type='TRACK_TO')
    track.target = target
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

    # Smooth sweeping orbital crane shot across 450 frames
    cam_keyframes = [
        # (frame, radius, angle_deg, z_height, target_loc)
        (1,   49.0, -56.0, 25.5, (2.5, -2.5, 9.2)),
        (90,  46.0, -44.0, 23.5, (2.8, -2.8, 9.5)),
        (180, 56.0, -24.0, 29.0, (1.8, -1.8, 12.0)),  # Full exploded height + rover + rings in frame
        (250, 54.0, -14.0, 27.5, (2.2, -2.0, 11.5)),
        (345, 43.0, -36.0, 19.0, (4.2, -4.0, 7.8)),   # Swoops lower toward Rover & Ring lock-in
        (450, 49.0, -54.0, 25.0, (2.5, -2.5, 9.2)),   # Heroic wide settle (near-loop!)
    ]
    for f, r, ang_deg, z, t_loc in cam_keyframes:
        a = math.radians(ang_deg)
        cam.location = Vector((math.cos(a) * r, math.sin(a) * r, z))
        cam.keyframe_insert(data_path="location", frame=f)
        target.location = Vector(t_loc)
        target.keyframe_insert(data_path="location", frame=f)

    # Render Engine: EEVEE with crisp shadows, raytracing/AO & AgX filmic color management
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 24
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = True
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Punchy'
    except Exception:
        pass
    scene.view_settings.exposure = 0.15


# ==============================================================================
# MAIN ENTRY
# ==============================================================================
def main():
    clear_scene()
    mats = create_materials()

    c_terrain = make_collection("01_Terrain")
    c_core = make_collection("02_Core_Reactor")
    c_rings = make_collection("03_Concentric_Rings")
    c_bunkers = make_collection("04_Perimeter_Bunkers")
    c_rover = make_collection("05_Heavy_Rover")
    c_greebles = make_collection("06_Micro_Greebles")
    c_rig = make_collection("07_Lights_Camera")

    build_terrain(c_terrain, mats)
    build_core_reactor(c_core, mats)
    build_concentric_rings(c_rings, mats)
    build_perimeter_bunkers(c_bunkers, mats)
    build_heavy_rover(c_rover, mats)
    build_micro_greebles(c_greebles, mats)
    setup_lighting_and_camera(c_rig)

    n_anim = animate_explodables()

    # Scene complexity summary
    total_objs = len(bpy.data.objects)
    total_polys = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')
    print(f"[ARES-IX] Scene built: {total_objs} objects, {total_polys:,} polygons, {n_anim} explodable modules.")

    bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND)
    print(f"[ARES-IX] Saved: {OUTPUT_BLEND}")


if __name__ == "__main__":
    main()
