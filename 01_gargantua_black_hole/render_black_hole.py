r"""
Workstation OptiX GPU Cycles 128-SPP Master Renderer for Case 1: Gargantua Black Hole.
Outputs:
  1. Gargantua_BlackHole_10s_Master_16x9.mp4    (pure 10s 1920x1080 30fps IMAX Cycles + deep-space stereo audio)
  2. Gargantua_BlackHole_Breakdown_16x9.mp4     (3s Wireframe -> diagonal sweep -> IMAX Cycles + audio)
"""

import bpy
import os
import sys
import time
import math
import wave
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIR_FIN = os.path.join(BASE_DIR, "passes", "final")
DIR_WIR = os.path.join(BASE_DIR, "passes", "wire")
DIR_GRD = os.path.join(BASE_DIR, "passes", "graded")
DIR_BRK = os.path.join(BASE_DIR, "passes", "breakdown")
SFX_WAV = os.path.join(BASE_DIR, "gargantua_sfx.wav")
OUT_MASTER = os.path.join(BASE_DIR, "Gargantua_BlackHole_10s_Master_16x9.mp4")
OUT_BREAKDOWN = os.path.join(BASE_DIR, "Gargantua_BlackHole_Breakdown_16x9.mp4")

for d in (DIR_FIN, DIR_WIR, DIR_GRD, DIR_BRK):
    os.makedirs(d, exist_ok=True)


def synthesize_interstellar_audio(wav_path, duration=10.0, sr=48000):
    """Synthesize a clean, cinematic, zero-copyright 10s stereo deep-space drone + relativistic shimmer."""
    n = int(duration * sr)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float64)

    # Smooth fade-in (1.2s) and fade-out (1.5s)
    env = np.minimum(1.0, t / 1.2) * np.minimum(1.0, (duration - t) / 1.5)
    # Slow dramatic swell peaking around 6.5s
    swell = 0.62 + 0.38 * np.sin(np.pi * np.clip(t / duration, 0, 1)) ** 1.4

    # Deep organ-like harmonic drone (D1 = 36.7Hz, A1 = 55Hz, D2 = 73.4Hz, F#2 = 92.5Hz, A2 = 110Hz)
    sub = (
        0.42 * np.sin(2 * np.pi * 36.7 * t)
        + 0.28 * np.sin(2 * np.pi * 55.0 * t + 0.3 * np.sin(2 * np.pi * 0.18 * t))
        + 0.20 * np.sin(2 * np.pi * 73.4 * t)
        + 0.12 * np.sin(2 * np.pi * 110.0 * t + 0.2 * np.sin(2 * np.pi * 0.25 * t))
        + 0.06 * np.sin(2 * np.pi * 146.8 * t)
    )
    # Ethereal high shimmer pad (slight stereo detune L/R)
    pad_l = 0.055 * np.sin(2 * np.pi * 220.0 * t) + 0.035 * np.sin(2 * np.pi * 293.7 * t)
    pad_r = 0.055 * np.sin(2 * np.pi * 220.6 * t) + 0.035 * np.sin(2 * np.pi * 294.2 * t)

    # Gentle filtered plasma air/rumble
    rng = np.random.default_rng(42)
    noise = rng.normal(0.0, 1.0, n)
    # Simple moving-average low-pass for deep space rumble
    kernel = np.ones(180) / 180.0
    rumble = np.convolve(noise, kernel, mode='same') * 0.55

    left = (sub + pad_l + rumble) * env * swell * 0.55
    right = (sub + pad_r + rumble * 0.96) * env * swell * 0.55

    stereo = np.stack([left, right], axis=1)
    peak = np.max(np.abs(stereo)) + 1e-6
    stereo = (stereo / max(1.0, peak)) * 0.85
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16)

    with wave.open(wav_path, 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print(f"[AUDIO] Synthesized {duration}s stereo soundscape -> {wav_path}", flush=True)


def enable_optix(scene, samples=128):
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    if hasattr(scene.cycles, "denoiser"):
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'

    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type != 'CPU']
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type != 'CPU')
                scene.cycles.device = 'GPU'
                print(f"[BH-WS] GPU enabled: {backend} {[g.name for g in gpus]}", flush=True)
                return
        except Exception:
            continue
    scene.cycles.device = 'CPU'


def box_blur(img, passes=5):
    x = img
    for _ in range(passes):
        x = (np.roll(x, -1, axis=0) + x * 2.0 + np.roll(x, 1, axis=0)) * 0.25
        x = (np.roll(x, -1, axis=1) + x * 2.0 + np.roll(x, 1, axis=1)) * 0.25
    return x


def load_rgb(path):
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(arr)
    bpy.data.images.remove(im)
    return arr.reshape((h, w, 4))[:, :, :3]


def save_rgb(arr, path):
    h, w, _ = arr.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr, 0.0, 1.0)
    im = bpy.data.images.new("Out", width=w, height=h, alpha=False)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = path
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)


