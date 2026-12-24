# 7 步操作手册（step-details）

> 每一步输出后先给用户看、拿到确认再继续；完成即往 `<proj>/HANDOFF.md` 追加一节（产物、复现命令、踩坑、与上游文档差异）。

## 第 1 步 · 选题、脚本方案、事实核对清单

**目标**：把「一个知识点」变成可拍、可核对、用户点头的方案。

1. **问清/默认参数**（一次性列给用户确认，不要反复追问）：
   - 画幅与时长：9:16、1080×1920、30 fps、≤30 s；配音：`zh-CN-YunjianNeural`（云健，偏硬朗解说）；风格：深色暖橙 + 3D 产品级渲染；片尾：一句提问引导评论。
   - 若用户说「按上期来」，直接沿用这些默认值并写进 HANDOFF。
2. **事实表**：检索一手来源（官网文章、规则 PDF、官方新闻稿、WMSC 公告），产出「年份 × 指标」表 + 每条口径的来源 + **红线改写**（例：「不说 MGU-K 常驻 300 kW，改说最大 300 kW、超车模式 350 kW」；「不说储能 4.5 MJ，改说可用电量 4→4.5 MJ」）。规则里带的未来年份变化一并列出，供第 5 步「进阶镜」使用。
3. **6 句口播初稿**：S1 钩子（主题 + 拆成 N 件）、S2–S4 一件一句（旧值→新值 + 一个比例/对比）、S5 下一阶段或三件同台、S6 金句 + 提问。每句 12–22 字；只保留能画成画面的数字。
4. **镜型规划**：每句对应一镜、主视觉是什么（哪一个 3D 模型 / 哪一个数据卡）、关键动效（数字滚动、比例条、划线、弹入徽章）。写进 `storyboard/storyboard.md` §4 及 HANDOFF。
5. **素材清单**：需要现做的 3D 模型（每个给英文 NAME 与参考图要求）、可复用的已有模型（赛车等）、字体。
6. **交付给用户**：方案摘要（时长/画幅/音色/6 句/镜型/模型清单）+ 请用户确认或改。**确认后才做参考图和 3D**。

**常见返工**：口播数据口径不对（回到事实表）；某句太长（删修饰词，不删数字）；用户想换结尾问句（只改 L6，下游只重跑第 5–6 步）。

## 第 2 步 · 找高清参考图并选图

1. 每个待做模型搜 5–10 张候选（Bing 图片搜索走脚本 `research/img_search.py`，保存原图 + `meta.json` 记录来源页）。分辨率下限：短边 ≥ 1000 px，目标 2000 px 级。
2. 选图规则（用户明确要求时以用户为准）：
   - 优先**同系列上一代/新一代产品**的官方或媒体棚拍渲染（找不到本期就用上一期，外形差异小）。
   - **不得用其它赛事/其它品牌竞品的产品图**。
   - 通用件（电池、电机类）可用无品牌 3D 渲染，但要在脚注注明「示意」。
   - 图里带横幅/水印/多个主体时裁切到单一主体，保留产品完整轮廓。
3. 产出候选拼图 `refs/_candidates.jpg` + 每个模型的「主选 + 备选」，让用户点选。确认后把最终图存为 `refs/<key>_ref.jpg`。
4. **交付**：参考图墙 + 每个模型的选图理由与风险（如「正面视角，背面需要模型自行补全」）。

## 第 3 步 · 图生 3D + 几何验收

使用 `image-to-3d-model-finish` skill（先 `Skill` 加载，按其流程走）。要点：

1. **凭证**：`ToolSearch(["connect_cloud_service"])` → `DeferExecuteTool` 无参调用拿 `clientTempToken`（约 16–30 分钟有效）。`authenticated:false` 属登录态问题：让用户重登/重开客户端，**不要伪造模型或用占位方块交差**。
2. **目录准备**：`models/<key>/_work/` 放 skill 提供的 `gen_iter.py`、`glbio.py`、`uvmap.py`、`atlas_painter.py` 等；`models/<key>/` 放参考图与 `lib/ utils/ render_dbg.html`（从已有项目复制）。
3. **一次跑完**（每次 30 积分、约 3–4 分钟、并发 ≤2）：
   ```bash
   cd models/<key>/_work
   python gen_iter.py <TOKEN> "<abs ref.jpg>" Normal 3.1 "$PWD/iter1" <NAME>
   ```
   看输出 JSON 的 `glb_bytes / glb_valid`（应为 true 且 >1 MB），同时落 `<NAME>_preview.png`。
