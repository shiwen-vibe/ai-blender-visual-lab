r"""
Synthesize frame-synced 15.0s stereo cinema sound design for ARES-IX Mars Base Breakdown
and mux cleanly into ARES_IX_Mars_Breakdown_Cycles_Master_Audio_16x9.mp4 via Blender VSE.

Exact Timeline Sync (450 frames @ 30fps = 15.0s):
  0.00s - 2.50s (f1..75)    : Martian low canyon wind + 58Hz fusion reactor hum
  2.50s - 3.50s (f76..105)  : Amber laser scanline sweep #1 (Final -> Clay)
  3.50s - 4.17s (f106..125) : Cyan laser scanline sweep #2 (Clay -> Wireframe)
  4.00s - 7.17s (f120..215) : Staggered pneumatic/hydraulic mechanical disassembly + subtle sub swell
  6.17s - 7.17s (f185..215) : Cyan laser scanline sweep #3 (Wireframe -> Clay)
  8.17s - 11.50s (f245..345): Reverse magnetic suction + crisp mechanical lock-in thuds
  10.83s - 12.17s (f325..365): Warm ignition laser sweep #4 + reactor power-up chord swell
  12.17s - 15.00s (f366..450): Hero settle hum + gentle Martian wind fade-out
"""

import bpy
import os
import wave
import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IN_MP4 = os.path.join(BASE_DIR, "ARES_IX_Mars_Breakdown_Cycles_Master_16x9.mp4")
WAV_PATH = os.path.join(BASE_DIR, "mars_breakdown_sfx.wav")
OUT_MP4 = os.path.join(BASE_DIR, "ARES_IX_Mars_Breakdown_Cycles_Master_Audio_16x9.mp4")


def add_sweep(buf_l, buf_r, sr, t0, dur, f_start, f_end, amp=0.22, pan_dir=1.0):
    i0 = int(t0 * sr)
    n = int(dur * sr)
    if i0 + n > len(buf_l):
        n = len(buf_l) - i0
    if n <= 0:
        return
    t = np.linspace(0.0, dur, n, endpoint=False)
    # Exponential frequency chirp + subtle harmonic shimmer
    phase = 2 * np.pi * f_start * dur / np.log(max(1.01, f_end / f_start)) * ((f_end / f_start) ** (t / dur) - 1.0)
    env = np.sin(np.pi * t / dur) ** 1.6
    sig = (0.7 * np.sin(phase) + 0.3 * np.sin(phase * 2.02)) * env * amp
    # Stereo pan sweep across the laser wipe!
    pan = np.linspace(0.25 if pan_dir > 0 else 0.75, 0.75 if pan_dir > 0 else 0.25, n)
    buf_l[i0:i0 + n] += sig * (1.0 - pan * 0.6)
    buf_r[i0:i0 + n] += sig * (0.4 + pan * 0.6)


def add_mech_thud(buf_l, buf_r, sr, t0, amp=0.35, f_hi=150.0, f_lo=38.0, pan=0.5):
    dur = 0.22
    i0 = int(t0 * sr)
    n = int(dur * sr)
    if i0 + n > len(buf_l):
        return
    t = np.linspace(0.0, dur, n, endpoint=False)
    freq = f_lo + (f_hi - f_lo) * np.exp(-t * 28.0)
    phase = 2 * np.pi * np.cumsum(freq) / sr
    env = np.exp(-t * 16.0)
    # Crisp metallic transient click + deep hydraulic thump
    rng = np.random.default_rng(int(t0 * 1000))
    click = rng.normal(0, 1, n) * np.exp(-t * 95.0) * 0.45
    sig = (np.sin(phase) * env + click) * amp
    buf_l[i0:i0 + n] += sig * (1.0 - pan * 0.4)
    buf_r[i0:i0 + n] += sig * (0.6 + pan * 0.4)


