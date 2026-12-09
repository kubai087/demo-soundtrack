# Demo Soundtrack

[English](README.md) · **简体中文**

**给 UI 演示视频配乐，并加上点击音效，全部用代码合成。** 把视频交给 AI，它找出每次点击和界面变化的时间点、选好音效，再用这里的脚本生成一段暖、柔和的 lo-fi 循环配乐，音效精确到帧。不用任何音乐素材，只依赖 numpy。

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3-3776ab.svg)](#快速开始)
[![numpy only](https://img.shields.io/badge/deps-numpy-013243.svg)](#快速开始)

[![演示：一个任务 App，每个操作对应一种音效](media/poster.jpg)](media/demo.mp4)

▶ **[观看带声音的演示](media/demo.mp4)**：一个任务 App，每种操作都有自己的音效。背景是 dither 风格的音频可视化，跟着配乐的真实频谱变化，每次点击都会扩散出一圈波纹；下方面板显示和弦、节拍和正在播放的音效。

## 目录

- [快速开始](#快速开始)
- [参数](#参数)
- [曲风](#曲风)
- [点击音效](#点击音效)
- [点击时间怎么来](#点击时间怎么来)
- [重新生成演示视频](#重新生成演示视频)
- [Prompt](#prompt)
- [项目结构](#项目结构)
- [License](#license)

## 快速开始

**交给 AI（推荐）。** 在 Claude Code、Cursor 这类能运行命令的 AI 工具里发这段话，把路径换成你的视频：

> 用 https://github.com/kubai087/demo-soundtrack 给 ./demo.mp4 配乐和点击音效。先找出视频里每次点击和界面变化的时间点，精确到帧：有演示的源码就从代码的时间线读出来，只有录屏就用 ffmpeg 抽帧查看。按 README 的音效表给每个时间点选音效，写成 cues.json，运行 score.py 生成配乐，最后用 ffmpeg 合进视频，响度统一到 -16 LUFS。

打点和选音效是最费时间的部分，AI 能看懂每一刻发生了什么：打开面板用 `swoosh-up`，复制成功用 `chime`，拖拽落下用 `thud`。具体做法见[点击时间怎么来](#点击时间怎么来)。

**自己运行。** 已经有点击时间的话：

```bash
pip install numpy
python3 score.py --seconds 12.8 --cues examples/cues.example.json --loop --out music.wav
ffmpeg -i demo.mp4 -i music.wav -map 0:v -map 1:a -c:v copy \
  -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:a aac -b:a 256k -shortest demo-sound.mp4
```

## 参数

| 参数 | 说明 |
| --- | --- |
| `--seconds` | 视频时长，必填 |
| `--mood` | `soft`（默认，A 小调 72 BPM）、`warm`（F 大调 112 BPM，节奏更明显）、`bright`（D 大调 96 BPM） |
| `--bpm` | 覆盖默认速度 |
| `--key` | 移调，单位半音，比如 `-7` 把 A 小调变成 D 小调 |
| `--drums` | `none`、`soft`（默认，只在 1、3 拍有底鼓）、`full`（每拍底鼓，2、4 拍加拍手） |
| `--cues` | 点击音效的时间点，见下文 |
| `--loop` | 首尾相接，适合循环播放的演示；不加则结尾淡出 |
| `--out` | 输出的 WAV 文件，默认 `music.wav` |
| `--spectrum` | 同时输出逐帧的频段数据（24 个频段，0–100）和响度，JSON 格式，用来驱动同步的可视化 |
| `--fps` | `--spectrum` 的帧率，默认 60 |

生成一段配乐不到一秒。

## 曲风

暖、柔和的 lo-fi 电子，放在演示底下不抢画面：

- 每小节一个七和弦或九和弦，四小节循环：Am7 → Fmaj7 → Cadd9 → G6
- 四层：Pad 铺底、高八度的拨弦琶音、反拍低音、很轻的底鼓和踩镲
- 底鼓带侧链，音乐会跟着节拍轻轻起伏
- 1.8 秒的小混响；10kHz 以上切掉，频谱重心在 350–750Hz，听起来不刺耳
- 合进视频时统一到 -16 LUFS，不会盖过画面

## 点击音效

`cues.json` 是一组音效和时间点，单位秒：

```json
[
  { "t": 0.9, "type": "click" },
  { "t": 1.4, "type": "whoosh", "pan": -0.3 },
  { "t": 4.5, "type": "toggle", "gain": 0.8 }
]
```

| type | 声音 | 适合 |
| --- | --- | --- |
| `click` | 1.9kHz 短音加一点噪声，50ms | 按钮 |
| `tap` | 1.2kHz，更轻，60ms | 卡片、列表行、复选框 |
| `tick` | 3.2kHz，20ms | 滑块档位、步进器、逐个出现的元素 |
| `toggle` | 880Hz → 1320Hz | 开关、选项 |
| `pop` | 从 900Hz 降到 350Hz | 新内容出现、标记、气泡 |
| `whoosh` | 350ms 带通噪声 | 面板、抽屉收起 |
| `swoosh-up` | 上行噪声加正弦 | 打开、展开 |
| `thud` | 150Hz 降到 70Hz | 落下、归位 |
| `chime` | 相差五度的两个拨弦音 | 完成、复制、保存成功 |
| `error` | 两个低音 | 出错 |

音效放在准确的时间点上，不对齐节拍，跟着光标走。每个音效出现时，音乐压低 2dB，点击声更清楚。

## 点击时间怎么来

推荐交给 AI，它会按视频的来源选择做法：

- **有演示的源码**（网页、Remotion、脚本控制的光标）：直接从代码里读出每次按下、每个动画开始的时间，再根据那一刻发生的事选音效。[demo/demo.js](demo/demo.js) 就是这样，页面自己列出点击时间，画面和声音来自同一份时间线。
- **只有录屏**：用 ffmpeg 抽帧，并列出画面有变化的时间点作为候选（会多出一些光标移动、背景动画的位置），再查看候选位置附近的帧，确认光标按下和界面变化的那一帧：

  ```bash
  mkdir -p frames && ffmpeg -i demo.mp4 -vf "fps=10,scale=480:-1" frames/%04d.jpg
  ffmpeg -i demo.mp4 -vf "select='gt(scene,0.005)',showinfo" -f null - 2>&1 | grep pts_time
  ```

AI 写出的 `cues.json` 可以直接用，听一遍再让它调整某个音效的类型或音量就行。

### 想手工打点

**自己操作的网页演示**：录制前在控制台运行下面这段，录完后执行 `copy(JSON.stringify(__cues))`。

```js
window.__cues = [];
const t0 = performance.now();
addEventListener('pointerdown', () => {
  __cues.push({ t: +((performance.now() - t0) / 1000).toFixed(3), type: 'click' });
}, true);
```

**屏幕录制的视频**：在播放器里逐帧查看，手动写下时间点。

之后把每条的 `type` 改成合适的音效。

## 重新生成演示视频

演示页的每一帧都由时间算出来，所以可以逐帧录制；页面也会列出自己的点击时间，画面和声音来自同一份时间线。脚本先生成配乐，再把频谱数据交给页面：背景的频谱柱（低频在两侧，高频靠中间）、两团柔光和点击波纹先算成一张亮度图，再用 Bayer 8×8 有序抖动转成方点阵。

```bash
node tools/make-video.mjs                    # 2160 × 2880，60fps → media/demo.mp4、cues.json、spectrum.json
node tools/make-video.mjs --scale 1 --fps 30 # 更快，1080 × 1440
```

需要 Node 22+、带 numpy 的 Python 3、ffmpeg，以及 Chrome 或 Chromium（找不到时设置 `CHROME=/path/to/chrome`）。想直接看演示动画，在仓库目录运行 `python3 -m http.server`，打开 `/demo/`；加上 `?t=12.5` 可以查看某一帧。

## Prompt

不想依赖这个仓库，也可以把完整的做法发给 AI，让它从头写：

> 给这个演示视频做配乐和点击音效，全部用代码合成（Python + numpy），不用采样，输出 WAV 后用 ffmpeg 合进视频。
>
> 曲风：暖、柔和的 lo-fi 电子。72 BPM，A 小调，每小节一个和弦，循环 Am7 → Fmaj7 → Cadd9 → G6。Pad 铺底，高八度拨弦琶音，反拍低音，底鼓只在 1、3 拍并带侧链，反拍轻踩镲，1.8 秒混响，10kHz 低通，合进视频时 loudnorm 到 -16 LUFS。
>
> 点击音效：先找出视频里每次点击和界面变化的时间点，精确到帧。有源码就从代码的时间线读出来，只有录屏就用 ffmpeg 抽帧查看。音效放在准确的时间点上，不对齐节拍，按那一刻发生的事选择：按钮用 click（1.9kHz，50ms），卡片和复选框用 tap（1.2kHz），滑块档位用 tick（3.2kHz，20ms），开关用 toggle（880→1320Hz），新内容出现用 pop（900→350Hz），面板打开用 swoosh-up（上行噪声），收起用 whoosh（350ms 带通噪声），拖拽落下用 thud（150→70Hz），完成或复制成功用 chime（相差五度的两个拨弦音），出错用 error（两个低音）。每个音效出现时音乐压低 2dB。
>
> 视频是循环播放的：多渲染一小节叠回开头，让结尾能接上开头。

## 项目结构

| 路径 | 说明 |
| --- | --- |
| `score.py` | 合成器：配乐、点击音效、混音 |
| `examples/cues.example.json` | 每种音效各一次，方便试听 |
| `demo/` | 演示页：脚本控制光标操作的任务 App |
| `tools/make-video.mjs` | 录制演示、生成配乐并合成视频 |
| `media/` | 演示视频、封面、点击时间和配乐的频谱数据 |

## License

[MIT](LICENSE) © Kubai087