4. **几何验收**：在 `models/<key>/` 起 `python -m http.server 8848`（后台任务），用 `_work/shot.js` 拍正交五视图 + 3/4 透视（参考参数：`w=900&h=900`，正交 span 1.15，`az=35|145|215&el=18&d=8`）。判定：无炸开、无缺件、比例正常、朝向正确（前脸/铭牌面在 +Z 或约定方向）。不合格换备选图重生成，**最多一次**。
5. **交付**：各模型五视图 + preview 拼图 + 验收结论（点数/面数/大小），等用户确认进第 4 步。

**坑**：凭证过期先保存 HANDOFF 再重试；大文件（40 MB+）GLB 载入无头页需要几秒，别当卡死；`render_dbg.html` 需要在 HTTP 下打开。

## 第 4 步 · 贴花精修 + 回归验证

继续按 `image-to-3d-model-finish` 的 Phase 3–4：

1. `python glbio.py --extract` 抽原贴图（只读，确认 root 与输出目录）；`python uvmap.py` 光栅化 UV 图。
2. 写项目专属 `decals.py`：先清理层（盖掉原模型铭牌乱码/虚构文字，涂成与机身同色的干净底），再贴本期铭牌（型号 / 功率 / 年份 / 关键词），全部**压平几何法线**或贴平面。规范：像素密度 PU≈4500 px/单位、SS=2、小字 cap ≥ 2.2 mm、字体 arialbd/ariblk；颜色取样自机身。
3. `python atlas_painter.py decals.py` → 无头多视角回归矩阵（正面/左右/背/3/4）逐张看；日志不得出现 `EMPTY MASK` / `missing class evidence` / `no clean rubber pixels`。
4. 更新 `viewer.html`（双击需本地服务）、生成 `preview.png`（3/4 主视角），把最终 `<NAME>.glb` 放到 `models/<key>/<NAME>.glb`，删除/归档中间 `_work` 大文件。
5. 贴花元素必须和第 1 步事实表一致，且为「示意级工业模型」——可在脚注声明「自建 3D 模型渲染（示意）」。

**坑**：
- 光栅涂绘必须 16 px 膨胀，否则 mip 采样在 UV 岛缝漏色出「鬼影」。
- 压平几何法线时，选面要包含所有「含窗内顶点」的三角；z 上限别卡太低（浮雕最高点之上）。
- 局部平面反投影（`_uvpatch.py ../X.glb ../X_work.glb`）适合铭牌面是凸台/平面时直接改 UV 贴图；曲面标签用曲面投影。
- 判断图是否真的更新看 md5/尺寸，不要只靠视觉（同尺寸略改动肉眼难辨）。

**交付**：每个模型 `{"<NAME>.glb", "viewer.html", "preview.png"}` + 回归矩阵图。

## 第 5 步 · 分镜 / 字幕 / 配音小样

