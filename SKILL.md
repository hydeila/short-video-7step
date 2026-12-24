---
name: short-video-7step
description: 从 0 到 1 制作 30 秒以内竖屏 3D 科普/规则解读短视频的 7 步流水线（事实核对 → 参考图 → 图生 3D → 贴花精修 → 分镜/字幕/配音 → 逐帧渲染+配乐合成成片 → 封面/文案/发布小红书微博）。当用户要求「做一期 30 秒短视频」「从 0 到 1 做条视频」「竖屏科普视频」「3D 模型+配音+字幕+配乐+发布」时使用；也可单独复用任一环节（无头 Chrome 逐帧渲染、edge-tts 逐词时间轴、ducking 混音、封面与平台发布）。
agent_created: true
---

# short-video-7step · 竖屏科普短视频 7 步流水线

一条把「一个知识点」做成「≤30 秒、1080×1920、30 fps、带 3D 模型 + 中文配音 + 原创配乐 + 逐词字幕」成片并发布到小红书/微博的完整方法。来源于两期 F1 技术规则科普片的实战，通用到任何「一个主题、三五个数字对比、一个结尾提问」的短科普。

## 何时使用

- 用户要从零做一条短视频（选题 → 成片 → 发布），或明确说「按 7 步来、每步确认」。
- 用户只复用其中一环：把 HTML 动画页渲成 MP4、给中文口播生成逐词时码字幕、给口播配乐并做 ducking、给成片出 9:16 / 3:4 封面、发小红书/微博。
- 不适用：长视频、真人出镜、纯图文笔记（另走 xhs-trend-publisher 等的图文模式）。

## 铁律（开工先读）

1. **分步确认**：7 步每步产出都先交用户确认再进下一步，除非用户明确说「一口气跑完」。每步完成更新 `<proj>/HANDOFF.md`（产物路径、复现命令、踩坑），防上下文丢失。
2. **事实先行、口径设红线**：所有数字必须有一手来源（官网/规则 PDF/官方新闻稿），整理成「年份 × 指标」事实表，并给每条易错口径写「不说 X，改说 Y」。字幕、旁白、画面数字、成片文案共用这一张表。
3. **辅助 3D 模型必须现做**（高清参考图 → 图生 3D → 贴花精修 → 回归验收，走 `image-to-3d-model-finish` skill），已有可用模型（如赛车/主机）直接复用不重做。参考图优先同系列上一代产品，**不得用其它赛事/竞品的产品图**；只能找到通用件时选无品牌渲染图并注明「示意」。
4. **成片硬指标**：总时长 ≤30 s；1080×1920 / 30 fps / 885± 帧；H.264 High 4.2 CRF15（约 10 Mbps）+ AAC 192k 48 kHz 立体声 + `+faststart`；音轨 **-15 LUFS ±1、真峰值 ≤ -1 dBTP**。
5. **30 秒结构 = 6 镜**：S1 钩子（抛出「拆开看，就三样」）→ S2/S3/S4 各讲一件（核心数字用大数字滚动对比）→ S5 进阶/时间线（再往后的变化或三件同台）→ S6 金句 + CTA 提问（「你给几分？」）。镜长 3.5–6 s，切点落在句间停顿。
6. **一处改动、全链重跑**：改任何一句口播长度 → `tts.py`（`ONLY=Ln` 可只重生成该句）→ `timeline.py` → `audio.py` → 全量重渲 → `encode.sh` → `make_sheet.py`。只改版式不动时长 → 只重渲相关帧段。口径必须同步改字幕/旁白/成片文案。
7. **交付前清临时文件**：`_chk/`、`_reg/`、候选图、`c*.png`、render 日志；`frames/seq/` 可留（便于局部重渲）可删；后台 `http.server` 用完即停。

## 7 步总览

