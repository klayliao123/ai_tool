#!/usr/bin/env python3
"""按已验证的 HyperFrames 正文动画规范生成 compositions 场景 HTML（<template> 包装）。

用法:
  python build_scene.py --duration 68.1 --title '《被讨厌的勇气》' \
      --author '[日] 岸见一郎 · 古贺史健 著' \
      --captions-html assets/caption_divs.html \
      --out compositions/被讨厌的勇气_正片.html

产物包含：4 张图交叉淡化 + 全程 Ken Burns、顶部书名/作者实测自适应字号、
底部单行字幕实测自适应字号。所有字号用 window.__hyperframes.fitTextFontSize
按实际显示宽度求解，并带等量 canvas 兜底（本地直接打开也不会失效）。
"""
import argparse
from pathlib import Path

TEMPLATE = r"""<template>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      #root { position: absolute; inset: 0; overflow: hidden; }
      .clip { position: absolute; }
      .plate { inset: 0; }
      .plate .kb { position: absolute; inset: 0; will-change: transform; }
      .plate img {
        position: absolute; left: 0; top: 0; width: 720px; height: 960px;
        object-fit: cover; display: block;
      }
      #plate-1 { z-index: 1; opacity: 1; }
      #plate-2 { z-index: 2; opacity: 0; }
      #plate-3 { z-index: 3; opacity: 0; }
      #plate-4 { z-index: 4; opacity: 0; }

      /* 顶部书名与作者：左右各 28px，最大可用宽度 664px */
      #topbar {
        position: absolute; left: 28px; top: 44px; width: 664px;
        text-align: center; z-index: 10;
      }
      #book-title {
        font-family: 'Noto Sans JP', sans-serif; font-size: 82px; font-weight: 900;
        line-height: 1.12; color: #fff;
        text-shadow: 0 3px 10px rgba(0,0,0,.95), 0 0 5px rgba(0,0,0,.9), 0 1px 2px #000;
      }
      .title-line { display: block; }
      #book-author {
        margin-top: 16px; font-family: 'Noto Sans JP', sans-serif; font-size: 34px;
        font-weight: 700; line-height: 1.12; color: #fff;
        text-shadow: 0 2px 8px rgba(0,0,0,.95), 0 0 4px rgba(0,0,0,.9), 0 1px 2px #000;
      }

      /* 底部字幕：左右各 36px，可用宽度 648px，距底部 126px */
      #caption-track { position: absolute; inset: 0; z-index: 11; pointer-events: none; }
      .caption {
        position: absolute; left: 36px; bottom: 126px; width: 648px;
        text-align: center; font-family: 'Noto Sans JP', sans-serif;
        font-size: 48px; font-weight: 900; line-height: 1.12; color: #fff;
        white-space: nowrap; word-break: keep-all; overflow-wrap: normal;
        text-shadow: 0 3px 10px rgba(0,0,0,.95), 0 0 5px rgba(0,0,0,.9), 0 1px 2px #000;
      }
    </style>
    <div id="root" data-composition-id="read-main" data-start="0" data-duration="__DURATION__"
         data-width="720" data-height="960" data-fps="30">
      <div id="plate-1" class="clip plate" data-start="0" data-duration="__P1_DUR__" data-track-index="1">
        <div id="kb-1" class="kb"><img src="assets/images/片头.png" alt="" /></div>
      </div>
      <div id="plate-2" class="clip plate" data-start="__FADE_IN__" data-duration="__P2_DUR__" data-track-index="2">
        <div id="kb-2" class="kb"><img src="assets/images/前段.png" alt="" /></div>
      </div>
      <div id="plate-3" class="clip plate" data-start="__SW34__" data-duration="__P3_DUR__" data-track-index="3">
        <div id="kb-3" class="kb"><img src="assets/images/中段.png" alt="" /></div>
      </div>
      <div id="plate-4" class="clip plate" data-start="__SW67__" data-duration="__P4_DUR__" data-track-index="4">
        <div id="kb-4" class="kb"><img src="assets/images/后段.png" alt="" /></div>
      </div>

      <div id="topbar">
        <div id="book-title"></div>
        <div id="book-author">__AUTHOR__</div>
      </div>

      <div id="caption-track" data-track-kind="captions">
__CAPTION_DIVS__
      </div>
    </div>

    <script>
      function solveFontSize(text, opts) {
        const o = Object.assign(
          { maxWidth: 664, baseFontSize: 82, minFontSize: 64, step: 2,
            fontFamily: 'Noto Sans JP', fontWeight: 900 }, opts);
        const hf = window.__hyperframes;
        if (hf && hf.fitTextFontSize) {
          const r = hf.fitTextFontSize(text, o);
          return { fontSize: r.fontSize, fits: r.fits };
        }
        const ctx = document.createElement('canvas').getContext('2d');
        for (let s = o.baseFontSize; s >= o.minFontSize; s = Math.max(o.minFontSize, s - o.step)) {
          ctx.font = o.fontWeight + ' ' + s + 'px ' + o.fontFamily;
          if (ctx.measureText(text).width <= o.maxWidth) return { fontSize: s, fits: true };
          if (s === o.minFontSize) break;
        }
        return { fontSize: o.minFontSize, fits: false };
      }
      function splitIntoTwo(text) {
        const mid = Math.floor(text.length / 2);
        const punct = /[，。、：；？！「」《》“”·]/;
        let best = -1, bestDist = Infinity;
        for (let i = 1; i < text.length; i++) {
          if (punct.test(text[i - 1])) {
            const d = Math.abs(i - mid);
            if (d < bestDist) { bestDist = d; best = i; }
          }
        }
        if (best < 0) best = mid;
        return [text.slice(0, best), text.slice(best)];
      }
      const titleText = '__TITLE__';
      const titleEl = document.getElementById('book-title');
      const titleFit = solveFontSize(titleText, {
        maxWidth: 664, baseFontSize: 82, minFontSize: 64, step: 2,
        fontFamily: 'Noto Sans JP', fontWeight: 900
      });
      if (titleFit.fits) {
        titleEl.textContent = titleText;
        titleEl.style.fontSize = titleFit.fontSize + 'px';
      } else {
        titleEl.style.fontSize = '64px';
        splitIntoTwo(titleText).forEach(function (line) {
          const span = document.createElement('span');
          span.className = 'title-line';
          span.textContent = line;
          titleEl.appendChild(span);
        });
      }
      document.querySelectorAll('.caption').forEach(function (el) {
        const f = solveFontSize(el.textContent.trim(), {
          maxWidth: 648, baseFontSize: 48, minFontSize: 42, step: 1,
          fontFamily: 'Noto Sans JP', fontWeight: 900
        });
        el.style.fontSize = f.fontSize + 'px';
      });
    </script>

    <script>
      const tl = gsap.timeline({ paused: true });
__KENBURNS__
__CROSSFADE__
      window.__timelines = window.__timelines || {};
      window.__timelines['read-main'] = tl;
      tl.seek(0);
    </script>
</template>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, required=True, help="正文旁白总时长（秒）")
    ap.add_argument("--title", required=True, help="书名，含书名号")
    ap.add_argument("--author", required=True, help="作者署名行")
    ap.add_argument("--captions-html", required=True, help="split_captions.py 输出的 div 片段")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fade-in", type=float, default=0.32, help="前段淡入起点")
    ap.add_argument("--intro-hold", type=float, default=1.22, help="片头衔接画面时长")
    ap.add_argument("--switch-34", type=float, default=0.34)
    ap.add_argument("--switch-67", type=float, default=0.67)
    ap.add_argument("--xfade", type=float, default=0.9, help="交叉淡化时长")
    a = ap.parse_args()

    D = a.duration
    s34, s67 = D * a.switch_34, D * a.switch_67
    # 每张图都要覆盖到「下一张淡入完成之后」，交叉淡化期间两张图同时在场
    p1 = a.fade_in + a.xfade
    p2 = s34 + a.xfade - a.fade_in
    p3 = s67 + a.xfade - s34
    p4 = D - s67
    f3 = lambda x: f"{x:.3f}"
    vals = {
        "__DURATION__": f3(D), "__P1_DUR__": f3(p1), "__P2_DUR__": f3(p2),
        "__P3_DUR__": f3(p3), "__P4_DUR__": f3(p4),
        "__FADE_IN__": f3(a.fade_in), "__SW34__": f3(s34), "__SW67__": f3(s67),
        "__TITLE__": a.title, "__AUTHOR__": a.author,
        "__CAPTION_DIVS__": Path(a.captions_html).read_text(encoding="utf-8").rstrip(),
    }
    kb = "\n".join([
        f"      tl.fromTo('#kb-1', {{ scale: 1, x: 0, y: 0 }}, {{ scale: 1.06, x: -8, y: -6, duration: {f3(p1)}, ease: 'none' }}, 0);",
        f"      tl.fromTo('#kb-2', {{ scale: 1, x: 6, y: -4 }}, {{ scale: 1.09, x: -14, y: 8, duration: {f3(p2)}, ease: 'none' }}, {f3(a.fade_in)});",
        f"      tl.fromTo('#kb-3', {{ scale: 1, x: -8, y: 4 }}, {{ scale: 1.09, x: 12, y: -8, duration: {f3(p3)}, ease: 'none' }}, {f3(s34)});",
        f"      tl.fromTo('#kb-4', {{ scale: 1, x: 8, y: 6 }}, {{ scale: 1.08, x: -10, y: -4, duration: {f3(p4)}, ease: 'none' }}, {f3(s67)});",
    ])
    xf = f"      const XF = {a.xfade};\n" + "\n".join([
        f"      tl.fromTo('#plate-2', {{ opacity: 0 }}, {{ opacity: 1, duration: XF, ease: 'sine.inOut' }}, {f3(a.fade_in)});",
        f"      tl.to('#plate-1', {{ opacity: 0, duration: XF, ease: 'sine.inOut' }}, {f3(a.fade_in)});",
        f"      tl.fromTo('#plate-3', {{ opacity: 0 }}, {{ opacity: 1, duration: XF, ease: 'sine.inOut' }}, {f3(s34)});",
        f"      tl.to('#plate-2', {{ opacity: 0, duration: XF, ease: 'sine.inOut' }}, {f3(s34)});",
        f"      tl.fromTo('#plate-4', {{ opacity: 0 }}, {{ opacity: 1, duration: XF, ease: 'sine.inOut' }}, {f3(s67)});",
        f"      tl.to('#plate-3', {{ opacity: 0, duration: XF, ease: 'sine.inOut' }}, {f3(s67)});",
    ])
    vals["__KENBURNS__"] = kb
    vals["__CROSSFADE__"] = xf
    out = TEMPLATE
    for k, v in vals.items():
        out = out.replace(k, v)
    p = Path(a.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(out, encoding="utf-8")
    print(f"已生成 {p}")
    print(f"片头 0→{f3(p1)} / 前段 {f3(a.fade_in)}→{f3(s34)} / 中段 {f3(s34)}→{f3(s67)} / 后段 {f3(s67)}→{f3(D)}")


if __name__ == "__main__":
    main()
