#!/usr/bin/env python3
"""把旁白音频的真实停顿对齐到文案的每个朗读单元，产出字幕时间表。

用法:
  python align_captions.py --audio 正片.mp3 --copy 被讨厌的勇气_文案.txt \
      --out assets/captions_raw.json [--noise -38] [--title-han 6]

约定:
  - 文案第一行是书名，旁白会先朗读书名，这一段不生成底部字幕。
  - 第二行起为正文，每一行是一个完整朗读单元、也是一条字幕的原始句子。
  - 只用 FFmpeg 解码波形 + silencedetect 阈值做能量分段，绝不用语音识别文字当字幕。
  - 字幕文本逐字取自文案，脚本只计算时间。
"""
import argparse
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def probe_duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=noprint_wrappers=1:nokey=1", str(path)])
    return float(out.strip())


def decode(path, tmp, sr=16000):
    run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr),
         "-f", "f32le", str(tmp), "-y"])


def segments(tmp, sr, noise, win_ms=20):
    import numpy as np
    x = np.fromfile(str(tmp), dtype=np.float32)
    win = int(sr * win_ms / 1000)
    n = len(x) // win
    rms = np.sqrt(np.mean(x[:n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms + 1e-9)
    sil = db < noise
    segs, i = [], 0
    while i < n:
        j = i
        while j < n and sil[j] == sil[i]:
            j += 1
        segs.append([i * win_ms / 1000, j * win_ms / 1000, bool(sil[i])])
        i = j
    # 平滑：极短静音并入语音；极短语音并入静音
    changed = True
    while changed:
        changed = False
        for k, s in enumerate(segs):
            d = s[1] - s[0]
            if (s[2] and d < 0.12) or (not s[2] and d < 0.08):
                if k == 0 and len(segs) > 1:
                    segs[0][2] = segs[1][2]
                elif k == len(segs) - 1 and k > 0:
                    segs[k - 1][1] = segs[k][1]
                    segs.pop()
                elif 0 < k < len(segs) - 1:
                    segs[k - 1][1] = segs[k][1]
                    segs.pop(k)
                changed = True
                break
        m = []
        for s in segs:
            if m and m[-1][2] == s[2]:
                m[-1][1] = s[1]
            else:
                m.append(s[:])
        segs = m
    return segs


def align(speech, gaps, dur, weights):
    """动态规划：把语音段序列分给 K 个朗读单元，代价 = 语速偏差 + 边界停顿奖励。"""
    N, K = len(speech), len(weights)
    best = None
    for r in [3.4 + k * 0.1 for k in range(37)]:
        INF = 1e9
        dp = [[INF] * (N + 1) for _ in range(K + 1)]
        par = [[None] * (N + 1) for _ in range(K + 1)]
        dp[K][N] = 0
        for k in range(K - 1, -1, -1):
            for i in range(N - 1, -1, -1):
                s, bv, bj = 0.0, INF, None
                for j in range(i, N):
                    s += dur[j]
                    g = gaps[j] if j < N - 1 else 0.0
                    bpen = 6.0 * max(0, 0.75 - g) ** 2 - 1.0 * min(g, 1.2)
                    tgt = weights[k] / r
                    c = 12.0 * ((s - tgt) / tgt) ** 2 + bpen + dp[k + 1][j + 1]
                    if c < bv:
                        bv, bj = c, j
                dp[k][i], par[k][i] = bv, bj
        if best is None or dp[0][0] < best[0]:
            best = (dp[0][0], r, par)
    _, rate, par = best
    groups, i = [], 0
    for k in range(K):
        j = par[k][i]
        groups.append((speech[i][0], speech[j][1]))
        i = j + 1
    return groups, rate


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True, help="正文旁白 mp3")
    ap.add_argument("--copy", required=True, help="文案 txt（首行书名，之后每行为一句）")
    ap.add_argument("--out", required=True, help="输出 JSON 时间表")
    ap.add_argument("--noise", type=float, default=-38, help="静音阈值 dB，默认 -38")
    ap.add_argument("--title-han", type=int, default=6, help="书名朗读的等效汉字数")
    a = ap.parse_args()

    lines = [l.strip() for l in Path(a.copy).read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) >= 2, "文案至少需要书名行 + 一行正文"
    han = [a.title_han] + [len(re.findall(r"[\u4e00-\u9fff]", l)) for l in lines[1:]]

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "audio.f32"
        decode(Path(a.audio), tmp)
        segs = segments(tmp, 16000, a.noise)

    speech = [(x, y) for x, y, s in segs if not s]
    gaps = [speech[i + 1][0] - speech[i][1] for i in range(len(speech) - 1)]
    dur = [y - x for x, y in speech]
    assert len(speech) >= len(han), "语音段数量少于朗读单元，请降低 --noise 或检查音频"

    groups, rate = align(speech, gaps, dur, han)
    total = probe_duration(Path(a.audio))
    result = {
        "audio": str(a.audio),
        "copy": str(a.copy),
        "duration": round(total, 3),
        "rate_han_per_sec": round(rate, 2),
        "noise_db": a.noise,
        "title_voiceover": {"start": round(groups[0][0], 3), "end": round(groups[0][1], 3),
                            "text": lines[0], "caption": False},
        "sentences": [
            {"index": i + 1, "start": round(groups[i + 1][0], 3),
             "end": round(groups[i + 1][1], 3), "text": lines[i + 1]}
            for i in range(len(lines) - 1)
        ],
    }
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"音频 {total:.2f}s / 语音段 {len(speech)} / 朗读单元 {len(han)} / 语速 {rate:.2f} 字每秒")
    print(f"书名口播 {result['title_voiceover']['start']:.2f}-{result['title_voiceover']['end']:.2f}s（无字幕）")
    for s in result["sentences"]:
        print(f"第{s['index']:02d}句 | {s['text']} | {s['start']:.2f}-{s['end']:.2f}")
    print(f"已写出 {out}")


if __name__ == "__main__":
    main()