| 步 | 目标 | 关键产物 | 用户关卡 |
|---|---|---|---|
| 1 | 选题、脚本方案、事实核对清单 | `research/`、事实表（写进 HANDOFF）、6 句口播初稿、镜型规划 | 确认时长/画幅/配音音色/风格/片尾问句 |
| 2 | 搜高清参考图并选图 | `refs/*_ref.jpg`、候选总览 `refs/_candidates.jpg` | 确认主选/备选 |
| 3 | 图生 3D + 几何验收 | `models/<key>/<NAME>.glb`、五视图验收图 | 确认几何无炸开/缺件 |
| 4 | 贴花精修 + 回归 | `models/<key>/{<NAME>.glb,viewer.html,preview.png}` | 确认铭牌清晰、无乱码 |
| 5 | 分镜 / 字幕 / 配音小样 | `storyboard/storyboard.{html,md,jpg}`、`film/timeline.json`、`final/subtitles.srt`、`assets/audio/vo_sample.mp3` | 确认文案、语速、亮词、镜型（可要求某镜重做） |
| 6 | 逐帧渲染 + 配乐 + 合成成片 | `film/film.html`、`frames/seq/*.jpg`、`assets/audio/mix.wav`、`final/<slug>_1080x1920.mp4`、`final/storyboard.jpg` | 审片；反馈定位到具体镜/句再迭代 |
| 7 | 封面 + 文案 + 发布 | `cover/cover*.html`、`final/cover.png`、`final/cover_xhs.png`、`final/publish_copy.md`、`publish/*.png` 证据 | 确认平台与 TAG 后发布并回传链接 |

每步的详细操作、验收清单、命令、踩坑见 `references/step-details.md`。

## 标准目录布局（项目根 `<proj>/`）

```
research/          事实来源、图片搜索原始数据（img_search.py + img/*/meta.json）
refs/              确认后的参考图（engine_ref.jpg 等）
models/<key>/      <NAME>.glb、viewer.html、preview.png、_work/（生成与贴花脚本）
storyboard/        storyboard.html / .md / .jpg
assets/
  fonts/           BarlowCondensed-ExtraBoldItalic.ttf / Bold.ttf、NotoSansSC-VF.ttf
  audio/           vo_1..N.mp3、vo_meta.json、vo_sample.{mp3,wav}、bed/voice/premix/mix.wav
film/              film.html、timeline.json、lib/（three.module.js、GLTFLoader.js、BufferGeometryUtils.js）、utils/BufferGeometryUtils.js
scripts/           tts.py、timeline.py、audio.py、film_shot.js、encode.sh、make_sheet.py
cover/             cover.html（9:16）、cover_xhs.html（3:4）
frames/seq/        f_00000.jpg …（JPEG q95，约 0.36 MB/帧）
final/             <slug>_1080x1920.mp4、subtitles.srt、storyboard.jpg、cover.png、cover_xhs.png、publish_copy.md
publish/           平台证据截图、填充脚本 xhs_fill.py、wb_text.txt
HANDOFF.md         每步追加一节：产物、命令、踩坑、与上游文档的差异
```

## 环境与一次性准备

- Windows 11 + Git Bash；node ≥22；Python 3.13（numpy、Pillow）；ffmpeg + ffprobe；Chrome；`pip install edge-tts`。
- **必须本地 HTTP 服务**（ES module、fetch、GLB 都不能 file://）：
  ```bash
  cd <workspace-root> && python -m http.server 8899 --bind 127.0.0.1   # 后台任务启动，用完 TaskStop
  ```