def grade_bh(rgb, seed=1):
    h, w, _ = rgb.shape
    bright = np.clip((rgb - 0.56) / 0.44, 0.0, 1.0)
    b_mid = box_blur(bright[::4, ::4, :], passes=4)
    b_wide = box_blur(bright[::8, ::8, :], passes=8)
    bloom_mid = np.repeat(np.repeat(b_mid, 4, axis=0), 4, axis=1)[:h, :w, :]
    bloom_wide = np.repeat(np.repeat(b_wide, 8, axis=0), 8, axis=1)[:h, :w, :]
    out = np.clip(rgb + bloom_mid * 0.36 + bloom_wide * 0.24, 0.0, 1.0)
    rng = np.random.default_rng(seed)
    grain = rng.normal(0.0, 0.0035, size=(h, w, 1)).astype(np.float32)
    return np.clip(out + grain, 0.0, 1.0)


def diagonal_wipe(img_a, img_b, progress, glow_color=(1.0, 0.72, 0.28), slope=0.28):
    h, w, _ = img_a.shape
    xs = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    diag = (xs + (1.0 - ys) * slope) / (1.0 + slope)
    edge = -0.06 + progress * 1.12
    dist = diag - edge
    mask = np.clip(0.5 - dist / 0.018, 0.0, 1.0)[:, :, None]
    out = img_a * (1.0 - mask) + img_b * mask
    beam = np.exp(-((dist / 0.008) ** 2))[:, :, None]
    core = np.exp(-((dist / 0.0025) ** 2))[:, :, None]
    gc = np.array(glow_color, dtype=np.float32)[None, None, :]
    return np.clip(out + beam * gc * 0.85 + core * 0.95, 0.0, 1.0)


def encode_mp4(img_dir, wav_path, out_mp4):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = 300
    scene.view_settings.view_transform = 'Standard'

    scene.sequence_editor_create()
    seq = scene.sequence_editor
    strip = seq.strips.new_image(
        name="BHSeq",
        filepath=os.path.join(img_dir, "frame_0001.png"),
        channel=1,
        frame_start=1,
    )
    for f in range(2, 301):
        strip.elements.append(f"frame_{f:04d}.png")
    seq.strips.new_sound(name="BHAudio", filepath=wav_path, channel=2, frame_start=1)

    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.audio_codec = 'AAC'
    scene.render.ffmpeg.audio_bitrate = 192
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    scene.render.filepath = out_mp4
    bpy.ops.render.render(animation=True)
    print(f"[BH-ENCODE] Done -> {out_mp4}", flush=True)


def main():
    scene = bpy.context.scene
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'

    # 1. Render 300 frames Cycles 128-SPP OptiX
    enable_optix(scene, samples=128)
    t0 = time.time()
    for f in range(1, 301):
        out_p = os.path.join(DIR_FIN, f"frame_{f:04d}.png")
        if os.path.exists(out_p) and os.path.getsize(out_p) > 5000:
            continue
        scene.frame_set(f)
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        if f % 25 == 0 or f == 300:
            dt = time.time() - t0
            print(f"[BH-CYCLES] {f}/300 elapsed={dt:.1f}s ({dt/f:.2f}s/f)", flush=True)

    # 2. Render 90 frames clean Blueprint Wireframe (for Breakdown version)
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 6
    mat_body = bpy.data.materials.new("BH_Wire_Body")
    nt = mat_body.node_tree
    nt.nodes.clear()
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.015, 0.025, 0.04, 1.0)
    nt.links.new(bsdf.outputs["BSDF"], nt.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])

    mat_line = bpy.data.materials.new("BH_Wire_Line")
    nt2 = mat_line.node_tree
    nt2.nodes.clear()
    em = nt2.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.35, 0.85, 1.0, 1.0)
    em.inputs["Strength"].default_value = 2.6
    nt2.links.new(em.outputs["Emission"], nt2.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])

    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        obj.data.materials.clear()
        obj.data.materials.append(mat_body)
        obj.data.materials.append(mat_line)
        mod = obj.modifiers.new(name="Wire", type='WIREFRAME')
        mod.thickness = 0.025
        mod.use_replace = False
        mod.material_offset = 1

    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.15
    for f in range(1, 91):
        out_p = os.path.join(DIR_WIR, f"frame_{f:04d}.png")
        scene.frame_set(f)
        scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)

    # 3. Grade all 300 frames + composite Breakdown wipe (f1..50 Wire -> f51..85 Wipe -> f86..300 Final)
    print("[BH-POST] Grading & compositing 300 frames...", flush=True)
    for f in range(1, 301):
        g = grade_bh(load_rgb(os.path.join(DIR_FIN, f"frame_{f:04d}.png")), seed=f)
        save_rgb(g, os.path.join(DIR_GRD, f"frame_{f:04d}.png"))
        if f <= 45:
            b = load_rgb(os.path.join(DIR_WIR, f"frame_{f:04d}.png"))
        elif f <= 85:
            w_im = load_rgb(os.path.join(DIR_WIR, f"frame_{f:04d}.png"))
            b = diagonal_wipe(w_im, g, (f - 45) / 40.0)
        else:
            b = g
        save_rgb(b, os.path.join(DIR_BRK, f"frame_{f:04d}.png"))

    # 4. Synthesize stereo audio & encode both MP4s
    synthesize_interstellar_audio(SFX_WAV, duration=10.0)
    encode_mp4(DIR_GRD, SFX_WAV, OUT_MASTER)
    encode_mp4(DIR_BRK, SFX_WAV, OUT_BREAKDOWN)


if __name__ == "__main__":
    main()
