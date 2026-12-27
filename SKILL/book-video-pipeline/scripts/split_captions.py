#!/usr/bin/env python3
"""把字幕时间表的长句拆成单行短字幕，并在原句时间范围内按字符数比例分配显示时间。

用法:
  python split_captions.py --input assets/captions_raw.json \
      --out assets/captions.json --html assets/caption_divs.html \
      [--max-chars 12] [--hard-max 14] [--track-index 6]

约定:
  - 每个时间点只显示一条单行字幕，不再自动换行。
  - 先按标点切成「语义块」；「」《》引号内的内容保持完整，不跨字幕行拆开。
  - 目标每条不超过 max_chars（默认 12）个字符；为减少条数允许到 hard_max（默认 14）。
  - 用动态规划在语义块边界上做均衡划分，优先拆成两条连续字幕。
  - 拆分结果必须原样拼回原句（脚本内 assert 校验）。
  - 输出 JSON 与可直接注入 HTML 场景模板的 <div class="clip caption"> 片段。
"""
import argparse
import json
import math
from pathlib import Path

PUNCT = "，。、：；？！,.!?;:"
OPEN = "「《“‘（("
CLOSE = "」》”’）)"


def semantic_chunks(text, hard_max):
    """按标点切块，引号内不切；超长块按字符硬切。"""
    chunks, cur, in_quote = [], "", 0
    for ch in text:
        # 书名号/引号前若已积累较长文字，先断块，保证《书名》或「引语」不被切开
        if ch in OPEN and len(cur) >= 8 and in_quote == 0:
            chunks.append(cur)
            cur = ""
        cur += ch
        if ch in OPEN:
            in_quote += 1
        elif ch in CLOSE:
            in_quote = max(0, in_quote - 1)
        elif ch in PUNCT and in_quote == 0:
            chunks.append(cur)
            cur = ""
    if cur:
        chunks.append(cur)
    out = []
    for c in chunks:
        while len(c) > hard_max:
            out.append(c[:hard_max])
            c = c[hard_max:]
        if c:
            out.append(c)
    return out


def partition(chunks, k, hard_max):
    """把语义块划成 k 段，最小化与均分的偏差，每段 <= hard_max。"""
    n = len(chunks)
    total = sum(len(c) for c in chunks)
    avg = total / k
    INF = 1e9
    dp = [[INF] * (n + 1) for _ in range(k + 1)]
    par = [[None] * (n + 1) for _ in range(k + 1)]
    dp[0][0] = 0
    for j in range(1, k + 1):
        for i in range(1, n + 1):
            s, bv, bp = 0, INF, None
            for p in range(i - 1, -1, -1):
                s += len(chunks[p])
                if s > hard_max:
                    break
                if dp[j - 1][p] >= INF:
                    continue
                remain = n - (p + 1)
                if k - j > remain:
                    continue
                c = dp[j - 1][p] + (s - avg) ** 2
                if c < bv:
                    bv, bp = c, p
            dp[j][i], par[j][i] = bv, bp
    if dp[k][n] >= INF:
        return None
    parts, i = [], n
    for j in range(k, 0, -1):
        p = par[j][i]
        parts.append("".join(chunks[p:i]))
        i = p
    return parts[::-1]


def split_sentence(text, max_chars, hard_max):
    if len(text) <= max_chars:
        return [text]
    chunks = semantic_chunks(text, hard_max)
    k = max(2, math.ceil(len(text) / max_chars))
    while k <= len(chunks):
        parts = partition(chunks, k, hard_max)
        if parts:
            assert "".join(parts) == text, f"拆分无法拼回原句: {parts} != {text}"
            return parts
        k += 1
    raise RuntimeError(f"无法在语义块边界上拆分: {text}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="align_captions.py 产出的时间表 JSON")
    ap.add_argument("--out", required=True, help="拆分后字幕 JSON")
    ap.add_argument("--html", default="", help="可选：输出 HTML div 片段")
    ap.add_argument("--max-chars", type=int, default=12, help="目标单行字符数")
    ap.add_argument("--hard-max", type=int, default=14, help="单行字符数上限")
    ap.add_argument("--track-index", type=int, default=6)
    a = ap.parse_args()

    data = json.loads(Path(a.input).read_text(encoding="utf-8"))
    captions, n = [], 0
    for s in data["sentences"]:
        parts = split_sentence(s["text"], a.max_chars, a.hard_max)
        total = sum(len(p) for p in parts)
        t = s["end"] - s["start"]
        cur = s["start"]
        for j, p in enumerate(parts):
            d = t * len(p) / total if j < len(parts) - 1 else s["end"] - cur
            n += 1
            captions.append({
                "id": f"cap-{n:02d}",
                "start": round(cur, 3),
                "end": round(cur + d, 3),
                "duration": round(d, 3),
                "text": p,
                "sentence": s["index"],
            })
            cur += d

    out = {"source": data.get("copy"), "audio": data.get("audio"),
           "duration": data["duration"], "max_chars": a.max_chars,
           "hard_max": a.hard_max, "captions": captions}
    p = Path(a.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    if a.html:
        lines = [
            f'<div id="{c["id"]}" class="clip caption" '
            f'data-start="{c["start"]:.3f}" data-duration="{c["duration"]:.3f}" '
            f'data-track-index="{a.track_index}">{c["text"]}</div>'
            for c in captions
        ]
        Path(a.html).write_text("        " + "\n        ".join(lines) + "\n", encoding="utf-8")
        print(f"已写出 {a.html}")

    print(f"原句 {len(data['sentences'])} 句 → 单行字幕 {len(captions)} 条，最长 {max(len(c['text']) for c in captions)} 字符")
    for c in captions:
        print(f"{c['id']} | {c['text']} | {c['start']:.3f}-{c['end']:.3f}")
    print(f"已写出 {p}")


if __name__ == "__main__":
    main()