1. **口播定稿** → 复制 `assets/templates/tts.py` 为 `scripts/tts.py`，填 `LINES`；发音特殊字填 `SAY`（如 `{"L6": [("重当", "虫当")]}`，`BACK` 回填原字）。跑 `python scripts/tts.py`，得到 `vo_N.mp3` + `vo_meta.json`（每句 `dur / speech=[起,止] / words[{t,d,w}]`）。语速基准 `+18%`，问句/长句可单独 `+10%`。
2. **时间轴与字幕** → 复制 `assets/templates/timeline.py` 为 `scripts/timeline.py`，填 `ROWS`（每行若干 `[文本, 高亮]`）与 `PLAIN`。常数：`LEAD=0.30 / GAP=0.36 / CUT_LEAD=0.18 / TAIL=1.55`。产物：`film/timeline.json`、`final/subtitles.srt`、`assets/audio/vo_sample.mp3`。打印每句 `vs–ve`、每镜 `s–e`、`cuts`、`frames`。
3. **字幕宽度自检**：按最宽一行估算 `字数 × 字号 + 48 px padding + 2×24`，超 1080 就换行/降字号（常见做法：该行单独 `font-size:46px; padding:8px 22px 10px`）。每行尽量一个语义块，亮词只标 1–3 个关键数字/短语。
4. **分镜图** `storyboard/storyboard.html`（需 HTTP）→ 截 `storyboard.jpg`（6 镜总览）+ 写 `storyboard.md`：逐镜版式、每镜关键动效时码、事实核对表、可调项（语速/问法/镜型/是否保留某词）。
5. **交付**：`vo_sample.mp3` + `storyboard.jpg` + `storyboard.md` + `timeline.json` + `subtitles.srt`，并列出可调项让用户确认。

**修正循环**：只改某句读音 → `ONLY=L6 python scripts/tts.py` → `timeline.py`（其余句沿用 `vo_meta.json`）。改文案/断句 → 改 `ROWS/PLAIN/LINES` 后 `tts.py`（必要时全量）→ `timeline.py`。注意：句长变化会顺延其后所有镜与总时长（`frames = round(total*30)`），**第 6 步必须整片重渲**；若要控制时长，先看 `tts.py` 打印的 total，目标 ≤ 30 s 留 0.3 s 余量。

## 第 6 步 · 逐帧渲染 + 配乐 + 合成成片

1. **写 `film/film.html`**（或以 `assets/templates/film_skeleton.html` 起）：确定性单页渲染器，`fetch('./timeline.json')`，加载本片 GLB，6 个 `<section class="shot" data-s="0..5">` + `#subs` + `#ui`。架构与代码模式见 `references/film-renderer.md`。
2. **静帧调试**（每镜 1–2 帧，先快后全）：
   ```bash
   FILM_URL="http://127.0.0.1:8899/<proj>/film/film.html" node scripts/film_shot.js still _chk/s1.png 1.6 1080 1920
   ```
   页面支持 `?t=` 静止时间、`?only=mcl,engine` 只载部分模型加快调试。逐张目视检查：文字不换行/不压模型/不超安全区、数字滚动落点正确、模型摆位与灯光到位、字幕亮词正确、切镜前后帧干净。
3. **音频**：复制 `assets/templates/audio.py` 为 `scripts/audio.py`，把所有 cue 时码对照 `timeline.json` 与 `film.html` 的动效时码重排（bed 和弦表按 cut 划分、每镜 SFX 对应 DOM 动效时刻）。跑 `python scripts/audio.py`，核对输出：`premix peak`、`g_bed≈0.44`、`MIX final: -15.x LUFS | TP -1.0 | LRA 2–4`。频谱/波形抽图看一眼（可选）。
4. **逐帧渲染**（保持本地服务运行）：
   ```bash
   node scripts/film_shot.js seq frames/seq 0 <frames> 95 1080 1920 > frames/render_log.txt 2>&1
   ```
   约 0.19 s/帧；结束检查 `SEQ DONE`、帧数 = `timeline.frames`、log 无 `[console.error]/[exception]/FAIL`。
5. **合成**：`bash scripts/encode.sh frames/seq assets/audio/mix.wav final/<slug>_1080x1920.mp4`（或直接 cp 本 skill 的 `scripts/encode.sh`）。校验：
   ```bash
   ffprobe -v error -show_entries format=duration,size,bit_rate -show_entries stream=codec_name,width,height,r_frame_rate,pix_fmt,sample_rate,channels -of default=nw=1 final/<slug>_1080x1920.mp4
   ffmpeg -hide_banner -nostats -i final/<slug>_1080x1920.mp4 -map 0:a:0 -af ebur128=peak=true -f null - 2>&1 | tail -12
   ```
   目标：时长 ≤30 s、1080×1920、30 fps、H.264 High、约 10 Mbps、AAC 48 kHz 立体声、-15 LUFS ±1、TP ≤ -1 dBTP。
