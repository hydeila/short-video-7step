# -*- coding: utf-8 -*-
# TEMPLATE (from short-video-7step): copy to <proj>/scripts/tts.py and replace LINES / SAY / ROWS-specific bits.
# If a line contains polyphonic characters read wrongly, add a homophone pair to SAY (text still shown as original).
"""Step 5 · Generate the 6 voice-over lines (zh-CN-YunjianNeural) with word boundaries."""
import asyncio, json, os, subprocess
import numpy as np
import edge_tts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "audio")
VOICE = "zh-CN-YunjianNeural"
RATE = os.environ.get("RATE", "+18%")
PITCH = os.environ.get("PITCH", "-2Hz")

# Refined VO script (fact-checked against HANDOFF §6 red lines)
LINES = [
    ("L1", "2027 F1 动力单元，拆开看，核心就三样东西。"),
    ("L2", "1.6 升 V6 涡轮内燃机，400 涨到 420 千瓦，油电 58 比 42。"),
    ("L3", "电机 MGU-K 最大 300 千瓦，超车模式 350 千瓦。"),
    ("L4", "电池可用电量 4 到 4.5 兆焦，最大回收功率 375 千瓦，收得比放得还猛。"),
    ("L5", "2028 年，内燃机再涨到 450 千瓦，油电 60 比 40。"),
    ("L6", "电不再抢戏，内燃机重当主角——2027，你给几分？"),
]

# 仅朗读用同音替换（字幕/时间轴仍用原字）：重当主角 = chóng dāng zhǔ jué，避免 TTS 读成 zhòng
SAY = {
    "L6": [("重当", "虫当")],
}
# 可选：ONLY=L6 只重生成指定行，其余沿用 vo_meta.json 已有结果
ONLY = [x.strip() for x in os.environ.get("ONLY", "").split(",") if x.strip()]
BACK = {"虫": "重"}

def dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(r.stdout.strip())

async def main():
    os.makedirs(OUT, exist_ok=True)
    total = 0.0
    meta = []
    old = {}
    mp_meta = os.path.join(OUT, "vo_meta.json")
    if ONLY and os.path.exists(mp_meta):
        for l in json.load(open(mp_meta, encoding="utf-8"))["lines"]:
            old[l["id"]] = l
    for i, (lid, text) in enumerate(LINES):
        if ONLY and lid not in ONLY and lid in old:
            meta.append(old[lid]); total += old[lid]["dur"]
            print(f"{lid} {old[lid]['dur']:5.2f}s (kept)  {text}")
            continue
        say = text
        for a, b in SAY.get(lid, []):
            say = say.replace(a, b)
        rate = "+10%" if lid == "L6" else RATE
        mp3 = os.path.join(OUT, f"vo_{i+1}.mp3")
        com = edge_tts.Communicate(say, VOICE, rate=rate, pitch=PITCH, boundary="WordBoundary")
        words = []
        with open(mp3, "wb") as f:
            async for chunk in com.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    w = chunk["text"]
                    for a, b in BACK.items():
                        w = w.replace(a, b)
                    words.append({"t": round(chunk["offset"] / 1e7, 3), "d": round(chunk["duration"] / 1e7, 3), "w": w})
        d = dur(mp3)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-ac", "1", "-ar", "24000", "-f", "f32le", "-"],
                             capture_output=True).stdout
        x = np.abs(np.frombuffer(raw, dtype=np.float32))
        win = 480
        e = np.array([x[j:j + win].max() if len(x[j:j + win]) else 0 for j in range(0, len(x), win)])
        idx = np.where(e > 0.012)[0]
        sa, sb = float(idx[0] * 0.02), float(idx[-1] * 0.02 + 0.02)
        total += d
        meta.append({"id": lid, "idx": i + 1, "text": text, "file": f"vo_{i+1}.mp3", "rate": rate, "dur": round(d, 3),
                     "speech": [round(sa, 2), round(sb, 2)], "words": words})
        print(f"{lid} {d:5.2f}s (speech {sb-sa:4.2f}s)  {text}")
    print(f"TOTAL voice {total:.2f}s  (rate {RATE})")
    json.dump({"voice": VOICE, "rate": RATE, "pitch": PITCH, "lines": meta, "total": round(total, 3)},
              open(os.path.join(OUT, "vo_meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

asyncio.run(main())
