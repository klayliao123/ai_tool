---
name: book-video-pipeline
description: 把一本书拆成竖版短视频的完整流水线：书目核实与选题清单、配音文案、停顿对齐的字幕时间表、四张统一风格配图、HyperFrames 正文/片头动画、FFmpeg 多音轨合成与验收。当用户说「拆书」「做《某本书》的解说视频」「读书视频」「图书解说」，或要求按上次流程再做一本书的视频时，应使用本技能，并从头到尾按阶段依次执行。
agent_created: true
---

# 拆书视频流水线

## 概述

把「一本书 → 一条 720×960 竖版解说视频」固化为五个阶段：研究与选题清单 → 文案与字幕时间表 → 四张配图 → HyperFrames 动画工程 → 最终合成验收。目标是每次拆书都产出同一套交付物，且字幕严格来自文案、时间严格来自音频真实停顿。

## 何时使用

用户提出「拆书」「做某本书的视频」「按这个流程再做一本」时触发。默认走完整流水线；若用户明确只要其中某一段（例如「只写文案」「只做字幕时间表」），只执行对应阶段并沿用其规范。

## 总原则

- 按阶段顺序执行，每个阶段的产物是下一阶段的输入；阶段间把结果在聊天中呈现给用户确认。
- 工作目录为用户的项目根目录；所有资源用相对路径，交付物写进项目里，不写到临时目录。
- 字幕文本逐字取自文案第 2 行之后；用 FFmpeg 检测音频真实停顿定时间；whisper 只作辅助核对，不用识别文字当字幕。
- 画幅固定 720×960、30fps；最终输出 H.264 + AAC。
- 环境约定（conda `ai_study`、`HYPERFRAMES_CHROME_SANDBOX=0`、已知无害告警）见 `references/06-environment.md`，动手前先读。

## 阶段一 · 书籍研究与选题清单

按 `references/01-research.md` 执行：微信读书官方 Skill（缺 `WEREAD_API_KEY` 时改走公开渠道并如实说明）+ 微信读书公开书籍页 + 出版社官网交叉核实，产出 10 项清单（准确书名、作者、出版社、解决的问题、最适合视频讲的一条观点、目标观众、共鸣处境、可用观点与案例、误读红线、画面视角方向）。观点表述遵守红线，不夸大、不把通俗哲学包装成科学定论。

## 阶段二 · 配音文案与字幕时间表

按 `references/02-copy-and-captions.md` 执行：
1. 写配音文案（首句共鸣、短句具体场景、自然带出书名作者、结尾余味、20 行左右 / 约 220 汉字、每行一个朗读单元），首行单独放《书名》，保存为 `{书名}_文案.txt`。
2. 拿到正文旁白音频后，用 `scripts/align_captions.py` 把 FFmpeg 停顿分段动态规划对齐到各朗读单元，输出逐句时间表；书名口播不出底部字幕。
3. 用 `scripts/split_captions.py` 把长句拆成不超过 12 字符（上限 14）的单行字幕，按字符数比例在原句时间内分配显示时间，产出 `assets/captions.json` 与 `assets/caption_divs.html`。

```bash
python scripts/align_captions.py --audio 正片.mp3 --copy 被讨厌的勇气_文案.txt --out assets/captions_raw.json
python scripts/split_captions.py --input assets/captions_raw.json --out assets/captions.json --html assets/caption_divs.html
```

## 阶段三 · 四张配图

按 `references/03-images.md` 执行：先在聊天里列出 4 条完整中文提示词，再逐张用 ImageGen 生成（3:4、电影感纪实摄影、统一人物与冷灰蓝+暖琥珀色调、上下约 20% 留白、无文字无书封无界面无水印）。目视检查后用 `sips -c 2304 1728` 裁成精确 3:4，重命名为 `片头.png` / `前段.png` / `中段.png` / `后段.png`，放入 `generated-images/` 并复制到 `assets/images/`。

## 阶段四 · HyperFrames 动画工程

按 `references/04-hyperframes.md` 执行：
1. 用 `assets/templates/` 里的入口与片头场景模板搭工程（`hyperframes.json`、`index.html` / `正片.html`、`片头.html`、`compositions/`）。
2. 用 `scripts/build_scene.py` 从时长、书名、作者、字幕 div 片段生成正文场景 `<template>` HTML：四图交叉淡化 + 全程缓慢推进，顶部书名/作者与底部单行字幕用 `window.__hyperframes.fitTextFontSize` 按实际显示宽度自适应（带 canvas 兜底）。
3. 渲染 `片头.mp4` 与 `正片.mp4`，跑工程级 `check --json` 与 `--snapshots` 抽帧目视复核。

```bash
python scripts/build_scene.py --duration 68.1 --title '《被讨厌的勇气》' \
  --author '[日] 岸见一郎 · 古贺史健 著' \
  --captions-html assets/caption_divs.html --out compositions/被讨厌的勇气_正片.html
HYPERFRAMES_CHROME_SANDBOX=0 npx -y hyperframes@latest render --no-browser-gpu --workers 2 --composition "正片.html" --output "正片.mp4"
HYPERFRAMES_CHROME_SANDBOX=0 npx -y hyperframes@latest render --no-browser-gpu --workers 2 --composition "片头.html" --output "片头.mp4"
HYPERFRAMES_CHROME_SANDBOX=0 npx -y hyperframes@latest check --no-browser-gpu --json
```

## 阶段五 · 最终合成与验收

按 `references/05-final-mix.md` 执行：用 `scripts/compose_final.py` 截片头前 2.38s 与正片画面顺序拼接，混四条音轨（片头音效 0s、齿轮音效 1.08–2.38s、正文旁白 2.38s、用户拖入的 BGM 基础音量 0.32），输出 `视频成片/最终成片.mp4`。

```bash
python scripts/compose_final.py --intro 片头.mp4 --main 正片.mp4 \
  --intro-audio 片头.mp3 --sfx 封面/齿轮.mp3 --narration 正片.mp3 \
  --bgm 封面/南城花已开.mp3 --output 视频成片/最终成片.mp4 --execute
```

验收：`ffprobe` 核对规格、互相关验证旁白与音效起点、拼接点前后抽帧、分段 RMS 抽查；结论与偏差在最终回复中如实说明。

## 交付物清单

`{书名}_文案.txt` · `assets/captions.json` · `generated-images/{片头,前段,中段,后段}.png` · `{书名}_正片.html`（compositions 场景）· `片头.mp4` · `正片.mp4` · `视频成片/最终成片.mp4`

## 资源

- `scripts/align_captions.py` — 音频停顿分段 + 动态规划对齐朗读单元，产出字幕时间表
- `scripts/split_captions.py` — 长句拆单行短字幕并按字符比例分配时间
- `scripts/build_scene.py` — 生成 HyperFrames 正文场景 HTML（时序、Ken Burns、字号自适应）
- `scripts/compose_final.py` — 生成/执行最终 FFmpeg 拼接与四轨混音命令
- `assets/templates/` — 正片入口、片头入口、片头场景 HTML 模板（占位符见 04）
- `references/01-research.md` — 书目核实与 10 项选题清单、表述红线
- `references/02-copy-and-captions.md` — 文案硬约束、字幕时间表与拆分规范
- `references/03-images.md` — 四张图提示词骨架与裁切命名
- `references/04-hyperframes.md` — 工程结构、契约、排版数值、渲染与校验
- `references/05-final-mix.md` — 音轨时序、合成命令、验收清单
- `references/06-environment.md` — 环境约定与已知坑