def synthesize_mars_sfx(wav_path, duration=15.0, sr=48000):
    n = int(duration * sr)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float64)
    rng = np.random.default_rng(108)

    # 1. Base Martian canyon wind + 58Hz fusion reactor sub-hum
    raw_n = rng.normal(0.0, 1.0, n)
    wind = np.convolve(raw_n, np.ones(140) / 140.0, mode='same') * 0.35
    hum = (
        0.16 * np.sin(2 * np.pi * 55.0 * t)
        + 0.09 * np.sin(2 * np.pi * 82.4 * t + 0.4 * np.sin(2 * np.pi * 0.3 * t))
        + 0.04 * np.sin(2 * np.pi * 110.0 * t)
    )
    # Duck reactor hum slightly during wireframe/clay exploded state (3.8s..11.0s) so final ignition hits harder!
    hum_duck = 1.0 - 0.55 * np.exp(-((t - 7.2) / 3.4) ** 2)
    master_env = np.minimum(1.0, t / 0.6) * np.minimum(1.0, (duration - t) / 1.2)

    buf_l = (wind + hum * hum_duck) * master_env
    buf_r = (np.roll(wind, 350) + hum * hum_duck) * master_env

    # 2. Four Laser Scanline Sweeps (exact wipe frame sync!)
    add_sweep(buf_l, buf_r, sr, 2.50, 1.00, 180.0, 920.0, amp=0.22, pan_dir=1.0)   # Final -> Clay
    add_sweep(buf_l, buf_r, sr, 3.50, 0.68, 320.0, 1450.0, amp=0.20, pan_dir=1.0)  # Clay -> Wire
    add_sweep(buf_l, buf_r, sr, 6.17, 1.00, 1100.0, 240.0, amp=0.18, pan_dir=-1.0) # Wire -> Clay
    add_sweep(buf_l, buf_r, sr, 10.83, 1.35, 140.0, 1250.0, amp=0.28, pan_dir=1.0) # Clay -> Final ignition!

    # 3. Staggered Mechanical Disassembly (4.0s..6.6s) — pneumatic release & crisp servo ticks
    for idx, ts in enumerate([4.05, 4.35, 4.72, 5.10, 5.55, 6.05]):
        add_mech_thud(buf_l, buf_r, sr, ts, amp=0.20, f_hi=260.0 + idx * 25, f_lo=65.0, pan=0.25 + (idx % 3) * 0.25)

    # 4. Punchy Mechanical Re-Assembly Lock-In Thuds (8.4s..11.4s)
    for idx, ts in enumerate([8.55, 9.05, 9.55, 10.05, 10.55, 11.15]):
        add_mech_thud(buf_l, buf_r, sr, ts, amp=0.34 if idx >= 4 else 0.26, f_hi=180.0, f_lo=36.0, pan=0.75 - (idx % 3) * 0.25)

    # 5. Final Reactor Ignition Cinematic Chord Swell (11.2s..14.5s)
    i_ig = int(11.2 * sr)
    n_ig = n - i_ig
    ti = np.linspace(0.0, n_ig / sr, n_ig, endpoint=False)
    ig_env = np.minimum(1.0, ti / 0.8) * np.exp(-ti * 0.55)
    chord = (
        0.22 * np.sin(2 * np.pi * 55.0 * ti)
        + 0.14 * np.sin(2 * np.pi * 110.0 * ti)
        + 0.08 * np.sin(2 * np.pi * 164.8 * ti)
        + 0.05 * np.sin(2 * np.pi * 220.0 * ti)
    ) * ig_env
    buf_l[i_ig:] += chord
    buf_r[i_ig:] += chord * 0.98

    stereo = np.stack([buf_l, buf_r], axis=1)
    peak = np.max(np.abs(stereo)) + 1e-6
    stereo = (stereo / max(1.0, peak)) * 0.88
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16)

    with wave.open(wav_path, 'wb') as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print(f"[MARS-AUDIO] Synthesized -> {wav_path}", flush=True)


def mux_via_blender_vse():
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
    seq = scene.sequence_editor
    seq.strips.new_movie(name="MarsVideo", filepath=IN_MP4, channel=1, frame_start=1)
    seq.strips.new_sound(name="MarsSFX", filepath=WAV_PATH, channel=2, frame_start=1)

    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.audio_codec = 'AAC'
    scene.render.ffmpeg.audio_bitrate = 192
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    scene.render.filepath = OUT_MP4
    bpy.ops.render.render(animation=True)
    print(f"[MARS-MUX] Done -> {OUT_MP4}", flush=True)


if __name__ == "__main__":
    synthesize_mars_sfx(WAV_PATH)
    mux_via_blender_vse()
