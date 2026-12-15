#!/usr/bin/env python3
"""
XART-043 长视频 -> 5 页画面目录 & 中文竖屏短视频批量剪辑工具（源码直跑，不打包 exe）

子命令：
  1. storyboard      : 一条命令把长视频按每段 N 分钟（默认 10 分钟，每 30 秒 1 帧，5x4 排布）
                       生成带精确全局时间码的画面目录图（50 分钟 -> 5 页 100 格），3 秒跳过广告与水话。
  2. slice           : 把长视频按指定分钟数（默认 10 分钟）切成轻量分段 MP4（可选 MP3），
                       与本文 49 分 57 秒实测参数一致（480p / 5fps / crf 30）。
  3. cut             : 读取剪辑清单 JSON（或外部 SRT），从高清原片批量导出 1080x1920 中文竖屏成片。
                       支持两种竖屏构图：
                         - pip         : 保留完整 16:9 横屏演示（适合代码/PPT/录屏）+ 模糊背景 + 顶部标题 + 底部字幕
                         - center_crop : 居中满屏裁成 9:16（适合单人口播且主体居中）
  4. check-subtitles : 对每条导出成片的全部字幕逐句取中点抽帧并拼成核查总览图，
                       一眼排查折成 3 行、顶边遮挡画面或字幕不同步。

用法示例：
  python -B -X utf8 live_to_shorts_kit.py storyboard --input live_50m.mp4 --out-dir storyboards
  python -B -X utf8 live_to_shorts_kit.py slice --input live_50m.mp4 --out-dir segments --minutes 10 --height 480 --fps 5 --crf 30 --also-mp3
  python -B -X utf8 live_to_shorts_kit.py cut --input live_50m.mp4 --clips sample_clips_manifest.json --out-dir shorts --layout pip --pad-before 0 --pad-after 0
  python -B -X utf8 live_to_shorts_kit.py cut --input live_50m.mp4 --clips sample_clips_manifest.json --out-dir shorts --only clip_04_agent_arch
  python -B -X utf8 live_to_shorts_kit.py check-subtitles --shorts-dir shorts --clips sample_clips_manifest.json --out-dir subtitle_audit
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any


def resolve_ffmpeg() -> str:
    env_bin = os.environ.get("FFMPEG_BIN")
    if env_bin and Path(env_bin).exists():
        return env_bin
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise RuntimeError(
            "未找到 ffmpeg。请安装 ffmpeg 并加入 PATH，或执行 pip install imageio-ffmpeg。"
        ) from exc


def probe_media(ffmpeg_bin: str, path: Path) -> dict[str, Any]:
    r = subprocess.run(
        [ffmpeg_bin, "-i", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    dur_s = 0.0
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
    if m:
        dur_s = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    res = None
    m2 = re.search(r"Video:.*?,\s*(\d{3,4}x\d{3,4})", r.stderr)
    if m2:
        res = m2.group(1)
    size_bytes = path.stat().st_size if path.exists() else 0
    return {
        "path": str(path),
        "duration_s": round(dur_s, 3),
        "resolution": res,
        "size_mib": round(size_bytes / (1024 * 1024), 2),
        "size_mb": round(size_bytes / (1024 * 1024), 2),  # kept for backward compatibility (MiB base)
    }


def parse_ts(ts: str | float | int) -> float:
    if isinstance(ts, (int, float)):
        val = float(ts)
    else:
        s = str(ts).strip().replace(",", ".")
        parts = s.split(":")
        if len(parts) == 3:
            val = int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        elif len(parts) == 2:
            val = int(parts[0]) * 60 + float(parts[1])
        else:
            val = float(s)
    if not math.isfinite(val):
        raise ValueError(f"非法时间戳: {ts!r}")
    return val


def fmt_ts_srt(sec: float) -> str:
    sec = max(0.0, sec)
    ms = int(round(sec * 1000))
    h, rem = divmod(ms, 3600_000)
    m, rem = divmod(rem, 60_000)
    s, ms_rem = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms_rem:03d}"


def escape_ff_path(p: Path) -> str:
    """Windows 下 ffmpeg subtitles/drawtext 滤镜路径转义（反斜杠改斜杠，盘符冒号转义）。"""
    s = str(p.resolve()).replace("\\", "/")
    s = s.replace(":", r"\:")
    s = s.replace("'", r"\'")
    return s


def escape_drawtext(text: str) -> str:
    return (
        text.replace("\\", r"\\")
        .replace(":", r"\:")
        .replace("'", r"\'")
        .replace("%", r"\%")
        .replace("\n", r"\n")
    )


def find_cn_font() -> Path | None:
    candidates = [
        Path(r"C:\Windows\Fonts\msyhbd.ttc"),
        Path(r"C:\Windows\Fonts\msyh.ttc"),
        Path(r"C:\Windows\Fonts\simhei.ttf"),
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


def cmd_slice(args: argparse.Namespace) -> None:
    if args.minutes <= 0:
        raise SystemExit(f"--minutes 必须大于 0，当前值: {args.minutes}")
    if args.height <= 0 or args.fps <= 0:
        raise SystemExit("--height 和 --fps 必须为正整数")

    ffmpeg = resolve_ffmpeg()
    src = Path(args.input).resolve()
    if not src.exists():
        raise SystemExit(f"找不到输入视频: {src}")
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = probe_media(ffmpeg, src)
    total_s = meta["duration_s"]
    if total_s <= 0:
        raise SystemExit(f"无法解析源视频时长: {src}")

    seg_s = max(1.0, float(args.minutes) * 60.0)
    results = []
    t_all = time.time()
    idx = 1
    cur = 0.0
    while cur < total_s - 0.5:
        dur = min(seg_s, total_s - cur)
        t0 = time.time()
        out_mp4 = out_dir / f"seg_{idx:02d}_{int(cur // 60):02d}m_to_{int((cur + dur) // 60):02d}m.mp4"
        cmd = [
            ffmpeg,
            "-y",
            "-ss",
            f"{cur:.3f}",
            "-i",
            str(src),
            "-t",
            f"{dur:.3f}",
            "-vf",
            f"scale=-2:{args.height},fps={args.fps}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            str(args.crf),
            "-c:a",
            "aac",
            "-b:a",
            "64k",
            "-ac",
            "1",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError(f"分段失败 seg_{idx:02d}: {r.stderr[-400:]}")
        mp4_elapsed = round(time.time() - t0, 2)
        rec: dict[str, Any] = {
            "segment": idx,
            "start_s": round(cur, 2),
            "end_s": round(cur + dur, 2),
            "duration_s": round(dur, 2),
            "file": str(out_mp4),
            "size_mib": round(out_mp4.stat().st_size / (1024 * 1024), 2),
            "size_mb": round(out_mp4.stat().st_size / (1024 * 1024), 2),
            "elapsed_s": mp4_elapsed,
        }
        if args.also_mp3:
            out_mp3 = out_mp4.with_suffix(".mp3")
            r_a = subprocess.run(
                [ffmpeg, "-y", "-i", str(out_mp4), "-vn", "-c:a", "libmp3lame", "-b:a", "64k", str(out_mp3)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if r_a.returncode == 0 and out_mp3.exists():
                rec["mp3_file"] = str(out_mp3)
                rec["mp3_mib"] = round(out_mp3.stat().st_size / (1024 * 1024), 2)
                rec["mp3_mb"] = rec["mp3_mib"]
            else:
                rec["mp3_warning"] = f"MP3 导出失败: {r_a.stderr[-200:]}"
                print(f"[WARN seg_{idx:02d}] {rec['mp3_warning']}")
        results.append(rec)
        print(f"[SLICE {idx:02d}] {rec['start_s']:.0f}s-{rec['end_s']:.0f}s -> {rec['size_mib']} MiB ({rec['elapsed_s']}s)")
        cur += seg_s
        idx += 1

    manifest = {
        "source": meta,
        "slice_minutes": args.minutes,
        "height": args.height,
        "fps": args.fps,
        "crf": args.crf,
        "total_elapsed_s": round(time.time() - t_all, 2),
        "segments": results,
    }
    mpath = out_dir / "segments_manifest.json"
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SLICE DONE | segments={len(results)} | elapsed={manifest['total_elapsed_s']}s | manifest={mpath}")


def write_clip_srt(
    clip: dict[str, Any],
    out_srt: Path,
    clip_start_s: float,
    pre_shift_s: float,
    clip_dur_s: float,
    clips_dir: Path,
) -> Path | None:
    if clip.get("srt_path"):
        cand = Path(clip["srt_path"])
        if not cand.is_absolute():
            cand = (clips_dir / cand).resolve()
        if not cand.exists():
            raise SystemExit(f"找不到外部字幕文件 srt_path: {cand}")
        return cand

    subs = clip.get("subtitles") or []
    if not subs:
        return None

    lines = []
    prev_end = -1.0
    for i, item in enumerate(subs, 1):
        s = parse_ts(item["start"])
        e = parse_ts(item["end"])
        if item.get("absolute", False):
            s = max(0.0, s - clip_start_s)
            e = max(0.0, e - clip_start_s)
        else:
            # 当片头增加 pad_before 时，相对时间字幕同步后移，防止字幕提前
            s += pre_shift_s
            e += pre_shift_s
        if s < 0 or e <= s:
            raise ValueError(f"片段 {clip.get('id')} 第 {i} 条字幕时间非法: {s} -> {e}")
        if s < prev_end - 0.05:
            print(f"[WARN {clip.get('id')}] 第 {i} 条字幕与上一条存在重叠 ({s:.2f}s < {prev_end:.2f}s)")
        if e > clip_dur_s + 0.5:
            print(f"[WARN {clip.get('id')}] 第 {i} 条字幕结束时间 {e:.2f}s 超过片段时长 {clip_dur_s:.2f}s")
        prev_end = e
        text = str(item["text"]).strip()
        if not text:
            raise ValueError(f"片段 {clip.get('id')} 第 {i} 条字幕内容为空")
        lines.append(f"{i}\n{fmt_ts_srt(s)} --> {fmt_ts_srt(e)}\n{text}\n")
    out_srt.write_text("\n".join(lines), encoding="utf-8")
    return out_srt.resolve()


def cmd_cut(args: argparse.Namespace) -> None:
    if args.pad_before < 0 or args.pad_after < 0:
        raise SystemExit("--pad-before 和 --pad-after 不能为负数")

    ffmpeg = resolve_ffmpeg()
    src = Path(args.input).resolve()
    if not src.exists():
        raise SystemExit(f"找不到输入视频: {src}")
    clips_path = Path(args.clips).resolve()
    if not clips_path.exists():
        raise SystemExit(f"找不到剪辑清单: {clips_path}")
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    src_meta = probe_media(ffmpeg, src)
    total_s = src_meta["duration_s"]
    data = json.loads(clips_path.read_text(encoding="utf-8-sig"))
    clips = data["clips"] if isinstance(data, dict) else data
    if not isinstance(clips, list) or not clips:
        raise SystemExit("剪辑清单中未找到有效的 clips 列表")

    seen_ids: set[str] = set()
    for idx, clip in enumerate(clips, 1):
        cid = str(clip.get("id") or f"clip_{idx:02d}")
        if cid in seen_ids:
            raise SystemExit(f"剪辑清单存在重复片段 id: {cid}")
        seen_ids.add(cid)

    if getattr(args, "only", None):
        clips = [c for c in clips if c.get("id") == args.only]
        if not clips:
            raise SystemExit(f"未在清单中找到 id={args.only}")

    cn_font = find_cn_font()
    if cn_font is None:
        print("[WARN] 未在默认路径检测到中文字体，顶部中文标题将跳过；如需标题请安装微软雅黑或 Noto Sans CJK。")

    report = []
    t_all = time.time()
    for idx, clip in enumerate(clips, 1):
        cid = str(clip.get("id") or f"clip_{idx:02d}")
        pad_pre = float(clip["pad_before_s"]) if "pad_before_s" in clip and clip["pad_before_s"] is not None else float(args.pad_before)
        pad_post = float(clip["pad_after_s"]) if "pad_after_s" in clip and clip["pad_after_s"] is not None else float(args.pad_after)
        if pad_pre < 0 or pad_post < 0:
            raise ValueError(f"片段 {cid} 的 pad_before_s / pad_after_s 不能为负")

        raw_s = parse_ts(clip["start"])
        raw_e = parse_ts(clip["end"])
        if raw_e <= raw_s:
            raise ValueError(f"片段 {cid} 结束时间必须大于开始时间: {raw_s} -> {raw_e}")
        if total_s > 0 and raw_s >= total_s:
            raise ValueError(f"片段 {cid} 开始时间 {raw_s}s 超出原片时长 {total_s}s")

        start_s = max(0.0, raw_s - pad_pre)
        end_s = min(total_s, raw_e + pad_post) if total_s > 0 else (raw_e + pad_post)
        dur_s = end_s - start_s
        if dur_s < 0.5:
            raise ValueError(f"片段 {cid} 有效时长过短: {dur_s:.2f}s")
        pre_shift_s = raw_s - start_s

        layout = str(clip.get("layout") or args.layout)
        if layout not in ("pip", "center_crop"):
            raise ValueError(f"片段 {cid} 使用了不支持的 layout={layout!r}（仅支持 pip / center_crop）")

        out_mp4 = out_dir / f"{cid}_9x16_zh.mp4"
        out_srt = out_dir / f"{cid}_zh.srt"
        srt_file = write_clip_srt(clip, out_srt, start_s, pre_shift_s, dur_s, clips_path.parent)

        title_line1 = str(clip.get("banner_line1") or clip.get("title_zh") or "").strip()
        title_line2 = str(clip.get("banner_line2") or "").strip()

        filters = []
        if layout == "center_crop":
            filters.append("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[base]")
            sub_margin_v = 48
        else:
            # pip: 保留完整 16:9 横屏演示（1080x608 居中于 y=656..1264），上下留出模糊背景放标题与字幕
            filters.append(
                "[0:v]split=2[bg_in][fg_in];"
                "[bg_in]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:6,eq=brightness=-0.22:saturation=0.75[bg];"
                "[fg_in]scale=1080:-2:force_original_aspect_ratio=decrease[fg];"
                "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[base]"
            )
            sub_margin_v = 56

        cur_label = "base"
        if title_line1 and cn_font:
            font_esc = escape_ff_path(cn_font)
            t1 = escape_drawtext(title_line1)
            fsize1 = 50 if len(title_line1) <= 17 else 44
            dt_parts = [
                f"drawbox=x=48:y=360:w=984:h={'210' if title_line2 else '126'}:color=black@0.68:t=fill",
                f"drawtext=fontfile='{font_esc}':text='{t1}':fontcolor=white:fontsize={fsize1}:x=(w-text_w)/2:y=396",
            ]
            if title_line2:
                t2 = escape_drawtext(title_line2)
                fsize2 = 36 if len(title_line2) <= 23 else 32
                dt_parts.append(
                    f"drawtext=fontfile='{font_esc}':text='{t2}':fontcolor=#FFE066:fontsize={fsize2}:x=(w-text_w)/2:y=482"
                )
            filters.append(f"[{cur_label}]" + ",".join(dt_parts) + "[titled]")
            cur_label = "titled"

        if srt_file and srt_file.exists():
            srt_esc = escape_ff_path(srt_file)
            style = (
                f"FontName=Microsoft YaHei,FontSize=11.5,Bold=1,PrimaryColour=&H00FFFFFF,"
                f"OutlineColour=&H00000000,BackColour=&H90000000,BorderStyle=3,"
                f"Outline=1.5,Shadow=0,Alignment=2,MarginV={sub_margin_v},MarginL=20,MarginR=20"
            )
            filters.append(f"[{cur_label}]subtitles='{srt_esc}':force_style='{style}'[vout]")
            cur_label = "vout"

        filter_complex = ";".join(filters)
        t0 = time.time()
        cmd = [
            ffmpeg,
            "-y",
            "-ss",
            f"{start_s:.3f}",
            "-i",
            str(src),
            "-t",
            f"{dur_s:.3f}",
            "-filter_complex",
            filter_complex,
            "-map",
            f"[{cur_label}]",
            "-map",
            "0:a:0?",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "21",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError(f"导出失败 {cid}: {r.stderr[-600:]}")

        out_meta = probe_media(ffmpeg, out_mp4)
        rec = {
            "id": cid,
            "title_zh": title_line1,
            "raw_start_s": round(raw_s, 2),
            "raw_end_s": round(raw_e, 2),
            "padded_start_s": round(start_s, 2),
            "padded_end_s": round(end_s, 2),
            "duration_s": out_meta["duration_s"],
            "resolution": out_meta["resolution"],
            "size_mib": out_meta["size_mib"],
            "size_mb": out_meta["size_mb"],
            "layout": layout,
            "srt_file": str(srt_file) if srt_file else None,
            "output_mp4": str(out_mp4),
            "render_elapsed_s": round(time.time() - t0, 2),
        }
        report.append(rec)
        print(
            f"[CUT {cid}] {rec['padded_start_s']:.1f}s-{rec['padded_end_s']:.1f}s "
            f"({rec['duration_s']:.1f}s) | {rec['resolution']} | {rec['size_mib']} MiB | {rec['render_elapsed_s']}s"
        )

    summary = {
        "source": src_meta,
        "only_clip": getattr(args, "only", None),
        "clips_count": len(report),
        "total_render_elapsed_s": round(time.time() - t_all, 2),
        "outputs": report,
    }
    report_name = f"render_report_{args.only}.json" if getattr(args, "only", None) else "render_report.json"
    rpath = out_dir / report_name
    rpath.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"CUT DONE | clips={len(report)} | total_render={summary['total_render_elapsed_s']}s | report={rpath}")


def fmt_mmss(sec: float) -> str:
    sec = max(0, int(round(sec)))
    m, s = divmod(sec, 60)
    return f"{m:02d}:{s:02d}"


def cmd_storyboard(args: argparse.Namespace) -> None:
    if args.minutes <= 0 or args.interval <= 0 or args.cols <= 0 or args.rows <= 0:
        raise SystemExit("--minutes / --interval / --cols / --rows 必须为正数")

    ffmpeg = resolve_ffmpeg()
    src = Path(args.input).resolve()
    if not src.exists():
        raise SystemExit(f"找不到输入视频: {src}")
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    meta = probe_media(ffmpeg, src)
    total_s = meta["duration_s"]
    if total_s <= 0:
        raise SystemExit(f"无法解析源视频时长: {src}")

    cn_font = find_cn_font()
    font_opt = f"fontfile='{escape_ff_path(cn_font)}':" if cn_font else ""
    seg_s = float(args.minutes) * 60.0
    interval = float(args.interval)
    half = interval / 2.0
    max_frames = args.cols * args.rows
    thumb_w = int(args.thumb_width)

    boards = []
    t_all = time.time()
    page = 1
    cur = 0.0
    while cur < total_s - 0.5:
        dur = min(seg_s, total_s - cur)
        out_png = out_dir / f"seg_{page:02d}_board.png"
        # 用真实解码帧 t + cur 作为全局时间戳，彻底避免 fps 抽帧相位漂移
        select_expr = f"gte(t,{half:.3f})*(isnan(prev_selected_t)+gte(t-prev_selected_t,{interval:.3f}))"
        ts_text = f"%{{eif\\:floor((t+{cur:.3f})/60)\\:d\\:2}}\\:%{{eif\\:mod(floor(t+{cur:.3f}),60)\\:d\\:2}}"
        vf = (
            f"select='{select_expr}',showinfo,"
            f"scale={thumb_w}:-2:flags=lanczos,"
            f"drawbox=x=10:y=10:w=112:h=40:color=black@0.82:t=fill,"
            f"drawtext={font_opt}text='{ts_text}':fontcolor=#FFE066:fontsize=26:x=20:y=18,"
            f"tile={args.cols}x{args.rows}:padding=4:margin=4:color=0x111111"
        )
        t0 = time.time()
        cmd = [
            ffmpeg,
            "-y",
            "-ss",
            f"{cur:.3f}",
            "-i",
            str(src),
            "-t",
            f"{dur:.3f}",
            "-vf",
            vf,
            "-fps_mode",
            "vfr",
            "-frames:v",
            "1",
            "-update",
            "1",
            str(out_png),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0 or not out_png.exists():
            raise RuntimeError(f"画面目录生成失败 page {page}: {r.stderr[-500:]}")

        pts_list = [float(m) + cur for m in re.findall(r"pts_time:(\d+(?:\.\d+)?)", r.stderr)]
        pts_list = pts_list[:max_frames]
        rec = {
            "segment": page,
            "file": out_png.name,
            "start_s": round(cur, 2),
            "end_s": round(cur + dur, 2),
            "frames": len(pts_list),
            "first_ts": fmt_mmss(pts_list[0]) if pts_list else fmt_mmss(cur),
            "last_ts": fmt_mmss(pts_list[-1]) if pts_list else fmt_mmss(cur + dur),
            "elapsed_s": round(time.time() - t0, 2),
        }
        boards.append(rec)
        print(
            f"[BOARD {page:02d}] {rec['first_ts']}..{rec['last_ts']} "
            f"({rec['frames']} frames) -> {out_png.name} ({rec['elapsed_s']}s)"
        )
        cur += seg_s
        page += 1

    manifest = {
        "source": meta,
        "sampling_rule": f"exact select at local offset +{half:.1f}s every {interval:.1f}s with global pts_time stamped",
        "cols": args.cols,
        "rows": args.rows,
        "total_elapsed_s": round(time.time() - t_all, 2),
        "boards": boards,
    }
    mpath = out_dir / "storyboards_manifest.json"
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"STORYBOARD DONE | pages={len(boards)} | total={manifest['total_elapsed_s']}s | manifest={mpath}")


def parse_srt_cues(srt_path: Path) -> list[dict[str, Any]]:
    raw = srt_path.read_text(encoding="utf-8", errors="replace")
    blocks = re.split(r"\r?\n\s*\r?\n", raw.strip())
    cues = []
    for blk in blocks:
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        ts_line = next((ln for ln in lines if "-->" in ln), None)
        if not ts_line:
            continue
        left, right = [x.strip() for x in ts_line.split("-->", 1)]
        s = parse_ts(left)
        e = parse_ts(right.split()[0])
        text_lines = lines[lines.index(ts_line) + 1 :]
        cues.append({"start": s, "end": e, "mid": round((s + e) / 2.0, 3), "text": "\n".join(text_lines)})
    return cues


def cmd_check_subtitles(args: argparse.Namespace) -> None:
    ffmpeg = resolve_ffmpeg()
    shorts_dir = Path(args.shorts_dir).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    clips_cfg = json.loads(Path(args.clips).resolve().read_text(encoding="utf-8"))
    clips = clips_cfg.get("clips", clips_cfg) if isinstance(clips_cfg, dict) else clips_cfg
    cn_font = find_cn_font()
    font_opt = f"fontfile='{escape_ff_path(cn_font)}':" if cn_font else ""

    t_all = time.time()
    report = []
    total_cues = 0
    for clip in clips:
        cid = clip["id"]
        mp4 = shorts_dir / f"{cid}_9x16_zh.mp4"
        srt = shorts_dir / f"{cid}_zh.srt"
        if not mp4.exists():
            print(f"[SKIP {cid}] 未找到成片 {mp4.name}")
            continue
        cues = parse_srt_cues(srt) if srt.exists() else [
            {
                "start": parse_ts(it["start"]),
                "end": parse_ts(it["end"]),
                "mid": round((parse_ts(it["start"]) + parse_ts(it["end"])) / 2.0, 3),
                "text": str(it["text"]).strip(),
            }
            for it in (clip.get("subtitles") or [])
        ]
        if not cues:
            continue

        tmp_dir = out_dir / f"_tmp_{cid}"
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
        tmp_dir.mkdir(parents=True, exist_ok=True)

        extracted = []
        for idx, cue in enumerate(cues, 1):
            frame_png = tmp_dir / f"cue_{idx:03d}.png"
            label = escape_drawtext(f"#{idx:02d} {cue['mid']:.1f}s")
            vf = (
                f"scale={args.thumb_width}:-2:flags=lanczos,"
                f"drawbox=x=6:y=6:w=138:h=34:color=black@0.82:t=fill,"
                f"drawtext={font_opt}text='{label}':fontcolor=#FFE066:fontsize=20:x=14:y=13"
            )
            r = subprocess.run(
                [ffmpeg, "-y", "-ss", f"{cue['mid']:.3f}", "-i", str(mp4), "-frames:v", "1", "-vf", vf, str(frame_png)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if r.returncode == 0 and frame_png.exists():
                extracted.append(frame_png)

        cols = min(args.cols, max(1, len(extracted)))
        rows = math.ceil(len(extracted) / cols) if extracted else 1
        sheet_png = out_dir / f"audit_{cid}.png"
        if extracted:
            r_tile = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-framerate",
                    "1",
                    "-i",
                    str(tmp_dir / "cue_%03d.png"),
                    "-vf",
                    f"tile={cols}x{rows}:padding=6:margin=6:color=0x141414",
                    "-frames:v",
                    "1",
                    str(sheet_png),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if r_tile.returncode != 0:
                raise RuntimeError(f"拼接字幕核查图失败 {cid}: {r_tile.stderr[-400:]}")
        shutil.rmtree(tmp_dir, ignore_errors=True)

        total_cues += len(extracted)
        rec = {
            "id": cid,
            "cues_checked": len(extracted),
            "audit_sheet": str(sheet_png),
        }
        report.append(rec)
        print(f"[AUDIT {cid}] cues={len(extracted)} -> {sheet_png.name}")

    summary = {
        "total_clips": len(report),
        "total_cues_checked": total_cues,
        "elapsed_s": round(time.time() - t_all, 2),
        "clips": report,
    }
    rpath = out_dir / "subtitle_audit_report.json"
    rpath.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"AUDIT DONE | clips={len(report)} | cues={total_cues} | elapsed={summary['elapsed_s']}s | report={rpath}")


def main() -> None:
    p = argparse.ArgumentParser(description="长视频 -> 5 页画面目录 & 中文竖屏短视频批量剪辑工具")
    sub = p.add_subparsers(dest="cmd", required=True)

    pb = sub.add_parser("storyboard", help="一条命令生成带精确全局时间码的 5 页画面目录（默认每 10 分钟 1 页 / 每 30 秒 1 帧）")
    pb.add_argument("--input", required=True)
    pb.add_argument("--out-dir", required=True)
    pb.add_argument("--minutes", type=float, default=10.0)
    pb.add_argument("--interval", type=float, default=30.0)
    pb.add_argument("--cols", type=int, default=5)
    pb.add_argument("--rows", type=int, default=4)
    pb.add_argument("--thumb-width", type=int, default=480)
    pb.set_defaults(func=cmd_storyboard)

    ps = sub.add_parser("slice", help="按固定分钟数切分轻量分析段（默认 10 分钟 / 480p / 5fps / crf 30）")
    ps.add_argument("--input", required=True)
    ps.add_argument("--out-dir", required=True)
    ps.add_argument("--minutes", type=float, default=10.0)
    ps.add_argument("--height", type=int, default=480)
    ps.add_argument("--fps", type=int, default=5)
    ps.add_argument("--crf", type=int, default=30)
    ps.add_argument("--also-mp3", action="store_true")
    ps.set_defaults(func=cmd_slice)

    pc = sub.add_parser("cut", help="按剪辑清单 JSON（或外部 srt_path）批量导出 1080x1920 竖屏成片")
    pc.add_argument("--input", required=True)
    pc.add_argument("--clips", required=True)
    pc.add_argument("--out-dir", required=True)
    pc.add_argument("--layout", choices=("pip", "center_crop"), default="pip")
    pc.add_argument("--pad-before", type=float, default=0.0)
    pc.add_argument("--pad-after", type=float, default=0.0)
    pc.add_argument("--only", default=None, help="仅重渲指定 clip id，独立写入 render_report_<id>.json，不覆盖全量报告")
    pc.set_defaults(func=cmd_cut)

    pa = sub.add_parser("check-subtitles", help="对成片全部字幕逐句中点抽帧并拼核查图，一键排错 3 行折行/顶边")
    pa.add_argument("--shorts-dir", required=True)
    pa.add_argument("--clips", required=True)
    pa.add_argument("--out-dir", required=True)
    pa.add_argument("--cols", type=int, default=5)
    pa.add_argument("--thumb-width", type=int, default=270)
    pa.set_defaults(func=cmd_check_subtitles)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