- three.js r160 本地化：从已有项目复制 `film/lib/{three.module.js,GLTFLoader.js,BufferGeometryUtils.js}` **以及** `film/utils/BufferGeometryUtils.js`（GLTFLoader 会 import 后者，缺了 404 页面卡死）。
- 字体复制到 `assets/fonts/`（Barlow Condensed 负责数字/英文，Noto Sans SC VF 负责中文；`film.html` 用 `@font-face` 引入，`document.fonts.load` 预热 900 字重）。
- 本 skill 自带：
  - `scripts/film_shot.js`：无头 Chrome 截图（still 单帧 / seq 逐帧），支持 `FILM_URL`、`CHROME` 环境变量。
  - `scripts/encode.sh`：帧序列 + wav → MP4（`encode.sh [framesDir] [audioWav] [out.mp4]`）。
  - `scripts/make_sheet.py`：MP4 抽帧拼回归图（`make_sheet.py in.mp4 out.jpg`）。
  - `assets/templates/{tts.py,timeline.py,audio.py,film_skeleton.html}`：可直接改内容复用的工作模板。

## 快捷命令（第 6 步主链）

```bash
cd <proj>
python scripts/tts.py            # 口播 → assets/audio/vo_N.mp3 + vo_meta.json（含逐词时码）
python scripts/timeline.py       # → film/timeline.json + final/subtitles.srt + vo_sample.mp3
python scripts/audio.py          # → bed/voice/premix/mix.wav（两遍 loudnorm → -15 LUFS）
node scripts/film_shot.js still _chk/s1.png 1.6 1080 1920      # 先用静帧核对版式（?t= 调试）
node scripts/film_shot.js seq frames/seq 0 889 95 1080 1920    # 约 0.19 s/帧，889 帧 ≈ 3 min
bash scripts/encode.sh frames/seq assets/audio/mix.wav final/<slug>_1080x1920.mp4
python scripts/make_sheet.py final/<slug>_1080x1920.mp4 final/storyboard.jpg
ffmpeg -hide_banner -nostats -i final/<slug>_1080x1920.mp4 -map 0:a:0 -af ebur128=peak=true -f null - 2>&1 | tail -12
```

`film_shot.js` 用法：
```bash
FILM_URL="http://127.0.0.1:8899/<proj>/film/film.html" node film_shot.js still out.png <t> [w h]
FILM_URL="http://127.0.0.1:8899/<proj>/film/film.html" node film_shot.js seq frames/seq 0 889 [quality=95] [w=1080] [h=1920]
```
它轮询 `window.__ready`（上限 240 s），并打印页面 console error / exception；页面在 `boot()` 失败时设 `window.__error` 且 `document.title='ERROR'`。

## 核心设计（决定成败的 6 件事）

1. **单页确定性渲染器** `film/film.html`：一个纯函数 `renderAt(t, frame)`——给定绝对时间 `t` 直接算出相机、灯光、模型显隐/摆位、DOM 动效（`data-in` 绝对时码）、字幕、闪白、颗粒；不用 CSS transition / setTimeout，所以第 `i` 帧 = `renderAt(i/30)`，逐帧截图完全可重放。细节见 `references/film-renderer.md`。
2. **时间轴单一事实来源** `film/timeline.json`：`{fps,total,frames,cuts[7],shots[6],lines[{i,text,rows,file,clipStart,clipEnd,vs,ve,words}]}`。`cuts` 由每句语音结束 + 0.18 s 生成，`total = 末句结束 + 1.55 s` 尾帧 hold。`film.html`、`audio.py` 全读这一个文件，改口播只重算它。
3. **字幕 = 口播逐词时码 + 人工亮词**：`tts.py` 用 edge-tts `WordBoundary` 拿词级偏移；`timeline.py` 把 `rows`（每行若干 `[文本, 是否高亮]`）与 `PLAIN` 文本分开维护，字幕渲染读 `rows`，亮词用橙色 `#FF8A33`。每行宽 ≤ 1080 − 2×24 px padding，放不下就调小该行字号或重断行。
4. **配乐 = 程序化合成 + 切点锚定**：`audio.py` 用 numpy 合成 112 BPM bed（pad 和弦随切镜换、四拍底鼓从每个 cut 起算、bass 8 分、offbeat hat、2/4 拍 clap、S4 起 16 分琶音、切镜 whoosh + impact、每镜专属 SFX），人声能量驱动的 ducking（约 −8 dB，30 ms 起 / 120 ms 释放），最后按「人声期间 bed RMS = 0.44 × 人声 RMS」自动定标 → tanh 软限幅 → 两遍 `loudnorm I=-15:TP=-1:LRA=7:linear=true`。细节见 `references/audio-pipeline.md`。
5. **稳的版式套路**：顶部 90–140 px 小 kicker（`① 内燃机 · V6 TURBO`），中上部超大数字/标题（176–300 px，对比数字用灰旧值 → 橙色新值 + 划线/箭头），中部主视觉（3D 模型或玻璃卡片），底部 218 px 字幕安全区，最底 52 px 小脚注。橙色 `#FF7A1A/#FF8A33` 为强调色，蓝色 `#2E9BFF/#7AD6FF` 只给与「电」有关的元素，灰 `#9C9CA9` 给被淘汰/次要信息。
6. **口播写法**：每句 12–22 字一个信息点，句尾落到数字或对比；全片 6 句 ≈ 26 s 语音；片尾句 = 一句反常识金句 + 一句提问。多音字/专名用 `SAY` 同音替换表只改朗读文本（如「重当」→「虫当」），字幕与时间轴仍显示原字。

