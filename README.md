# Demo Soundtrack

**English** · [简体中文](README.zh-CN.md)

**Background music and interaction sounds for UI demo videos, synthesised entirely in code.**

This project adds sound to interface demo videos. An AI agent first identifies the time of every click and UI change in the video and selects a sound for each according to the type of interaction. A synthesis script then renders a soft lo-fi loop and places each sound on its exact frame. No audio samples are used, and the only dependency is numpy.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3-3776ab.svg)](#quick-start)
[![numpy only](https://img.shields.io/badge/deps-numpy-013243.svg)](#quick-start)

[![The demo: a task app, one sound per interaction](media/poster.jpg)](media/demo.mp4)

▶ **[Watch the demo video (with sound)](media/demo.mp4)**

The demo shows a task management app in which each kind of interaction has its own sound. The background is a dithered audio visualisation driven by the actual spectrum of the score, with a ripple spreading from every click. The panel below shows the current chord, the beat and each sound as it plays.

## Contents

- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [Command-line options](#command-line-options)
- [Musical style](#musical-style)
- [Interaction sounds](#interaction-sounds)
- [Finding click times](#finding-click-times)
- [A prompt that does not need this repository](#a-prompt-that-does-not-need-this-repository)
- [How the demo video is made](#how-the-demo-video-is-made)
- [Project structure](#project-structure)
- [License](#license)

## How it works

1. **Find the moments.** Identify the time of every click and UI change in the video, to the frame, choose a sound for each, and save the result as `cues.json`.
2. **Render the audio.** `score.py` synthesises the score and the sounds from the video's length and `cues.json`, and writes a WAV file.
3. **Mux the video.** ffmpeg combines the audio with the video and normalises the loudness.

Step 1 takes the most time and depends on understanding what happens on screen, so it is best left to an AI agent. Steps 2 and 3 are fixed commands.

## Quick start

### Option 1: let an AI agent do it (recommended)

In Claude Code, Cursor or any other agent that can run commands, send the following, replacing the path with your own video:

> Use https://github.com/kubai087/demo-soundtrack to score ./demo.mp4 with music and click sounds. First find the time of every click and UI change in the video, to the frame: if the demo's source is available, read the times from its timeline; if there is only a recording, pull frames with ffmpeg and look at them. Pick a sound for each moment from the README's sound table, write cues.json, run score.py, then mux the music into the video with ffmpeg at −16 LUFS.

The agent chooses each sound from the interaction at that moment: `swoosh-up` for a panel opening, `chime` for a successful copy, `thud` for a drop. See [Finding click times](#finding-click-times) for the method.

### Option 2: run it yourself

If you already have a `cues.json`:

```bash
pip install numpy
python3 score.py --seconds 12.8 --cues examples/cues.example.json --loop --out music.wav
ffmpeg -i demo.mp4 -i music.wav -map 0:v -map 1:a -c:v copy \
  -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:a aac -b:a 256k -shortest demo-sound.mp4
```

Rendering usually takes less than a second.

## Command-line options

| Option | Description |
| --- | --- |
| `--seconds` | Length of the video in seconds. Required. |
| `--mood` | Musical style: `soft` (default; A minor, 72 BPM), `warm` (F major, 112 BPM, more rhythmic) or `bright` (D major, 96 BPM) |
| `--bpm` | Overrides the style's default tempo |
| `--key` | Transposition in semitones; for example, `-7` moves A minor to D minor |
| `--drums` | Drum pattern: `none`, `soft` (default; kick on beats 1 and 3 only) or `full` (kick on every beat, clap on beats 2 and 4) |
| `--cues` | File of sound cues; see [Interaction sounds](#interaction-sounds) for the format |
| `--loop` | Makes the end flow seamlessly into the start, for videos that loop. Without it, the end fades out. |
| `--out` | Path of the output WAV file. Defaults to `music.wav`. |
| `--spectrum` | Also writes per-frame spectrum data (24 bands, 0–100) and loudness as JSON, for driving a visualisation in sync with the score |
| `--fps` | Frame rate of the `--spectrum` data. Defaults to 60. |

## Musical style

The default style is soft lo-fi electronic music, intended to support the demo without drawing attention away from it:

- **Harmony.** One seventh or ninth chord per bar, in a four-bar loop: Am7 → Fmaj7 → Cadd9 → G6.
- **Arrangement.** Four layers: a sustained pad, a plucked arpeggio an octave higher, off-beat bass, and a light kick and hi-hats.
- **Groove.** The kick drives a sidechain compressor, so the overall level rises and falls gently with the beat.
- **Tone.** A 1.8-second room reverb. Frequencies above 10 kHz are filtered out, which centres the spectrum around 350–750 Hz and keeps the sound soft.
- **Loudness.** Normalised to −16 LUFS when muxed, so the music never overpowers the picture.

## Interaction sounds

`cues.json` is an array in which each entry describes one sound and its time in seconds:

```json
[
  { "t": 0.9, "type": "click" },
  { "t": 1.4, "type": "whoosh", "pan": -0.3 },
  { "t": 4.5, "type": "toggle", "gain": 0.8 }
]
```

`pan` sets the stereo position (−1 is fully left, 1 fully right) and `gain` scales the volume. Both are optional.

| type | Sound | Use for |
| --- | --- | --- |
| `click` | A 1.9 kHz tone with a little noise, 50 ms | Buttons |
| `tap` | 1.2 kHz, softer, 60 ms | Cards, list rows, checkboxes |
| `tick` | 3.2 kHz, 20 ms | Slider steps, steppers, items appearing in sequence |
| `toggle` | 880 Hz rising to 1320 Hz | Switches, option changes |
| `pop` | Falling from 900 Hz to 350 Hz | New content, badges, bubbles |
| `whoosh` | 350 ms of band-passed noise | Panels or drawers closing |
| `swoosh-up` | Rising noise with a sine tone | Opening, expanding |
| `thud` | Falling from 150 Hz to 70 Hz | Drops, items settling into place |
| `chime` | Two plucked notes a perfect fifth apart | Completion, copy, save |
| `error` | Two low tones | Failed actions, validation errors |

Each sound is placed at its exact time rather than quantised to the beat, so it stays in sync with the cursor. While a sound plays, the music is lowered by 2 dB so the sound remains clear.

## Finding click times

### With an AI agent (recommended)

The agent's method depends on where the video comes from:

- **The demo's source is available** (a web page, Remotion, a scripted cursor and so on): the agent reads the time of each press and each animation directly from the code and chooses the sound from the interaction at that moment. [demo/demo.js](demo/demo.js) in this repository works this way: the page exports its own click times, so picture and sound share a single timeline.
- **Only a recording is available**: the agent extracts frames with ffmpeg and lists the times at which the picture changes as candidates, then inspects the frames around each candidate to find the one where the cursor presses and the UI begins to respond. Some candidates come from cursor movement or background animation and need to be discarded.

  ```bash
  mkdir -p frames && ffmpeg -i demo.mp4 -vf "fps=10,scale=480:-1" frames/%04d.jpg
  ffmpeg -i demo.mp4 -vf "select='gt(scene,0.005)',showinfo" -f null - 2>&1 | grep pts_time
  ```

The `cues.json` produced by the agent can be used as is. After listening, you can ask it to change the type or level of individual sounds.

### By hand

**A web demo you operate yourself.** Before recording, run the following in the browser console. When you finish, run `copy(JSON.stringify(__cues))` to copy all the click times.

```js
window.__cues = [];
const t0 = performance.now();
addEventListener('pointerdown', () => {
  __cues.push({ t: +((performance.now() - t0) / 1000).toFixed(3), type: 'click' });
}, true);
```

**A screen recording.** Step through it frame by frame in a video player and note the time of each click.

Afterwards, change each entry's `type` to the appropriate sound.

## A prompt that does not need this repository

To have an AI agent implement the same result from scratch, send it the full specification:

> Make a score and click sounds for this demo video, all synthesised in code (Python + numpy), no samples. Write a WAV, then mux it into the video with ffmpeg.
>
> Style: warm, soft lo-fi electronic. 72 BPM, A minor, one chord a bar, looping Am7 → Fmaj7 → Cadd9 → G6. A pad underneath, a plucked arpeggio an octave up, bass on the off-beats, a kick on beats 1 and 3 with sidechain, light off-beat hats, a 1.8 s reverb, a 10 kHz low-pass, and loudnorm to −16 LUFS when muxing.
>
> Click sounds: first find the time of every click and UI change in the video, to the frame. If the source is available, read the times from its timeline; if there is only a recording, pull frames with ffmpeg and look at them. Put each sound at its exact time, not on the beat, and pick it from what happens at that moment: buttons get click (1.9 kHz, 50 ms), cards and checkboxes tap (1.2 kHz), slider steps tick (3.2 kHz, 20 ms), switches toggle (880 → 1320 Hz), new content pop (900 → 350 Hz), a panel opening swoosh-up (rising noise), closing whoosh (350 ms band-passed noise), a drop thud (150 → 70 Hz), done or copied chime (two plucks a fifth apart), errors error (two low taps). Dip the music 2 dB under each sound.
>
> The video loops: render one extra bar and fold it onto the start, so the end flows into the beginning.

## How the demo video is made

Every frame of the demo page is computed from time alone, so it can be recorded frame by frame. The page also exports its own click times, which guarantees that picture and sound come from the same timeline.

The process:

1. The script reads the page's click times and renders the score together with per-frame spectrum data.
2. The spectrum data is passed to the page, which draws the background: spectrum columns (low frequencies at the outer edges, high frequencies toward the centre), two glows that follow the loudness, and the click ripples.
3. These layers are combined into a single brightness map, which is converted into square dots with an 8 × 8 Bayer ordered dither.
4. Chrome captures each frame, the frames are encoded into a video, and the audio is muxed in.

```bash
node tools/make-video.mjs                    # 2160 × 2880, 60 fps → media/demo.mp4, cues.json, spectrum.json
node tools/make-video.mjs --scale 1 --fps 30 # faster, 1080 × 1440
```

Requirements: Node 22 or later, Python 3 with numpy, ffmpeg, and Chrome or Chromium (set `CHROME=/path/to/chrome` if it is not found automatically).

To preview the animation in a browser, run `python3 -m http.server` in the repository and open `/demo/`. Append `?t=12.5` to the address to view the frame at a given time.

## Project structure

| Path | Description |
| --- | --- |
| `score.py` | The synthesiser: score, interaction sounds and mix |
| `examples/cues.example.json` | An example with one of each sound, for a quick listen |
| `demo/` | The demo page: a task management app operated by a scripted cursor |
| `tools/make-video.mjs` | Records the demo page, renders the score and muxes the video |
| `media/` | The demo video, its poster, its click times and the score's spectrum data |

## License

[MIT](LICENSE) © Kubai087
