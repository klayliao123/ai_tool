# 阶段四：HyperFrames 动画工程

先加载 `hyperframes` Skill 读取 CLI 契约；CLI 用 `npx -y hyperframes@latest`，核心文档在 `npx -y hyperframes@latest docs data-attributes|compositions|gsap|audio`。

## 工程结构（720×960 / 30fps）

```
项目根/
├── hyperframes.json        # paths.blocks=compositions, paths.assets=assets
├── meta.json / package.json
├── index.html              # 唯一根合成入口（也可命名为 正片.html）
├── 片头.html               # 片头工程入口
├── compositions/
│   ├── {书名}_正片.html     # 正文场景（<template> 包装）
│   └── 片头.html           # 片头场景（<template> 包装）
└── assets/
    ├── images/{片头,前段,中段,后段}.png
    ├── audio/正片.mp3
    ├── captions.json
    └── caption_divs.html
```

入口 HTML 用完整 `<!doctype html>` 文档 + 根 `<div data-composition-id="main" data-width="720" data-height="960" data-fps="30" data-duration="...">`，内部用 `data-composition-src` 挂载 `<template>` 子合成；GSAP 从 CDN 引入；`window.__timelines['main'] = gsap.timeline({paused:true})`。场景 HTML 用 `<template>` 包住 `<style>` + `<div id="root" ...>` + `<script>`，脚本里把时间线注册到 `window.__timelines['<composition-id>']` 并 `tl.seek(0)`。

模板见 `assets/templates/`：`正片入口.html`、`片头入口.html`、`片头场景.html`（占位符 `{{DURATION}}`、`{{SCENE_FILE}}`、`{{AUDIO_FILE}}`、`{{INTRO_DURATION}}`、`{{INTRO_SCENE}}`、`{{FINAL_TITLE}}`、`{{FINAL_AUTHOR}}`、`{{FINAL_IMAGE}}`）。

## 正文场景规范

用 `scripts/build_scene.py` 生成，参数含 `--duration --title --author --captions-html --out`：

```bash
python scripts/build_scene.py --duration 68.1 --title '《被讨厌的勇气》' \
  --author '[日] 岸见一郎 · 古贺史健 著' \
  --captions-html assets/caption_divs.html \
  --out compositions/被讨厌的勇气_正片.html
```

- 图片时序：片头 0→1.22（衔接画面）；`--fade-in 0.32` 起淡入前段；`--switch-34 0.34` 与 `--switch-67 0.67` 处切中段/后段；`--xfade 0.9` 交叉淡化。每张在自身片段内全程缓慢推进（scale 1→1.06~1.09）+ 轻微平移，GSAP 只作用于 clip 内层 `.kb` 与 clip 的 opacity。
- 每张图的 duration 必须覆盖到下一张淡入完成（即切换点 + XF），否则交叉淡化时上一张已消失。
- 顶部：left 28px、宽 664px；书名粗白字 82→64px，用 `window.__hyperframes.fitTextFontSize` 按**实际显示宽度**实测（禁止按字数估算）；64px 仍不能单行才分最多两行且固定 64px 不再缩小；作者 34px、与书名间隔 16px；都加清晰黑色阴影。
- 底部字幕：left 36px、宽 648px、距底 126px、行高 1.12、粗白字+黑色阴影，`white-space:nowrap; word-break:keep-all; overflow-wrap:normal`；每条独立单行元素，用 `fitTextFontSize` 在 48→42px 逐条实测保证单行完整显示。
- 字号脚本一律带 canvas 等量兜底，保证本地静态打开也不失效。

## 片头场景规范

`4.25s`：0–1.07s 碎片拼合 + 底部「今天分享的是..」；1.08–2.13s 六张名著封面快速滚动（每本 0.175s）；2.13–2.34s 黑场；2.38–4.25s 本期书籍画面 + 顶部书名作者，持续缓慢放大。素材在 `封面/`，六张封面与碎片图的路径写在模板里，换书时只需替换 `{{FINAL_*}}`。

## 渲染与校验

```bash
export HYPERFRAMES_CHROME_SANDBOX=0   # 关键，见 06-environment.md
npx -y hyperframes@latest render --no-browser-gpu --workers 2 \
  --composition "片头.html" --output "片头.mp4"
npx -y hyperframes@latest render --no-browser-gpu --workers 2 \
  --composition "正片.html" --output "正片.mp4"
npx -y hyperframes@latest check --no-browser-gpu --json
npx -y hyperframes@latest check --no-browser-gpu --snapshots --at 3.5,20,30,50,66
```

`--composition` 可换成 `index.html` / `.`（默认入口）。校验通过标准：`ok:true`、lint 0 error/0 warning、runtime 0 error、layout 0 issue、contrast 全通过 WCAG AA、craft 0 finding、audio 0 error。务必用 `--snapshots` 抽 5 个关键帧目视复核书名/作者固定顶部、字幕单行不溢出、换图与推进正常。
