r"""
Workstation Multi-GPU Cycles High-Sample Master Renderer for ARES-IX Mars Breakdown.
Auto-enables OptiX / CUDA GPUs, renders 128/256-sample Cycles + OIDN Final pass,
re-syncs Clay & Wireframe passes to match the new canyon gorge & mountain vista,
applies cinema_grade_v3 + diagonal glowing laser wipes, and encodes 16:9 H.264 Master MP4.

Usage (GPU Cycles Render):
  blender --background mars_mech_breakdown_workstation_cycles.blend --python render_mars_on_demand.py -- --samples 128
"""

import bpy
import os
import sys
import time
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIR_FINAL = os.path.join(BASE_DIR, "passes", "final_cycles")
DIR_CLAY = os.path.join(BASE_DIR, "passes", "clay_v3")
DIR_WIRE = os.path.join(BASE_DIR, "passes", "wire_v3")
DIR_COMP = os.path.join(BASE_DIR, "passes", "comp_cycles")
OUT_MP4 = os.path.join(BASE_DIR, "ARES_IX_Mars_Breakdown_Cycles_Master_16x9.mp4")

for d in (DIR_FINAL, DIR_CLAY, DIR_WIRE, DIR_COMP):
    os.makedirs(d, exist_ok=True)

RANGES_FINAL = list(range(1, 108)) + list(range(324, 451))
RANGES_CLAY = list(range(74, 128)) + list(range(184, 368))
RANGES_WIRE = list(range(104, 218))


def enable_cycles_gpus(scene, samples=128):
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    if hasattr(scene.cycles, "denoiser"):
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.cycles.volume_bounces = 1
    scene.cycles.sample_clamp_indirect = 8.0

    prefs = bpy.context.preferences.addons["cycles"].preferences
    activated = []
    for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type != 'CPU']
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type != 'CPU')
                scene.cycles.device = 'GPU'
                activated = [(backend, g.name) for g in gpus]
                break
        except Exception:
            continue
    if activated:
        print(f"[WORKSTATION] Cycles GPU enabled: {activated}", flush=True)
    else:
        scene.cycles.device = 'CPU'
        print("[WORKSTATION] No Cycles GPU detected; falling back to CPU.", flush=True)


def render_list(scene, frames, out_dir, label):
    t0 = time.time()
    n = len(frames)
    for idx, f in enumerate(frames, 1):
        out_p = os.path.join(out_dir, f"frame_{f:04d}.png")
        if os.path.exists(out_p) and os.path.getsize(out_p) > 10000:
            continue
        scene.frame_set(f)
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        if idx % 10 == 0 or idx == n:
            dt = time.time() - t0
            print(f"[{label}] {idx}/{n} (f{f:04d}) elapsed={dt:.1f}s ({dt/idx:.2f}s/f)", flush=True)


