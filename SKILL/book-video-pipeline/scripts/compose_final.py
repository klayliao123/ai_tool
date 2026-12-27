#!/usr/bin/env python3
"""生成（并可选执行）最终成片的 FFmpeg 合成命令：片头截段 + 正片画面，四轨混音。

用法:
  python compose_final.py \
      --intro 片头.mp4 --main 正片.mp4 \
      --intro-audio 片头.mp3 --sfx 封面/齿轮.mp3 \
      --narration 正片.mp3 --bgm 封面/南城花已开.mp3 \
      --cut 2.38 --sfx-start 1.08 --bgm-volume 0.32 \
      --output 视频成片/最终成片.mp4 [--execute]

时序约定（默认值来自已验证的一次成片）:
  - 片头画面截前 cut 秒，之后顺序拼接正片画面（正片自带的旁白音轨不取用）。
  - 片头音效从 0 开始；齿轮音效在 sfx_start 到 cut 之间循环铺满并尾部 0.08s 淡出。
  - 正文旁白从 cut 秒开始；背景音乐从 0 开始，基础音量 bgm_volume，前后淡入淡出。
  - 30fps 下 cut 会被量化到最近帧边界，画面切点与音频起点可能有 0.02s 级偏差，属正常。
"""
import argparse
import json
import subprocess
import shlex
from pathlib import Path


def dur(path):
    return float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True, capture_output=True, text=True).stdout.strip())


def build(a, total):
    sfx_len = a.cut - a.sfx_start
    fc = ";".join([
        f"[0:v]trim=start=0:duration={a.cut},setpts=PTS-STARTPTS,fps=30,format=yuv420p,setsar=1[v0]",
        "[1:v]setpts=PTS-STARTPTS,fps=30,format=yuv420p,setsar=1[v1]",
        "[v0][v1]concat=n=2:v=1:a=0[outv]",
        "[2:a]aresample=48000,asetpts=PTS-STARTPTS[aintro]",
        f"[3:a]aresample=48000,aloop=loop=-1:size=0,atrim=duration={sfx_len:.3f},"
        f"afade=t=out:st={sfx_len - 0.08:.3f}:d=0.08,adelay={int(a.sfx_start * 1000)}|{int(a.sfx_start * 1000)}[agear]",
        f"[4:a]aresample=48000,adelay={int(a.cut * 1000)}|{int(a.cut * 1000)}[anarr]",
        f"[5:a]aresample=48000,atrim=duration={total:.3f},volume={a.bgm_volume},"
        f"afade=t=in:st=0:d=0.4,afade=t=out:st={total - 1.0:.3f}:d=1.0[abgm]",
        "[aintro][agear][anarr][abgm]amix=inputs=4:duration=longest:dropout_transition=0:normalize=0,"
        f"alimiter=limit=0.95:level=0,atrim=duration={total:.3f},asetpts=PTS-STARTPTS[aout]",
    ])
    cmd = ["ffmpeg", "-hide_banner", "-y",
           "-i", a.intro, "-i", a.main, "-i", a.intro_audio,
           "-i", a.sfx, "-i", a.narration, "-i", a.bgm,
           "-filter_complex", fc,
           "-map", "[outv]", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-pix_fmt", "yuv420p", "-r", "30", "-g", "60", "-profile:v", "high",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-movflags", "+faststart", "-t", f"{total:.3f}", a.output]
    return cmd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--intro", required=True)
    ap.add_argument("--main", required=True)
    ap.add_argument("--intro-audio", required=True)
    ap.add_argument("--sfx", required=True)
    ap.add_argument("--narration", required=True)
    ap.add_argument("--bgm", required=True)
    ap.add_argument("--output", default="视频成片/最终成片.mp4")
    ap.add_argument("--cut", type=float, default=2.38)
    ap.add_argument("--sfx-start", type=float, default=1.08)
    ap.add_argument("--bgm-volume", type=float, default=0.32)
    ap.add_argument("--execute", action="store_true", help="直接执行，否则只打印命令")
    a = ap.parse_args()

    total = round(a.cut + dur(a.narration), 3)
    Path(a.output).parent.mkdir(parents=True, exist_ok=True)
    cmd = build(a, total)
    print(f"旁白 {dur(a.narration):.3f}s → 成片目标 {total:.3f}s\n")
    print(shlex.join(cmd))
    if a.execute:
        r = subprocess.run(cmd, capture_output=True, text=True)
        tail = "\n".join(r.stderr.strip().splitlines()[-12:])
        print(tail)
        if r.returncode != 0:
            raise SystemExit(f"ffmpeg 失败，退出码 {r.returncode}")
        print(f"\n完成: {a.output}")
    else:
        print("\n（加 --execute 直接执行；建议先核对上方命令）")


if __name__ == "__main__":
    main()