## 关键坑速查

| 症状 | 原因 / 修法 |
|---|---|
| 页面 4 分钟不 ready，log 见 `utils/BufferGeometryUtils.js 404` | 复制 `film/utils/BufferGeometryUtils.js`；GLTFLoader 依赖它 |
| 自建模型上的贴花小字发糊 | 材质 `map/normalMap/roughnessMap/metalnessMap/emissiveMap/aoMap` 全部设 `anisotropy = renderer.capabilities.getMaxAnisotropy()` |
| 只有一镜有车，其余镜的模型被洗灰 | `scene.fog` 只在该镜设为 `FOG_MCL`，其它镜置 `null` |
| 画面上方被字幕/标题挡住 | `setViewOffset(W,H,0,-shift,W,H)`，正 `shift` 把画面上推；用 `?shift=` 调试 |
| 封面/成片背景出现一条水平硬边 | 透明 WebGL canvas 的地面远边（雾色）和 CSS 背景色不一致；用近景构图让主体遮住地平线，或让 CSS 底色接近雾色 |
| 改了某句语音后，后面所有动效对不上 | 该句时长变了 → 重跑 `timeline.py` 生成新 `cuts`；所有 `data-in` 与 SFX 时码要按新时间轴核对（脚本按 `CUTS` 锚定的部分会自动跟随） |
| 多音字读错 | `tts.py` 的 `SAY` 表做同音替换，不要改字幕文字；`ONLY=L6 python scripts/tts.py` 只重生该句 |
| 数字滚动起点突兀 | 不要从 0 滚到目标值；从前一档真实值滚到新值（如 180→300、400→420） |
| 小红书点「发布」没反应 | `xhs-publish-btn` host 中心点不动；红色按钮在 host 内部偏右，按截图实测坐标点（详见 `references/publish.md`） |
| 大 GLB/MP4 上传后台一直「处理中」 | 40 MB 级文件上传约 35–60 s，轮询上限给 240 s；不要中途重复上传 |

## 参考索引

- `references/step-details.md` —— 7 步逐项操作手册、交付物清单、每步验收与常见返工点。
- `references/film-renderer.md` —— `film.html` 架构、相机/灯光/模型归一化/动效引擎/字幕/调试参数。
- `references/audio-pipeline.md` —— TTS→时间轴→合成配乐→ducking→loudnorm 全链路与参数。
- `references/publish.md` —— 封面、文案模板、小红书/微博发布流程与实测坐标（配合 `weibo-publisher`、`xhs-trend-publisher`、`web-access` skill 与 `~/.web-access/site-patterns/`）。
- `assets/templates/` —— `tts.py`、`timeline.py`、`audio.py`（工作示例，替换内容即可）、`film_skeleton.html`（最小可跑的双镜渲染页骨架，改它起新片最快）。