6. **回归抽帧**：`python scripts/make_sheet.py final/<slug>_1080x1920.mp4 final/storyboard.jpg`（4×6=24 帧带时码）。逐镜与切点目视；对可疑处按帧号单抽（`ffmpeg -vf "select=eq(n\,N)"`）。
7. **交付审片**：成片 MP4 + 回归图 + 封面 + `subtitles.srt`。附审核要点（节奏/音效/密度/尾帧 CTA）。
8. **按反馈迭代**（定位到镜/句后再动手）：
   - 只改文字/版式、时长不变 → 改 `film.html` → 重渲受影响帧段（`film_shot.js seq frames/seq <start> <end>`，帧号 = 秒 × 30）→ `encode.sh`。
   - 改口播/读音 → 见第 5 步修正循环 → 全量重渲 → encode → 重出回归图 → 更新文案（`final/publish_copy.md`）与 `HANDOFF.md`。

**常见画面问题**：见 SKILL.md「关键坑速查」与 `references/film-renderer.md`。

## 第 7 步 · 封面 + 文案 + 发布

1. **封面**（两版，均从 `film.html` 的舞台/灯光复制改出独立 HTML）：
   - 9:16 `final/cover.png`（1080×1920）：大标题 2 行 + 3 枚数据胶囊 + 主体 3D 近景。
   - 3:4 `final/cover_xhs.png`（1080×1440，小红书自定义封面用）：标题 + 数据胶囊在上半部，主体靠下，别遮字；PIL 轻微对比/饱和 + UnsharpMask。
   - 拍图：`FILM_URL=... node scripts/film_shot.js still final/cover.png 1 1080 1920`（3:4 则 `1080 1440`，页面 W/H 需按比例设好）。
2. **文案** `final/publish_copy.md`：
   - 小红书标题 ≤20 字（含年份 + 主题 + 悬念），正文 ~200 字（首行结论，①②③ 每件一个数字对比，末尾重复提问句 + 画面示意说明），6 个左右**真实话题**（含用户指定 TAG）。
   - 微博 280 字以内/一段，`#话题#` 4 个左右，含「画面：…渲染示意」。
   - 所有数字过一遍事实表。
3. **发布**：调用 `xhs-trend-publisher`（小红书视频笔记）与 `weibo-publisher`（微博视频）+ `web-access`（CDP `localhost:3456`）。操作步骤、坐标经验、声明选项、验证方式见 `references/publish.md`。发布前先和用户确认标题/正文/话题/封面。
4. **验收**：小红书看 `/publish/success` 与「笔记管理」最新一条（时长/审核中）；微博看 toast「发布成功」→ 刷新个人主页看到新帖（时长/海报图）。把成片链接回给用户。
5. **沉淀**：把平台新踩的坑追加到 `~/.web-access/site-patterns/<domain>.md` 与对应 skill 的 `references/`；更新 `HANDOFF.md`（§发布交付）与 `.workbuddy/memory/YYYY-MM-DD.md`；清临时图、停本地服务。

## 全片 QA 清单（第 6/7 步交付前过一遍）

- [ ] 所有画面数字/文字 = 事实表口径 = 字幕 = 口播 = 成片文案
- [ ] 字幕每行单行、不超安全区、亮词为关键数字；`subtitles.srt` 与 `timeline.json` 一致
- [ ] 每个滚动数字从前一档真实值开始，落定时刻与旁白读该数字对齐（`words` 时码 ±0.15 s）
- [ ] 切点前 0.1 s 无残留元素，切点后 0.2 s 主视觉已入场；尾帧 hold ≥ 1 s 且字幕已退场
- [ ] 音轨 -15 LUFS ±1、TP ≤ -1 dBTP；人声清晰压得住 bed；片尾 1 s 淡出
- [ ] 文件名/路径符合约定；`HANDOFF.md` 有本步交付节与复现命令；临时文件已清、服务已停
