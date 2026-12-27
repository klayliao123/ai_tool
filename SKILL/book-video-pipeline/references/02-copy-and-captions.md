# 阶段二：配音文案与字幕时间表

## 配音文案硬约束

- 第一句直接制造共鸣，用短句和具体生活场景（朋友圈、工位、饭桌、理发店、手机亮屏）。
- 中间自然带出书名和作者，不写书评、剧情梗概或 CTA，结尾留余味。
- 禁用「你是不是」、反复「不是…而是…」、机械排比。
- 正文最多 21 行、约 220 汉字；推荐 18–20 行，最多 22 行；每行是一个完整朗读单元。
- 第一行单独放《书名》（书名行），后续逐行写正文。
- 保存为 `{书名}_文案.txt`，放在项目根目录。

统计校验（激活 conda 后执行）：

```bash
source /opt/anaconda3/etc/profile.d/conda.sh && conda activate ai_study && python -c "
import re
t=open('被讨厌的勇气_文案.txt',encoding='utf-8').read().splitlines()
body='\n'.join(t[1:])
print('正文行数',len(t)-1,'汉字数',len(re.findall(r'[\u4e00-\u9fff]',body)))
"
```

## 字幕时间表

核心原则：**字幕文本必须逐字来自文案第 2 行之后**；只用 FFmpeg 检测真实停顿来定时间，语音识别（whisper）只能辅助核对音频，绝不能把识别文字当字幕。

1. 用 `ffprobe` 取旁白总时长；用 `ffmpeg -af silencedetect=noise=-38dB:d=0.25` 初查停顿。
2. 用 `scripts/align_captions.py` 做正式对齐：解码 16k 单声道 f32 → 20ms RMS 包络 → -38dB 阈值分段 → 平滑短静音/短语音 → 动态规划把语音段分给「书名 + 每句正文」，代价含语速偏差与边界停顿奖励。
3. 书名口播时间段**不生成底部字幕**。
4. 逐句输出 `第N句 | 字幕内容 | 开始时间-结束时间`，句间停顿留白。

```bash
python scripts/align_captions.py --audio 正片.mp3 --copy 被讨厌的勇气_文案.txt \
    --out assets/captions_raw.json
```

## 单行字幕拆分

排版目标：每个时间点只显示一条单行字幕，汉字+标点合计不超过 12 字符（允许到 14）；超过则按标点或语义拆成两条连续字幕，在原句时间范围内按字符数比例分配显示时间。

```bash
python scripts/split_captions.py --input assets/captions_raw.json \
    --out assets/captions.json --html assets/caption_divs.html
```

脚本内已处理：`「」《》` 内的内容不跨字幕行拆开、书名号前主动断块、拆分结果 assert 可拼回原句、按字符数比例分配时间、输出可直接注入场景 HTML 的 div 片段。

已验证基准：68.10s 旁白 / 40 个语音段 / 书名 + 19 句 → 29 条单行字幕，语速约 5.70 字每秒；脚本能逐字复现人工确认的时间表。
