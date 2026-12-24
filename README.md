# short-video-7step

**WorkBuddy Skill** · 从 0 到 1 制作 ≤30 秒竖屏 3D 科普短视频的 7 步流水线。

把一个知识点做成「1080×1920 / 30 fps / 3D 模型 + 中文配音 + 原创配乐 + 逐词字幕」的成片，并发布到小红书、微博。来源于 F1 技术规则科普片的实战，流程通用到任何「一个主题、三五个数字对比、一个结尾提问」的短科普。

## 7 步流程

| 步 | 目标 | 关键产物 | 用户关卡 |
|---|---|---|---|
| 1 | 选题、脚本方案、事实核对清单 | 事实表、6 句口播初稿、镜型规划 | 确认时长/画幅/音色/风格/片尾问句 |
| 2 | 搜高清参考图并选图 | `refs/*_ref.jpg`、候选总览 | 确认主选/备选 |
| 3 | 图生 3D + 几何验收 | `models/<key>/<NAME>.glb`、五视图 | 确认无炸开/缺件 |
| 4 | 贴花精修 + 回归 | GLB、查看器、预览图 | 确认铭牌清晰、无乱码 |
| 5 | 分镜 / 字幕 / 配音小样 | 分镜图、`timeline.json`、`subtitles.srt`、配音小样 | 确认文案、语速、亮词、镜型 |
| 6 | 逐帧渲染 + 配乐 + 合成成片 | `film.html`、`frames/seq`、`mix.wav`、MP4、回归拼图 | 审片；反馈定位到镜/句再迭代 |
| 7 | 封面 + 文案 + 发布 | 9:16 封面、3:4 封面、发布文案、平台证据 | 确认平台与 TAG 后发布并回传链接 |

每步详细操作、验收清单与踩坑见 [`references/step-details.md`](references/step-details.md)。

## 目录结构

```
SKILL.md                     技能主文件（何时使用、7 铁律、结构、快捷命令、核心设计、踩坑速查）
references/
  step-details.md            7 步逐项操作手册
  film-renderer.md           film.html 确定性渲染器架构
  audio-pipeline.md          TTS → 时间轴 → 配乐合成 → ducking → loudnorm
  publish.md                 封面、文案模板、小红书/微博发布流程
scripts/
  film_shot.js               无头 Chrome 截图：still 单帧 / seq 逐帧（支持 FILM_URL、CHROME 环境变量）
  encode.sh                  帧序列 + wav → H.264/AAC MP4
  make_sheet.py              MP4 抽帧拼回归拼图
assets/templates/
  tts.py                     edge-tts 逐词时码 + SAY 同音替换表
  timeline.py                时间轴 / 字幕 / 小样单一事实来源
  audio.py                   numpy 合成配乐 + 人声 ducking + 两遍 loudnorm
  film_skeleton.html         最小可跑双镜渲染骨架（改它起新片最快）
```

## 安装

把本仓库放到 WorkBuddy 的用户级 skills 目录：

```bash
git clone https://github.com/hydeila/short-video-7step.git ~/.workbuddy/skills/short-video-7step
```

之后在对话中说「做一期 30 秒短视频」「按 7 步做条科普视频」即可触发。

## 环境依赖

- Windows 11 + Git Bash；Node ≥ 22；Python 3.13（`numpy`、`Pillow`）；`ffmpeg` + `ffprobe`；Chrome；`pip install edge-tts`
- three.js r160 本地文件：`film/lib/{three.module.js,GLTFLoader.js,BufferGeometryUtils.js}` **以及** `film/utils/BufferGeometryUtils.js`
- 字体：`BarlowCondensed-ExtraBoldItalic.ttf`、`BarlowCondensed-Bold.ttf`、`NotoSansSC-VF.ttf`
- 所有页面必须经本地 HTTP 服务访问（ES module / fetch / GLB 不支持 `file://`）：
  ```bash
  python -m http.server 8899 --bind 127.0.0.1
  ```

## 30 秒主链（第 6 步）

```bash
python scripts/tts.py            # 口播 → vo_N.mp3 + vo_meta.json（逐词时码）
python scripts/timeline.py       # → film/timeline.json + subtitles.srt + vo_sample.mp3
python scripts/audio.py          # → bed/voice/premix/mix.wav（两遍 loudnorm → -15 LUFS）
node scripts/film_shot.js still _chk/s1.png 1.6 1080 1920
node scripts/film_shot.js seq frames/seq 0 889 95 1080 1920
bash scripts/encode.sh frames/seq assets/audio/mix.wav final/<slug>_1080x1920.mp4
python scripts/make_sheet.py final/<slug>_1080x1920.mp4 final/storyboard.jpg
```

## 核心设计（决定成败的 6 件事）

1. **单页确定性渲染器**：`renderAt(t, frame)` 纯函数计算相机、灯光、模型、DOM 动效、字幕、闪白、颗粒；不用 CSS transition / setTimeout，第 `i` 帧 = `renderAt(i/30)`，逐帧截图完全可重放。
2. **时间轴单一事实来源**：`timeline.json` 的 `{fps,total,frames,cuts,shots,lines}` 同时驱动画面、字幕、配乐与 SFX。
3. **字幕 = 逐词时码 + 人工亮词**：edge-tts `WordBoundary` 拿词级偏移，橙色 `#FF8A33` 高亮关键词。
4. **配乐 = 程序化合成 + 切点锚定**：112 BPM bed、切镜 whoosh/impact、每镜专属 SFX，人声能量驱动 ducking（约 −8 dB）。
5. **稳定版式套路**：顶部 kicker、中上部超大数字对比、中部主视觉、底部字幕安全区；橙 `#FF7A1A` 强调，蓝 `#2E9BFF` 只给与「电」有关的元素。
6. **口播写法**：每句 12–22 字一个信息点，句尾落到数字或对比；多音字用 `SAY` 同音替换表只改朗读文本。

## 成片硬指标

- 总时长 ≤ 30 s，1080×1920，30 fps
- H.264 High 4.2 CRF 15（约 10 Mbps）+ AAC 192k 48 kHz 立体声 + `+faststart`
- 音轨 -15 LUFS ±1、真峰值 ≤ -1 dBTP

## 搭配使用

- 3D 模型生成：`image-to-3d-model-finish`
- 平台发布：`weibo-publisher`、`xhs-trend-publisher`、`web-access`
- 详见 [`references/publish.md`](references/publish.md)
