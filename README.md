<div align="center">

# `ai-blender-visual-lab`

**零插件、纯 Python 代码驱动的 Blender 5.3 电影级 3D 视觉实验室**
<br />
<sub><i>Zero-plugin, pure Python (`bpy`) cinematic 3D scenes, mechanical breakdowns, and beginner-friendly AI visual prompt packs for Blender 5.3+.</i></sub>

<br />

<p>
  <a href="https://www.blender.org/"><img src="https://img.shields.io/badge/Blender-5.3%2B-EA7600?style=flat-square&logo=blender&logoColor=white" alt="Blender 5.3+" /></a>
  <img src="https://img.shields.io/badge/Pure%20Python-bpy-3776AB?style=flat-square&logo=python&logoColor=white" alt="Pure Python" />
  <img src="https://img.shields.io/badge/Plugins-Zero%20Required-10B981?style=flat-square" alt="Zero Plugins" />
  <img src="https://img.shields.io/badge/Peak%20VRAM-%3C%204%20GB-6366F1?style=flat-square" alt="VRAM < 4GB" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-222222?style=flat-square" alt="MIT License" /></a>
  <a href="https://x.com/heyshiwen"><img src="https://img.shields.io/badge/Follow-%40heyshiwen-000000?style=flat-square&logo=x&logoColor=white" alt="Follow @heyshiwen on X" /></a>
</p>

<p>
  <a href="#-open-source-showcases--开源案例">开源案例</a> ·
  <a href="#-3-minute-quick-start--3-分钟零基础上手">3 分钟上手</a> ·
  <a href="#-prompt-packs--4-套小白提示词包">提示词包</a> ·
  <a href="#-benchmarks--实测硬件与渲染耗时">实测耗时</a> ·
  <a href="#-series-roadmap--系列更新路线图">更新路线图</a>
</p>

<br />

<img src="assets/01_cover_gargantua_wipe.png" alt="Gargantua Black Hole Wireframe to Cycles Raytracing Wipe" width="100%" />

<sub><i>Pure Python procedural Gargantua black hole in Blender 5.3 Cycles (128 SPP, zero third-party add-ons, peak VRAM &lt; 4 GB).</i></sub>

</div>

<br />

## ✨ Why This Repo? / 为什么做这个仓库？

