# 长视频 → 5 条中文竖屏短视频工具包（XART-043）

本目录为纯源码 Python 工具包（不打包 `.exe`），依赖 `Python 3.10+` 与可用的 `ffmpeg`（若系统 PATH 未装 `ffmpeg`，可执行 `pip install imageio-ffmpeg`；Windows 下顶部标题默认读取微软雅黑，macOS / Linux 读取 PingFang 或 Noto Sans CJK）。

> **适用范围说明**：本工具包负责本地轻量切片与 1080×1920 竖屏硬字幕批量渲染；挑片既可用 ChatGPT / 支持视频理解的 Codex 客户端，也可用本地缩略图 + 候选音频回听完成。若使用独立 Codex CLI 调用 `gpt-6.3-astra`，请先确认 CLI 版本（OpenAI 官方帮助页要求 ChatGPT 账号登录时 CLI `>=0.177.1`）以及当前账号是否具备视频理解工具权限。

## 快速使用

1. 安装依赖（如系统 PATH 已有带 `libx264 / libass / drawtext` 的 `ffmpeg` 可跳过）：
   `pip install imageio-ffmpeg`
2. **先拆 5 页带精确时间码的画面目录**（一条命令直接从 50 分钟原片生成 5 页 `5×4` 共 100 格画面目录，每 30 秒 1 帧，读取真实解码 `pts_time` 零漂移；720p 原片实测耗时约 `19 秒`，跳过广告与水话一眼挑完）：
   `python -B -X utf8 live_to_shorts_kit.py storyboard --input live_50m.mp4 --out-dir storyboards`
3. （可选）如需要把长视频切成 10 分钟轻量分析段与 MP3（`480p / 5fps / crf 30`，5 段 MP4 合计 `39.77 MiB`，含 MP3 合计 `62.64 MiB`）：
   `python -B -X utf8 live_to_shorts_kit.py slice --input live_50m.mp4 --out-dir segments --minutes 10 --height 480 --fps 5 --crf 30 --also-mp3`
4. 挑片并生成**属于你自己的**剪辑清单 `my_clips_manifest.json`（不要直接拿样例清单去切别场直播）：
   - 可参考 `prompt_5_category_picker.txt` 让模型产出候选时间段（记得填入该段的 `offset_base_s`）；
   - 按 `sample_clips_manifest.json` 的 `{"clips": [...]}` 结构填入原片绝对秒数 `start/end` 与从 0 开始的相对字幕 `subtitles`（建议每行控制在 12–13 个汉字以内，防竖屏折成 3 行）。
5. 回到高清原片批量导出 `1080×1920` 中文竖屏成片：
   `python -B -X utf8 live_to_shorts_kit.py cut --input live_50m.mp4 --clips my_clips_manifest.json --out-dir shorts --layout pip --pad-before 0 --pad-after 0`
   - **唯一字幕编辑入口说明**：默认按 JSON 里的 `subtitles` 自动生成 `.srt` 并硬压成片，不会自动读取 `sample_srts/` 里的旧 `.srt`；如需改用外部 `.srt`，请在对应片段里显式配置 `"srt_path": "sample_srts/xxx.srt"`。
   - **字段优先级说明**：清单内每条片段的 `layout`、`pad_before_s`、`pad_after_s` 都会优先覆盖命令行同名参数；当片头增加 `pad_before` 时，脚本会自动把相对字幕同步后移，防止字幕提前。
6. **逐句中点抽帧检查全部字幕**（自动对每条成片的每一句字幕取中点拼核查图，42 句实测耗时 `8.71 秒`，一眼揪出 3 行折行或顶边遮挡）：
   `python -B -X utf8 live_to_shorts_kit.py check-subtitles --shorts-dir shorts --clips my_clips_manifest.json --out-dir subtitle_audit`
7. 仅重渲某一条微调过字幕的短片（会单独输出 `render_report_<clip_id>.json`，不会覆盖全量 `render_report.json`）：
   `python -B -X utf8 live_to_shorts_kit.py cut --input live_50m.mp4 --clips my_clips_manifest.json --out-dir shorts --only clip_04_agent_arch`
8. 如希望在 Codex 中按能力分支串联切片、粗筛、精核、渲染与全量抽帧检查，可参考 `prompt_codex_cli_end_to_end.txt`（该模板为分步能力整理版，尚未做无人干预全自动复跑）。
