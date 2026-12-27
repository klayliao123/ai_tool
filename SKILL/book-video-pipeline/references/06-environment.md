# 环境约定与已知坑

## 必须遵守

- 每次调用 `python` / `python3` / `pip` 前内联激活 conda 环境：`source /opt/anaconda3/etc/profile.d/conda.sh && conda activate ai_study && python ...`。Bash 调用的 shell 状态不跨调用保留，不能单独执行 `conda activate`。
- ffmpeg / ffprobe 8.0.1 已在 `/usr/local/bin/`；whisper-cpp (`/usr/local/bin/whisper-cli`) 与 `ggml-base.bin` 已装，`hyperframes doctor` 必需项全通过。
- **whisper 只能辅助核对音频，绝不能把识别文字当字幕**。字幕逐字来自文案。
- 微信读书官方接口需 `WEREAD_API_KEY`；未设置时如实说明未拉取划线/点评，改走公开渠道交叉核实。

## HyperFrames 渲染（macOS 本机）

必须设置 `HYPERFRAMES_CHROME_SANDBOX=0` 并配合 `--no-browser-gpu`：

```bash
HYPERFRAMES_CHROME_SANDBOX=0 npx -y hyperframes@latest render --no-browser-gpu ...
HYPERFRAMES_CHROME_SANDBOX=0 npx -y hyperframes@latest check --no-browser-gpu --json
```

原因：Chrome Headless Shell v158 在默认沙箱下 GPU 探测会 SIGTRAP 崩溃，puppeteer 随后报 `Requesting main frame too early!`，runtime 校验失败。该环境变量强制 `--no-sandbox --disable-setuid-sandbox --no-zygote`，配合 SwiftShader 软件渲染后校验全通过。浏览器组件由 `npx -y hyperframes@latest browser ensure` 安装（首次下载约 106 MB，可能耗时较久，可放后台任务）。

## 无害告警

`.hyperframes/video-state-lock/owner.claim` 是空目录型锁，CLI 的 safe-delete 代理会报 `EISDIR`，表现为「Check report was not recorded」「Post-render step recordRenderSuccess failed」。只影响日志/记录步骤，不影响 MP4 与 HTML 产物，不要为它改动工程。

## 其他坑

- 图片生成工具原始输出常是 1728×2368（近似竖版），需 `sips -c 2304 1728` 裁成精确 3:4。
- 第 4 张（夜景侧躺）提示词要显式排除「色块/横条/分割线/边框」，否则会出现上下灰色硬边，与其他三张不连续。
- `<template>` 子合成不能单独渲染，必须由入口 HTML 通过 `data-composition-src` 挂载；用 `--composition` 指定入口文件。
- HyperFrames 对 >2MB 的图片会提示「Not inlining … The bundle may not be self-contained」，工程内用相对路径引用即可，可忽略。
- 工程级 `hyperframes check` 的 `timeline_track_too_dense` 是 info 级提示，不算错误。