大多数 AI 生成的 Blender 脚本止步于“能跑通的白模玩具”。本仓库开源了 **[@heyshiwen](https://x.com/heyshiwen)** 使用 **Gemini 4 Pro + Antigravity + Blender 5.3** 完整跑通的 **2 个纯代码电影级 3D 工程** 与 **4 套小白可直接复制的提示词包**，核心解决三个问题：

- **零插件可复现**：不依赖任何付费资产或外部插件，打开原生 Blender 5.3 粘贴脚本即可生成完整场景、材质、灯光与运镜。
- **把“写代码”与“看图挑刺”拆开**：用独立只读审图提示词逐帧排查塑料感、全反射伪影与 Cycles 阴影终结线黑斑，告别盲目重抽。
- **低显存友好与按需渲染**：两个场景峰值显存均 `< 4 GB`，并提供按激光扫光切镜区间的分段渲染脚本，实测节省 **56.6%** 无效算力。

---

## 🎬 Open-Source Showcases / 开源案例

| 维度 | Case 01 · 卡冈图雅黑洞 (`01_gargantua_black_hole`) | Case 02 · ARES-IX 火星基地拆解 (`02_ares_ix_mars_base`) |
| :--- | :--- | :--- |
| **核心形态** | 四层 VFX 结构（纯黑视界球 + 光子环 + 3 层错速吸积盘 + 引力透镜拱环） | 全程序化硬表面基地 + 六轮探测车 + 径向错峰爆炸拆解与弹簧回装 |
| **场景规模** | 纯程序化极坐标 UV 螺旋着色器 + X 轴多普勒频移 | **131** 个独立物体 · **60,744** 面 · **122** 个可独立拆解部件 |
| **成片规格** | 1920×1080 · 30 fps · 300 帧 (10s) · 线框扫光转光追 + 合成音效 | 1920×1080 · 30 fps · 450 帧 (15s) · 三通道扫光 + 帧同步音效 |
| **渲染方案** | Cycles OptiX · 128 SPP · AgX + OIDN | Cycles OptiX · 256 SPP · 按需分段渲染（省 56.6% 帧数） |
| **实测耗时** | **2.96 s/f** · 全程 **16m 41s** | **234 帧 Cycles 终版** · 全流程 **61 min** |
| **峰值显存** | `< 4 GB` | `< 4 GB` |

<br />

### Case 01 · 零插件卡冈图雅黑洞（折射伪影排错对照）

通过拆离单层折射球，改用独立上下爱因斯坦拱环 + Fresnel 光子环，并将吸积盘发光强度由 `22.0` 压回 `4.6`，消除赤道面全反射黑边与中心过曝发白。

<div align="center">
  <img src="assets/02_bh_before_after_macro.png" alt="Black Hole Before After Macro Comparison" width="96%" />
</div>

<br />

### Case 02 · 131 零件火星基地（V1 白模 → V4 Cycles 终版演进）

同一机位 Frame 0001 经历 3 轮只读审图返工：切开环形坑壁补远山与带环行星、替换程序化砖块/波纹为三尺度 FBM 坡度沙尘、修复 Cycles 低角度掠射阴影黑斑。

<div align="center">
  <img src="assets/02_evolution_minimal.png" alt="Mars Base Lookdev Evolution V1 to V4" width="96%" />
</div>

<br />

### 三条 AI 视觉工作流选型对照

在纯代码 3D 场景之外，仓库同时记录了纯代码 VFX、程序化机械拆解与纯 AI 短片三条路线的边界与适用场景，便于按项目目标直接选型：

<div align="center">
  <img src="assets/05_three_workflows_matrix.png" alt="Three AI Visual Workflows Matrix" width="96%" />
</div>

---

## 🚀 3-Minute Quick Start / 3 分钟零基础上手

> **前置环境**：安装免费的 [Blender 5.3+](https://www.blender.org/download/)（Windows / macOS / Linux 均可，无需安装任何插件或额外 Python 包）。

### 方式 A：小白图形界面版（无需敲命令）

1. 打开 **Blender 5.3**，点击顶部菜单栏切换到 **`Scripting`**（脚本）工作区。
2. 点击中间文本编辑器的 **`+ New`**（新建），将以下任意脚本全文粘贴进去：
   - 黑洞场景：`01_gargantua_black_hole/build_black_hole.py`
   - 火星基地：`02_ares_ix_mars_base/build_mars_base.py`
3. 点击编辑器上方的 **`▶ Run Script`**（快捷键 `Alt + P`），等待 2~5 秒即可在 3D 视口看到完整模型。
4. 按 **`Numpad 0`** 进入摄像机视角，按 **`Space`** 播放动画；点击右上角球体图标切换至 **Rendered** 即可预览光影。

### 方式 B：开发者命令行版（无头批量构建与渲染）

```bash
# 1. 克隆仓库
git clone https://github.com/shiwen-vibe/ai-blender-visual-lab.git
cd ai-blender-visual-lab

# 2. 构建并渲染黑洞单帧预览（--preview 只渲第 1 帧）
blender --background --python 01_gargantua_black_hole/build_black_hole.py -- --preview

# 3. 批量渲染黑洞完整 10s 扫光成片（需 GPU）
blender --background 01_gargantua_black_hole/black_hole_cinema.blend --python 01_gargantua_black_hole/render_black_hole.py

# 4. 构建 131 零件火星基地 + Lookdev 升级 + 按需分段渲染（省 56.6% 算力）
blender --background --python 02_ares_ix_mars_base/build_mars_base.py
blender --background 02_ares_ix_mars_base/mars_mech_breakdown.blend --python 02_ares_ix_mars_base/upgrade_lookdev.py
blender --background 02_ares_ix_mars_base/mars_mech_breakdown_workstation_cycles.blend --python 02_ares_ix_mars_base/render_mars_on_demand.py
```

<details>
<summary><b>💡 轻薄本 / 核显防卡死建议（点击展开）</b></summary>

- **构图与动画阶段**：优先在本地用 **EEVEE** 预览（约 `1.7 s/f`），确认运镜与拆解节奏无误后再切 Cycles。
- **材质排错阶段**：在 Cycles 下仅渲染 **1 帧 32-SPP** 检查阴影终结线、折射伪影和曝光，确认零穿帮后再提交高采样批量渲染。
- **显存门槛**：两个工程峰值显存均 `< 4 GB`，普通 RTX 3060 / 4060 / 4070 或按小时租用云端单卡均可轻松跑通。

</details>

---

## 📁 Repository Structure / 目录结构

```text
ai-blender-visual-lab/
├── assets/                                   # README 主视觉与微距排错图板
│   ├── 01_cover_gargantua_wipe.png           # 黑洞线框 / Cycles 光追切割主视觉
│   ├── 02_bh_before_after_macro.png          # 黑洞折射伪影修复前后微距对照
│   ├── 02_evolution_minimal.png              # 火星基地 V1→V4 演进对照
│   ├── 03_mars_cycles_bug_macro.png          # 32-SPP 单帧排错 vs 256-SPP 终版微距
│   ├── 04_frame_budget_timeline.png          # 450 帧按需渲染时间轴与耗时对照
│   └── 05_three_workflows_matrix.png         # 三条 AI 视觉工作流选型矩阵
├── 01_gargantua_black_hole/                  # 案例 01：零插件卡冈图雅黑洞
│   ├── build_black_hole.py                   # 四层结构、无缝极坐标 UV 与多普勒着色器
│   └── render_black_hole.py                  # Cycles 128-SPP 渲染、线框扫光与深空音效合成
├── 02_ares_ix_mars_base/                     # 案例 02：131 零件火星基地机械拆解
│   ├── build_mars_base.py                    # 131 物体 / 122 拆解件建模与径向爆炸动画
│   ├── upgrade_lookdev.py                    # Cycles 写实材质、峡谷地形与阴影伪影修复
│   ├── render_mars_on_demand.py              # 按扫光切镜区间分段渲染（省 56.6% 算力）
│   └── add_mars_audio.py                     # 纯 Python 帧同步机械与点火音效合成
├── prompts/                                  # 4 套可直接复制的小白提示词包
│   ├── 01_beginner_starter_prompt.md         # 零基础通用起手模板（含黑洞/怀表/玻璃杯 3 个例子）
│   ├── 02_readonly_lookdev_critic_prompt.md  # 独立只读审图 Agent（专抓塑料感与穿帮）
│   ├── 03_error_rescue_prompt.md             # 代码报错 / 画面全黑翻车时的救场提示词
│   └── 04_ai_shortfilm_continuity_prompt.md  # AI 短片视觉锚点与连戏防漂移模板
├── LICENSE                                   # MIT License
└── README.md
```

---

## 🧠 Prompt Packs / 4 套小白提示词包

所有提示词均经过实际工程验证，兼容 Gemini / Claude / GPT 系列模型，复制后可直接替换 `[ ]` 里的主体生成自己的 3D 场景或执行审图排错：

| 编号 | 文件路径 | 适用任务 | 核心解决的痛点 |
| :--- | :--- | :--- | :--- |
| **01** | [`prompts/01_beginner_starter_prompt.md`](prompts/01_beginner_starter_prompt.md) | 零基础通用起手模板 | 不懂 Python 也能一键生成 Blender 5.3 场景（附黑洞 / 机械怀表 / 赛博玻璃杯 3 个填空例子） |
| **02** | [`prompts/02_readonly_lookdev_critic_prompt.md`](prompts/02_readonly_lookdev_critic_prompt.md) | 独立只读审图与去塑料感 | 另开空白窗口专抓塑料感、砖块花纹与阴影黑斑，强制输出最小改法 |
| **03** | [`prompts/03_error_rescue_prompt.md`](prompts/03_error_rescue_prompt.md) | 报错 / 画面全黑救场 | 遇到 Blender 5.3 红字报错或渲染全黑时，直接让 AI 自查并给完整替换代码 |
| **04** | [`prompts/04_ai_shortfilm_continuity_prompt.md`](prompts/04_ai_shortfilm_continuity_prompt.md) | 多镜头 AI 短片一致性锁死 | 固定人物外貌、光线方向与关键连戏道具，防止切镜头漂移 |

---

## 📊 Benchmarks / 实测硬件与渲染耗时

所有数据均来自真实渲染日志，未做加速插值或降分辨率处理：

| 场景 / 通道 | 场景复杂度 | 渲染器与采样 | 实测硬件 | 单帧耗时 | 有效渲染帧数 | 总耗时 | 峰值显存 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **黑洞 · Cycles 终版** | 4 层 VFX 结构 + 极坐标着色器 | Cycles OptiX · `128 SPP` | RTX PRO 6000 | **2.96 s/f** | 300 帧 (10s) | **16m 41s** | `< 4 GB` |
| **火星基地 · Cycles 终版** | 131 物体 · 60,744 面 · 122 拆解件 | Cycles OptiX · `256 SPP` | RTX PRO 6000 | **12.85 s/f** | **234 帧** (按需) | **61 min** *(含三通道)* | `< 4 GB` |
| **火星基地 · 按需渲染节省** | Final + Clay + Wire 三通道 | 激光扫光区间分段策略 | RTX PRO 6000 | — | 586 / 1,350 帧 | **节省 56.6%** | `< 4 GB` |
| **火星基地 · 本机 CPU 对照** | 同场景（验证端侧极限） | Cycles CPU · `48 SPP` | Ryzen 7 8840HS (16T) | **237.95 s/f** | 单帧基准测试 | ~15.5 h *(234 帧估算)* | — |

<div align="center">
  <img src="assets/04_frame_budget_timeline.png" alt="450-Frame On-Demand Render Timeline and Hardware Benchmark" width="96%" />
</div>

---

## 🗺️ Series Roadmap / 系列更新路线图

本仓库作为 **[@heyshiwen](https://x.com/heyshiwen)**「AI 视觉实战」系列的长期开源底座，每发一篇新 X 长文都会往这里同步补充新案例与脚本：

- [x] **EP01 · Gargantua Black Hole**：零插件纯 Python 黑洞建模、多普勒频移着色器与线框扫光合成
- [x] **EP02 · ARES-IX Mars Base**：131 零件火星基地程序化拆解、3 轮只读审图返工与按需分段渲染
- [x] **Prompt Kit v1.0**：开源 4 套小白可直接复制的起手、审图、救场与 AI 短片连戏提示词
- [x] **Tool 03 · [`03_gpt63_live_to_5_shorts_kit`](03_gpt63_live_to_5_shorts_kit/)**：长视频 → 5 页精确时间码画面目录、9:16 双行字幕批量成片与逐句中点字幕抽帧自检工具包（纯 Python + FFmpeg，源码直跑）
- [ ] **EP03 · 零基础轻量单案例全流程**：从零带跑一个日常数码/机械小场景，覆盖所有新手报错排查
- [ ] **EP04 · 更多新题材实测**：数码硬件爆炸结构、建筑空间光影与微缩风格化景观
- [ ] **Toolchain · 通用扫光合成与低成本云端显卡实测**：把三通道按需渲染和扫光封装成一键复用工具

---

## 🤝 Community & Feedback / 关注与点播

- **关注系列更新**：在 X (Twitter) 关注 **[@heyshiwen](https://x.com/heyshiwen)**，获取每期完整复盘长文、成片演示与踩坑笔记。
- **点播下一期场景**：想看 AI 用纯代码在 Blender 里拆解什么物体（机械腕表、相机镜头、空间站、建筑空间等）？欢迎直接提 **[GitHub Issue](https://github.com/shiwen-vibe/ai-blender-visual-lab/issues)** 留言点播。
- **觉得有启发？** 欢迎点击右上角 **Star ⭐** 支持 [ai-blender-visual-lab](https://github.com/shiwen-vibe/ai-blender-visual-lab)，后续每期新案例都会第一时间更新在这里。

---

<div align="center">

MIT License © 2026 [阿文 (@heyshiwen)](https://x.com/heyshiwen)

</div>
