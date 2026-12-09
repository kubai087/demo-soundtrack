# Demo Soundtrack

**English** · [简体中文](README.zh-CN.md)

**A soft score and click sounds for UI demo videos, synthesised in code.** Hand the video to an AI agent: it finds every click and UI change, picks a sound for each, then uses the script here to write a warm lo-fi loop with every sound landing on the exact frame. No samples, no music library, one dependency (numpy).

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3-3776ab.svg)](#quick-start)
[![numpy only](https://img.shields.io/badge/deps-numpy-013243.svg)](#quick-start)

[![The demo: a task app, one sound per interaction](media/poster.jpg)](media/demo.mp4)

▶ **[Watch the demo with sound](media/demo.mp4)**: a task app where every interaction has its own sound. Behind it, a dithered visualiser moves with the score's real spectrum and sends a ripple out from every click; the panel below shows the chords, the beat and each sound as it plays.

## Contents

- [Quick start](#quick-start)
- [Options](#options)
- [The style](#the-style)
- [Click sounds](#click-sounds)
- [Finding click times](#finding-click-times)
- [Rebuild the demo video](#rebuild-the-demo-video)
- [Prompt](#prompt)
- [Project structure](#project-structure)
- [License](#license)

## Quick start

**Let an AI agent do it (recommended).** In Claude Code, Cursor or any agent that can run commands, send this with your own path:

> Use https://github.com/kubai087/demo-soundtrack to score ./demo.mp4 with music and click sounds. First find the time of every click and UI change in the video, to the frame: if the demo's source is available, read the times from its timeline; if there is only a recording, pull frames with ffmpeg and look at them. Pick a sound for each moment from the README's sound table, write cues.json, run score.py, then mux the music into the video with ffmpeg at −16 LUFS.

Timing and choosing the sounds is the slow part, and an agent can see what happens at each moment: a panel opening gets `swoosh-up`, a copy gets `chime`, a drop gets `thud`. See [Finding click times](#finding-click-times) for how.

**Run it yourself.** If you already have the click times:

```bash
pip install numpy
python3 score.py --seconds 12.8 --cues examples/cues.example.json --loop --out music.wav
ffmpeg -i demo.mp4 -i music.wav -map 0:v -map 1:a -c:v copy \
  -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:a aac -b:a 256k -shortest demo-sound.mp4
```

## Options

| Option | What it does |
| --- | --- |
| `--seconds` | Length of the video. Required. |
| `--mood` | `soft` (default: A minor, 72 BPM), `warm` (F major, 112 BPM, bouncier) or `bright` (D major, 96 BPM) |
| `--bpm` | Override the mood's tempo |
| `--key` | Transpose in semitones, e.g. `-7` turns A minor into D minor |
| `--drums` | `none`, `soft` (default: kick on 1 and 3 only) or `full` (kick every beat, clap on 2 and 4) |
| `--cues` | JSON file with the click sounds, see below |
| `--loop` | Make the end flow into the start, for demos that loop. Without it the end fades out. |
| `--out` | Output WAV, default `music.wav` |
| `--spectrum` | Also write per-frame band levels (24 bands, 0–100) and loudness as JSON, to drive a visualiser in sync |
| `--fps` | Frame rate for `--spectrum`, default 60 |

Rendering takes well under a second.

## The style

Warm, soft lo-fi electronic, the kind that sits under a demo without pulling focus:

- One seventh or ninth chord a bar, four bars round: Am7 → Fmaj7 → Cadd9 → G6
- Four layers: a pad, a plucked arpeggio an octave up, bass on the off-beats, a light kick and hats
- The kick ducks the music (sidechain), so the loop breathes on the beat
- A 1.8 s room reverb; everything above 10 kHz rolled off, so the spectrum centres around 350–750 Hz and nothing sounds sharp
- Mixed to −16 LUFS when muxed, quiet enough to sit under the picture

## Click sounds

`cues.json` lists the sounds, times in seconds:

```json
[
  { "t": 0.9, "type": "click" },
  { "t": 1.4, "type": "whoosh", "pan": -0.3 },
  { "t": 4.5, "type": "toggle", "gain": 0.8 }
]
```

| type | Sound | Good for |
| --- | --- | --- |
| `click` | 1.9 kHz tick with a little noise, 50 ms | Buttons |
| `tap` | 1.2 kHz, softer, 60 ms | Cards, list rows, checkboxes |
| `tick` | 3.2 kHz, 20 ms | Slider steps, steppers, staggered items |
| `toggle` | 880 Hz then 1320 Hz | Switches, options |
| `pop` | Falls from 900 to 350 Hz | Something appearing, badges, bubbles |
| `whoosh` | 350 ms of band-passed noise | Panels and sheets sliding away |
| `swoosh-up` | Rising noise and sine | Opening, expanding |
| `thud` | 150 Hz falling to 70 Hz | Dropping into place |
| `chime` | Two plucks a fifth apart | Done, copied, saved |
| `error` | Two low taps | Errors |

Sounds land on their exact times, not on the beat: they follow the cursor. Under each one the music dips 2 dB so the click reads.

## Finding click times

Leave this to an AI agent. It works from whatever the video came from:

- **The demo's source** (a web page, Remotion, a scripted cursor): read when each press and each animation starts straight from the code, and pick the sound from what happens at that moment. [demo/demo.js](demo/demo.js) works this way: the page lists its own cues, so the sounds and the picture come from one timeline.
- **Only a recording**: pull frames with ffmpeg and list where the picture changes as candidates (some will be cursor movement or background animation), then look at the frames around each candidate to find the one where the cursor presses and the UI responds:

  ```bash
  mkdir -p frames && ffmpeg -i demo.mp4 -vf "fps=10,scale=480:-1" frames/%04d.jpg
  ffmpeg -i demo.mp4 -vf "select='gt(scene,0.005)',showinfo" -f null - 2>&1 | grep pts_time
  ```

The `cues.json` it writes is ready to use. Listen once, then ask it to change a sound's type or level where needed.

### By hand

**A web demo you click yourself.** Run this in the console before you start recording, then `copy(JSON.stringify(__cues))` when you stop:

```js
window.__cues = [];
const t0 = performance.now();
addEventListener('pointerdown', () => {
  __cues.push({ t: +((performance.now() - t0) / 1000).toFixed(3), type: 'click' });
}, true);
```

**A screen recording.** Step through it frame by frame in a player and write the times down.

Then change `type` to whichever sound fits each moment.

## Rebuild the demo video

The demo page draws every frame as a function of time, so it can be recorded frame by frame, and it lists its own cues, so the sounds and the picture come from one timeline. The script renders the score first, then feeds its spectrum to the page: the background columns (lows at the outer edges, highs toward the middle), the two glows and the click ripples are drawn as a brightness field and ordered-dithered with an 8 × 8 Bayer matrix into square dots.

```bash
node tools/make-video.mjs                    # 2160 × 2880, 60 fps → media/demo.mp4, cues.json, spectrum.json
node tools/make-video.mjs --scale 1 --fps 30 # faster, 1080 × 1440
```

Needs Node 22+, Python 3 with numpy, ffmpeg and Chrome or Chromium (set `CHROME=/path/to/chrome` if it is not found). To watch the demo live, serve the folder (`python3 -m http.server`) and open `/demo/`; add `?t=12.5` to see one frame.

## Prompt

To have an AI agent build it from scratch, without this repo:

> Make a score and click sounds for this demo video, all synthesised in code (Python + numpy), no samples. Write a WAV, then mux it into the video with ffmpeg.
>
> Style: warm, soft lo-fi electronic. 72 BPM, A minor, one chord a bar, looping Am7 → Fmaj7 → Cadd9 → G6. A pad underneath, a plucked arpeggio an octave up, bass on the off-beats, a kick on beats 1 and 3 with sidechain, light off-beat hats, a 1.8 s reverb, a 10 kHz low-pass, and loudnorm to −16 LUFS when muxing.
>
> Click sounds: first find the time of every click and UI change in the video, to the frame. If the source is available, read the times from its timeline; if there is only a recording, pull frames with ffmpeg and look at them. Put each sound at its exact time, not on the beat, and pick it from what happens at that moment: buttons get click (1.9 kHz, 50 ms), cards and checkboxes tap (1.2 kHz), slider steps tick (3.2 kHz, 20 ms), switches toggle (880 → 1320 Hz), new content pop (900 → 350 Hz), a panel opening swoosh-up (rising noise), closing whoosh (350 ms band-passed noise), a drop thud (150 → 70 Hz), done or copied chime (two plucks a fifth apart), errors error (two low taps). Dip the music 2 dB under each sound.
>
> The video loops: render one extra bar and fold it onto the start, so the end flows into the beginning.

## Project structure

| Path | What it is |
| --- | --- |
| `score.py` | The synthesiser: score, click sounds, mix |
| `examples/cues.example.json` | One of each sound, for a quick listen |
| `demo/` | The demo page: a task app driven by a scripted cursor |
| `tools/make-video.mjs` | Records the demo, renders the score and muxes the video |
| `media/` | The demo video, its poster, its cues and the score's spectrum |

## License

[MIT](LICENSE) © Kubai087
