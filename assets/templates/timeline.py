# -*- coding: utf-8 -*-
# TEMPLATE (from short-video-7step): copy to <proj>/scripts/timeline.py and replace ROWS / PLAIN with this episode's subtitles.
# Tune LEAD / GAP / CUT_LEAD / TAIL only if the episode needs a different pacing.
"""Step 5 · Lock timeline (film/timeline.json), subtitles (final/subtitles.srt) and dry VO sample."""
import json, os, subprocess, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUD = os.path.join(ROOT, "assets", "audio")
FINAL = os.path.join(ROOT, "final")
FILM = os.path.join(ROOT, "film")
os.makedirs(FINAL, exist_ok=True); os.makedirs(FILM, exist_ok=True)

meta = json.load(open(os.path.join(AUD, "vo_meta.json"), encoding="utf-8"))

FPS = 30
LEAD = 0.30       # silence before first word
GAP = 0.36        # prev speech end -> next speech start
CUT_LEAD = 0.18   # cut happens this long after prev speech end
TAIL = 1.55       # hold after last word
SUB_PRE = 0.06
SUB_POST = 0.18

# subtitle rows (max 2 rows). hl = highlighted keyword pieces
ROWS = [
    [[("2027 F1 动力单元，拆开看，", False)],
     [("核心就", False), ("三样东西", True), ("。", False)]],
    [[("1.6 升 V6 涡轮内燃机，", False)],
     [("400 涨到 ", False), ("420 千瓦", True), ("，油电 ", False), ("58 比 42", True), ("。", False)]],
    [[("电机 MGU-K 最大 ", False), ("300 千瓦", True), ("，", False)],
     [("超车模式 ", False), ("350 千瓦", True), ("。", False)]],
    [[("电池可用电量 4 到 ", False), ("4.5 兆焦", True), ("，", False)],
     [("最大回收功率 ", False), ("375 千瓦", True), ("，", False), ("收得比放得还猛", True), ("。", False)]],
    [[("2028 年，内燃机再涨到 ", False), ("450 千瓦", True), ("，", False)],
     [("油电 ", False), ("60 比 40", True), ("。", False)]],
    [[("电不再抢戏，内燃机", False), ("重当主角", True), ("——", False)],
     [("2027，", False), ("你给几分", True), ("？", False)]],
]
PLAIN = [
    "2027 F1 动力单元，拆开看，核心就三样东西。",
    "1.6 升 V6 涡轮内燃机，400 涨到 420 千瓦，油电 58 比 42。",
    "电机 MGU-K 最大 300 千瓦，超车模式 350 千瓦。",
    "电池可用电量 4 到 4.5 兆焦，最大回收功率 375 千瓦，收得比放得还猛。",
    "2028 年，内燃机再涨到 450 千瓦，油电 60 比 40。",
    "电不再抢戏，内燃机重当主角——2027，你给几分？",
]

lines = []
prev_end = None
for k, m in enumerate(meta["lines"]):
    sa, sb = m["speech"]
    sdur = sb - sa
    vs = LEAD if k == 0 else prev_end + GAP
    ve = vs + sdur
    prev_end = ve
    wabs = [{"w": w["w"], "t": round(vs + (w["t"] - sa), 3), "d": w["d"]} for w in m.get("words", [])]
    lines.append({
        "i": k, "text": PLAIN[k], "rows": [[[t, h] for t, h in row] for row in ROWS[k]],
        "file": m["file"], "clipStart": sa, "clipEnd": sb,
        "vs": round(vs, 3), "ve": round(ve, 3), "words": wabs,
    })

cuts = [0.0]
for k in range(len(lines) - 1):
    cuts.append(round(lines[k]["ve"] + CUT_LEAD, 3))
total = round(lines[-1]["ve"] + TAIL, 3)
cuts.append(total)
shots = [{"s": cuts[i], "e": cuts[i + 1], "dur": round(cuts[i + 1] - cuts[i], 3)} for i in range(6)]

tl = {"fps": FPS, "total": total, "frames": int(round(total * FPS)), "cuts": cuts, "shots": shots, "lines": lines,
      "voiceStart": lines[0]["vs"], "voice": meta["voice"], "rate": meta["rate"]}
json.dump(tl, open(os.path.join(FILM, "timeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def ts(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

srt = []
for i, l in enumerate(lines):
    srt.append(f"{i+1}\n{ts(max(0, l['vs'] - SUB_PRE))} --> {ts(l['ve'] + SUB_POST)}\n{l['text']}\n")
open(os.path.join(FINAL, "subtitles.srt"), "w", encoding="utf-8-sig").write("\n".join(srt))

# ---- assemble dry VO sample (48k stereo) ----
SR = 48000
N = int(np.ceil(total * SR))
buf = np.zeros((N, 2), dtype=np.float32)
for l in lines:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(AUD, l["file"]),
                          "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()
    # start the clip so that speech onset (clipStart) lands exactly on l["vs"]
    i0 = int(round((l["vs"] - l["clipStart"]) * SR))
    if i0 < 0: x = x[-i0:]; i0 = 0
    n = min(len(x), N - i0)
    if n > 0: buf[i0:i0 + n] += x[:n]
peak = float(np.abs(buf).max())
if peak > 0.98: buf *= 0.98 / peak
wav = os.path.join(AUD, "vo_sample.wav")
with wave.open(wav, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(buf, -1, 1) * 32767).astype("<i2").tobytes())
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-c:a", "libmp3lame", "-b:a", "192k",
                os.path.join(AUD, "vo_sample.mp3")], check=True)
# loudness report
r = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav, "-af", "loudnorm=print_format=summary", "-f", "null", "-"],
                   capture_output=True, text=True)
for ln in r.stderr.splitlines():
    if "Input Integrated" in ln or "Input True Peak" in ln: print(ln.strip())

print("total %.2fs  frames %d" % (total, tl["frames"]))
print("cuts", cuts)
for l in lines:
    print("L%d  voice %.2f-%.2f  %s" % (l["i"] + 1, l["vs"], l["ve"], l["text"]))
for s, sh in zip(["S1", "S2", "S3", "S4", "S5", "S6"], shots):
    print(s, "%.2f-%.2f  (%.2fs)" % (sh["s"], sh["e"], sh["dur"]))
