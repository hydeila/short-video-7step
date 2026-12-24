# 音频全链路（audio-pipeline）

口播 → 逐词时码 → 时间轴 → 程序化配乐/音效 → ducking → 两遍 loudnorm。模板见 `assets/templates/{tts.py,timeline.py,audio.py}`（`audio.py` 是完整工作示例，改 cue 表即可复用）。

## 1. tts.py（第 5 步，再在修订时单句重跑）

- 引擎：`edge_tts.Communicate(text, voice="zh-CN-YunjianNeural", rate="+18%", pitch="-2Hz", boundary="WordBoundary")`。问句/长句可单独降速（如 L6 用 `+10%`）。逐句一个 `vo_N.mp3`。
- 读 `stream()` 时同时收 `audio` 字节写 mp3 与 `WordBoundary`（`offset/duration` 单位 100ns → `/1e7` 得秒；`text` 是词）。词边界时间相对该句音频起点。
- **语音区间检测**：`ffmpeg -i vo_N.mp3 -ac 1 -ar 24000 -f f32le -` → numpy 取绝对幅度、20 ms（480 样本）窗最大，阈值 `0.012`，首个/末个超阈值窗 → `speech=[sa, sb]`（sb 加 0.02 s 余量）。`dur` 用 `ffprobe`。
- 写 `assets/audio/vo_meta.json`：`{voice, rate, pitch, lines:[{id, idx, text, file, rate, dur, speech, words:[{t,d,w}]}], total}`。`text` 始终保存原字（用于字幕）。
- **多音字/专名**：`SAY = {"L6": [("重当", "虫当")]}` 只改送去 TTS 的文本；收到词边界后用 `BACK = {"虫": "重"}` 还原，字幕/时间轴不出现同音字。多音字如「重、长、行、调、量、差、为、着、率」遇到读错就加一条。
- **只重生成某句**：`ONLY=L6 python scripts/tts.py` 时其余行直接沿用旧 `vo_meta.json` 条目与旧 mp3，只重算 total。

## 2. timeline.py（时间轴 = 唯一事实来源）

- 常数：`FPS=30, LEAD=0.30, GAP=0.36, CUT_LEAD=0.18, TAIL=1.55`（字幕 `SUB_PRE=0.06, SUB_POST=0.18` 仅 SRT 用）。
- 每句：`vs = LEAD`（首句）或 `prev_end + GAP`；`ve = vs + (sb - sa)`；词绝对时码 `t_abs = vs + (w.t - sa)`。注意：**口播间隔 0.36 s 在 30 s 里塞得下 6 句的关键**；每句语音 3.5–5.2 s 最佳。
- 每镜切点：`cuts[0]=0`；`cuts[k+1] = lines[k].ve + CUT_LEAD`；`total = lines[-1].ve + TAIL`；`frames = round(total*30)`。便于对齐的常见结果：`total≈29.5–29.7, cuts≈[0,3.9,9.1,13.4,19.3,23.7,29.6]`。
- 输出：
  - `film/timeline.json`：`{fps,total,frames,cuts,shots:[{s,e,dur}],lines:[{i,text,rows,file,clipStart,clipEnd,vs,ve,words}],voiceStart,voice,rate}`。
  - `final/subtitles.srt`：`[vs-SUB_PRE, ve+SUB_POST]`，UTF-8 BOM。
  - `assets/audio/vo_sample.{wav,mp3}`：干声按 `vs - clipStart` 精确落位拼成 48 kHz 立体声，压到 ≤0.98 peak 过一遍（用于第 5 步给用户听节奏）。
- 打印 `total / frames / cuts / 每句 vs–ve / 每镜 s–e`，作为第 6 步写 `data-in` 和 cue 的对照表。
- `ROWS` 结构：`ROWS[k] = [[[文本, 高亮], …], …]`，通常 2 行；高亮只标数字/对比短语；`PLAIN[k]` 为整句纯文本（SRT 用）。

## 3. audio.py（第 6 步：合成 bed + 组装人声 + ducking + loudnorm）

`SR=48000, N=int(round(TOTAL*SR)), TARGET_I=-15.0, TARGET_TP=-1.0`，`rng = np.random.default_rng(<固定种子>)` 保证可复现。全部 numpy float64 立体声，`place(buf, sig, t0, gain, pan)` 用等功率声像。

### 3.1 乐器/音效配方（见模板实现）