def setup_clay_pass(scene):
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 12
    # Hide sky planet/rings & fog in Clay pass
    for name in ("Atmo_Volume_Fog", "Sky_Ringed_Planet", "Sky_Planet_Rings"):
        if name in bpy.data.objects:
            bpy.data.objects[name].hide_render = True

    mat = bpy.data.materials.new("WS_Clay_AO")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.68
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 3.2
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = 'RGBA'
    mix.inputs["A"].default_value = (0.14, 0.15, 0.17, 1.0)
    mix.inputs["B"].default_value = (0.76, 0.75, 0.73, 1.0)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.18
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 0.88
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(ao.outputs["AO"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    for obj in bpy.data.objects:
        if obj.type == 'MESH' and not obj.hide_render:
            obj.data.materials.clear()
            obj.data.materials.append(mat)

    nt_w = scene.world.node_tree
    nt_w.nodes.clear()
    w_out = nt_w.nodes.new("ShaderNodeOutputWorld")
    bg = nt_w.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.36, 0.39, 0.44, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    nt_w.links.new(bg.outputs["Background"], w_out.inputs["Surface"])

    for obj in bpy.data.objects:
        if obj.type == 'LIGHT':
            if obj.name == "Sun_Mars_Key":
                obj.data.color = (1.0, 0.98, 0.95)
                obj.data.energy = 3.8
            elif obj.name == "Area_Cool_Rim":
                obj.data.color = (0.78, 0.86, 1.0)
                obj.data.energy = 24000.0
            else:
                obj.data.energy = 0.0
    scene.view_settings.exposure = 0.0


def setup_wire_pass(scene):
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 6
    mat_body = bpy.data.materials.new("WS_Wire_Body")
    nt = mat_body.node_tree
    nt.nodes.clear()
    nt.links.new(nt.nodes.new("ShaderNodeBsdfPrincipled").outputs["BSDF"],
                 nt.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    mat_body.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.035, 0.055, 1.0)

    def make_line(name, col, strength):
        m = bpy.data.materials.new(name)
        n = m.node_tree
        n.nodes.clear()
        e = n.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = (*col, 1.0)
        e.inputs["Strength"].default_value = strength
        n.links.new(e.outputs["Emission"], n.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
        return m

    mat_line = make_line("WS_Wire_Line", (0.28, 0.86, 1.0), 3.2)
    mat_tline = make_line("WS_Wire_Terrain", (0.10, 0.26, 0.36), 1.1)

    for obj in bpy.data.objects:
        if obj.type != 'MESH' or obj.hide_render:
            continue
        is_bg = obj.name.startswith("Terrain_") or obj.name.startswith("Vista_")
        obj.data.materials.clear()
        obj.data.materials.append(mat_body)
        obj.data.materials.append(mat_tline if is_bg else mat_line)
        if "TechWire" not in obj.modifiers:
            mod = obj.modifiers.new(name="TechWire", type='WIREFRAME')
            mod.thickness = 0.055 if is_bg else 0.032
            mod.use_replace = False
            mod.material_offset = 1
            mod.use_even_offset = True
            mod.use_boundary = True

    nt_w = scene.world.node_tree
    nt_w.nodes.clear()
    w_out = nt_w.nodes.new("ShaderNodeOutputWorld")
    bg = nt_w.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.010, 0.018, 0.032, 1.0)
    bg.inputs["Strength"].default_value = 1.0
    nt_w.links.new(bg.outputs["Background"], w_out.inputs["Surface"])

    for obj in bpy.data.objects:
        if obj.type == 'LIGHT':
            obj.data.energy = 0.0
    scene.view_settings.exposure = 0.25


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
    img = bpy.data.images.new("MasterOut", width=w, height=h, alpha=False)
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
    bright = np.clip((arr - 0.78) / 0.22, 0.0, 1.0)
    b_mid = box_blur(bright[::4, ::4, :], passes=4)
    b_wide = box_blur(bright[::8, ::8, :], passes=6)
    bloom_mid = np.repeat(np.repeat(b_mid, 4, axis=0), 4, axis=1)[:h, :w, :]
    bloom_wide = np.repeat(np.repeat(b_wide, 8, axis=0), 8, axis=1)[:h, :w, :]
    out = arr + bloom_mid * 0.28 + bloom_wide * 0.16
    out = np.clip(out, 0.0, 1.0)
    out = out * out * (3.0 - 2.0 * out) * 0.14 + out * 0.86
    ys = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xs = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    rad2 = xs * xs + ys * ys * 0.85
    vig = np.clip(1.0 - 0.12 * np.clip(rad2 - 0.45, 0.0, 2.0), 0.86, 1.0)[:, :, None]
    out = out * vig
    rng = np.random.default_rng(seed)
    grain = rng.normal(0.0, 0.005, size=(h, w, 1)).astype(np.float32)
    return np.clip(out + grain, 0.0, 1.0)


def diagonal_wipe(img_a, img_b, progress, glow_color=(0.30, 0.88, 1.0), slope=0.35):
    h, w, _ = img_a.shape
    xs = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    diag = (xs + (1.0 - ys) * slope) / (1.0 + slope)
    edge = -0.06 + progress * 1.12
    dist = diag - edge
    mask = np.clip(0.5 - dist / 0.018, 0.0, 1.0)[:, :, None]
    out = img_a * (1.0 - mask) + img_b * mask
    beam = np.exp(-((dist / 0.0085) ** 2))[:, :, None]
    core = np.exp(-((dist / 0.0025) ** 2))[:, :, None]
    gc = np.array(glow_color, dtype=np.float32)[None, None, :]
    return np.clip(out + beam * gc * 0.85 + core * 0.95, 0.0, 1.0)


def composite_and_encode():
    print("[MASTER-COMP] Compositing 450 Cycles Master frames...", flush=True)
    for f in range(1, 451):
        out_p = os.path.join(DIR_COMP, f"frame_{f:04d}.png")
        p_fin = os.path.join(DIR_FINAL, f"frame_{f:04d}.png")
        p_cly = os.path.join(DIR_CLAY, f"frame_{f:04d}.png")
        p_wir = os.path.join(DIR_WIRE, f"frame_{f:04d}.png")
        if f <= 75:
            arr = cinema_grade_v3(load_png_rgb(p_fin), seed=f)
        elif f <= 105:
            arr = diagonal_wipe(cinema_grade_v3(load_png_rgb(p_fin), seed=f), load_png_rgb(p_cly), (f - 75) / 30.0, (1.0, 0.62, 0.18))
        elif f <= 125:
            arr = diagonal_wipe(load_png_rgb(p_cly), load_png_rgb(p_wir), (f - 105) / 20.0, (0.22, 0.88, 1.0))
        elif f <= 185:
            arr = load_png_rgb(p_wir)
        elif f <= 215:
            arr = diagonal_wipe(load_png_rgb(p_wir), load_png_rgb(p_cly), (f - 185) / 30.0, (0.22, 0.88, 1.0))
        elif f <= 325:
            arr = load_png_rgb(p_cly)
        elif f <= 365:
            arr = diagonal_wipe(load_png_rgb(p_cly), cinema_grade_v3(load_png_rgb(p_fin), seed=f), (f - 325) / 40.0, (1.0, 0.56, 0.14))
        else:
            arr = cinema_grade_v3(load_png_rgb(p_fin), seed=f)
        save_png_rgb(arr, out_p)

    print("[MASTER-ENCODE] Encoding 1920x1080 30fps H.264 Master MP4...", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 450
    scene.view_settings.view_transform = 'Standard'

    scene.sequence_editor_create()
    strip = scene.sequence_editor.strips.new_image(
        name="MasterCyclesSeq",
        filepath=os.path.join(DIR_COMP, "frame_0001.png"),
        channel=1,
        frame_start=1,
    )
    for f in range(2, 451):
        strip.elements.append(f"frame_{f:04d}.png")

    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    scene.render.filepath = OUT_MP4
    bpy.ops.render.render(animation=True)
    print(f"[MASTER-ENCODE] Done! Output: {OUT_MP4}", flush=True)


def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    samples = 128
    if "--samples" in args:
        samples = int(args[args.index("--samples") + 1])

    scene = bpy.context.scene
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'

    enable_cycles_gpus(scene, samples=samples)
    render_list(scene, RANGES_FINAL, DIR_FINAL, f"CYCLES-{samples}SPP")
    setup_clay_pass(scene)
    render_list(scene, RANGES_CLAY, DIR_CLAY, "CLAY-V3")
    setup_wire_pass(scene)
    render_list(scene, RANGES_WIRE, DIR_WIRE, "WIRE-V3")
    composite_and_encode()


if __name__ == "__main__":
    main()