| 函数 | 角色 | 要点 |
|---|---|---|
| `kick(strength)` | 四拍底鼓 | 正弦扫频 44+100·e^(−34t) + 高通噪声 click，0.26 s |
| `hat(dur, bright)` | hi-hat | 6.5–14 kHz 噪声，指数衰减 |
| `clap()` | 拍手 | 3 连击（0/11/23 ms）+ 低中频噪声体 |
| `bass_note(f, dur)` | 贝斯 8 分 | 正弦 + 带限锯齿（40–220 Hz） |
| `pad_chord(freqs, dur, attack, release)` | 铺底和弦 | 每音 ±0.35% 失谐双正弦 + 二次谐波，带通 90–2600，0.33 Hz 颤音 |
| `pluck(f, dur)` | 16 分琶音 | 方波/正弦混合 + 带通 200–3200 + 快衰减 |
| `whoosh(dur, hi)` | 转场 / 扫过 | 带通噪声，包络 `(t/dur)^2.4`（渐强收尾） |
| `impact(big)` | 切镜落地 | 低频扫频正弦 + 低通噪声；`big=True` 用于全片最大切点（S6 开场） |
| `riser(dur)` | 蓄势上升 | 150→720 Hz 指数扫频 + 噪声，`(t/dur)^2` 包络 |
| `engine(dur, f0, f1, power, lp, noise_amt)` | 引擎启动/低吼 | 多谐波 + 7.3/23 Hz FM 抖动 + 带限锯齿；S1 冷启、S2 点火、S6 收束低吼（62→50 Hz 长衰减） |
| `tick(f, dur, decay, bright)` | 数字滚动 tick | 高频短正弦 + 噪声 click；滚动的每个数字落点放一个，频率逐个升高 |
| `ka(f)` | 金属「咔」（chip/模型弹入） | 基频 + 2.31f + 3.72f 三衰减 + 噪声 click；三个一组频率 470/590/740 或 420/560/720 渐升 |
| `pop(f0)` | 弹入点缀 | 60→f0 快速上扫正弦 + click |
| `ding(f, dur, decay)` | 落定/提示铃 | 基频 + 2.005f + 2.76f + 4.07f 分音，长衰减；常用 880(D5)、987.77(B5)、1174.66(D6)、1318.5(E6)、1479.98(F#6)、1567.98(G6)（D 大调五声/大调，和结尾和弦一致） |
| `hiss(dur)` | 泄压/气流（涡轮 blow-off） | 2.4–9.5 kHz 噪声，快起指数落 |
| `motor_whine(dur, f0, f1, curve, am)` | 电机升频啸叫 | 指数/幂次扫频 + 谐波 + 38 Hz 幅调 + 少量高频噪声 |
| `current_buzz(dur)` | 电流嗡鸣 | 100 Hz 锯齿 + 高频噪声 + 24 Hz 颤 |
| `charge_hum(dur, f0, f1, curve)` | 充电/蓄能上扫 | 低频扫频正弦和声 + 尾部噪声 |
| `shimmer(dur)` | 高频闪光 | 5.2–12.5 kHz 噪声，`sin(πu)^1.6` 包络 |

### 3.2 bed 编曲（112 BPM，`BEAT = 60/112`）

- **和弦表 `PADS`** 按每个 cut 切段：`(t0, dur, bass_f, pad_freqs, gain, attack)`；走向例：Dm → Bb → F → C → Dm → Bb → C → Bb → C → **Dmaj 结束**（4 音大调铺底，给片尾金句正能量）。`pad_chord(pf)` 主铺 + 高八度轻铺（不同 pan）。
- **sub drone**：36.71 Hz + 73.42 Hz 全程低音量，19 s 后抬升 45%，末 1.2 s 收。
- **bass**：每个和弦段内 8 分音符根音，偶拍 1.0 / 奇拍 0.64 重音。
- **kicks**：`SEC=[CUTS[1], CUTS[5]]`（S2 起到 S5 结束），从 `a` 起每拍一个，4 拍重音型 `[1.0,0.84,0.93,0.86]`，每段到 `b-0.09` 停。
- **hats**：offbeat 8 分（`tb+BEAT/2`）从 S2；S3 起加 16 分 ghost（`tb+BEAT/4`、`tb+3BEAT/4`，轻，左右交替）。
- **claps**：S2 起每小节 2、4 拍（`k%2==1`）。
- **pluck arp**：S4–S5 的 16 分音符，音量从 S4 起 0.045→0.10 渐强，S5 0.085→0.13，pan 随 `sin(tt*0.9)` 摆动。
- **切镜 FX**：每个 `cut c`（1..4）前 0.52 s 放 `whoosh(0.52, 4600)`，cut 处 `impact(False)`；cut5（进 S6）whoosh + `impact(True)`。
- **尾淡**：最后 1.0 s `smoothstep` 淡出。

### 3.3 每镜 cue 表的写法（关键经验）

cue 时码全部直接来自 `timeline.json` 的 `cuts` 与各 `data-in` / `CUSTOM ramp` 时码，一条动效对应一个音效，宁少勿多：

- S1 钩子：开场 whoosh + 引擎冷启；三枚 chip 弹入 `ka`×3（2.78/3.06/3.32）+ 轻 tick，结尾 `riser(1.15)` 推向 S2。
- S2 引擎：点火 `engine`；划线 `tick`；泄压 `hiss` + `pop` + `ding` 落在新值弹入；比例条滚动 6 个 `tick`，落定 `ding+pop`。
- S3 电机：`motor_whine` 拉长随大数字滚动（9.10→10.8）；滚动 tick 9 个；数字落定 `pop+ding`；badge 弹入前 `pop+current_buzz`。
- S4 电池：`charge_hum` 长铺；回收数值滚动 tick + 落定 `ding`；金句点亮用双 `ding`（880+1318.5，同时）+ `pop` + `shimmer`。
- S5 三件同台：`riser` 1.18 s 预推 → cut `impact` → 三个模型弹入 `ka`×3；450 滚动 8 tick → `pop`+`ding(1174.66)`；比例 tick；年份 chip `pop+ding(1567.98)` + `shimmer` + `shimmer/current_buzz` 对蓝光、`riser` 收尾。
- S6 收束：`impact(True)` + 长 `engine` 低吼；主视觉入场配 4 个 `ding` 上行琶音（D5–F#5–A5–D6，2 s 长衰减，轻）；CTA 卡入场 `pop` + 两个 `ding` + `shimmer`。

### 3.4 人声轨、ducking、平衡、响度

- **人声落位**：每句读 `vo_N.mp3` → 48 kHz 立体声 float；按 `[clipStart-0.02, clipEnd+0.10]` 裁切 + 12 ms 淡入淡出；`i0 = (vs - (clipStart - a/SR)) * SR` 落点。
- **ducking**：`mono = |voice| 均值` → 30 ms Hann 卷积 → `/0.08` 截到 [0,1] → 释放平滑（`alpha = exp(-1/(0.12*SR))`，快起慢放）→ `gain = 1 - DUCK*env`，`DUCK = 0.42`。结果：说话时 bed 约 −8 dB，停顿时恢复。
- **自动平衡**：在说话掩码（env>0.55）上算 `v_rms, b_rms`，`g_bed = 0.44 * v_rms / b_rms`，让「人声期间 bed RMS = 人声 RMS × 0.44」；再 `bed_m = tanh(bed*g_bed/0.95)*0.95` 软限幅。`premix = voice + bed_m`，peak >0.99 时整体缩。
- 输出 `assets/audio/{bed,voice,premix,mix}.wav`（48 kHz stereo 16-bit）。
- **两遍 loudnorm**：
  1. 对 `premix.wav` 测 `loudnorm=I=-15:TP=-1:LRA=7:print_format=json`（解析 stderr 最后一个 JSON）。
  2. 带 `measured_*` 与 `linear=true` 做第二遍 → `mix.wav`。再测一遍打印 `MIX final: xx LUFS | TP x.xx | LRA x.xx`。
- 目标：`-15 ±1 LUFS`、`TP ≤ -1.0 dBTP`、`LRA 2–4`；`premix peak` 记录在日志便于对比（典型 `g_bed≈0.44`, `voice rms≈0.05–0.07`）。

### 3.5 质检

```bash
ffmpeg -hide_banner -nostats -i assets/audio/mix.wav -af ebur128=peak=true -f null - 2>&1 | tail -12
ffmpeg -hide_banner -nostats -i final/<slug>_1080x1920.mp4 -map 0:a:0 -af ebur128=peak=true -f null - 2>&1 | tail -12
```
- 可选用 PIL 画 waveform / spectrogram 粗看：每秒 RMS 应落在 −15…−24 dB 之间，尾帧有明显衰减，无长静音、无削波。
- 迭代：改了某句 → 只重跑 `audio.py`（它读新 timeline），然后再 encode；不要只重编码旧 mix。

### 3.6 复用到新片时改哪里

1. `tts.py`：`LINES`、`SAY/BACK`、`VOICE/RATE/PITCH`、每句语速特例。
2. `timeline.py`：`ROWS/PLAIN`、必要时调 `LEAD/GAP/CUT_LEAD/TAIL`。
3. `audio.py`：`PADS`（按新 `cuts` 重排和弦段，**最后一段用大调和弦**）、`SEC`、各镜 cue 块（照第 3.3 节一一对应新片的 `data-in`）、`ding` 音阶可沿用 D 大调；其它部分（乐器库、ducking、loudnorm）原样用。
4. 其它可选风格：换 `BPM=100` 更稳、或 `BPM=124` 更燃；切镜 impact 调 0.36–0.56。
