# Demo Soundtrack

**English** · [简体中文](README.zh-CN.md)

**A soft score and click sounds for UI demo videos, synthesised in code.** Give it the length of your video and the moments the cursor clicks; it writes a warm lo-fi loop with a sound for every click, landing on the exact frame. No samples, no music library, one dependency (numpy).

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3-3776ab.svg)](#quick-start)
[![numpy only](https://img.shields.io/badge/deps-numpy-013243.svg)](#quick-start)

[![The demo: a task app, one sound per interaction](media/poster.jpg)](media/demo.mp4)

▶ **[Watch the demo with sound](media/demo.mp4)**: a task app where every interaction has its own sound. Behind it, a dithered visualiser moves with the score's real spectrum and sends a ripple out from every click; the panel below shows the chords, the beat and each sound as it plays.

## Contents

- [Quick start](#quick-start)
- [The style](#the-style)
- [Click sounds](#click-sounds)
- [Getting click times](#getting-click-times)
- [Rebuild the demo video](#rebuild-the-demo-video)
- [Prompt](#prompt)
- [Project structure](#project-structure)
- [License](#license)

## Quick start

```bash
pip install numpy
python3 score.py --seconds 12.8 --cues examples/cues.example.json --loop --out music.wav
ffmpeg -i demo.mp4 -i music.wav -map 0:v -map 1:a -c:v copy \
  -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:a aac -b:a 256k -shortest demo-sound.mp4
```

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

## Getting click times

**A web demo you click yourself.** Run this in the console before you start recording, then `copy(JSON.stringify(__cues))` when you stop:

```js
window.__cues = [];
const t0 = performance.now();
addEventListener('pointerdown', () => {
  __cues.push({ t: +((performance.now() - t0) / 1000).toFixed(3), type: 'click' });
}, true);
```

**A scripted cursor.** Push the time into a list wherever your script presses, as [demo/demo.js](demo/demo.js) does.

**A screen recording.** Step through it frame by frame and write the times down.

Then change `type` to whichever sound fits each moment.

## Rebuild the demo video

The demo page draws every frame as a function of time, so it can be recorded frame by frame, and it lists its own cues, so the sounds and the picture come from one timeline. The script renders the score first, then feeds its spectrum to the page: the background columns (lows at the outer edges, highs toward the middle), the two glows and the click ripples are drawn as a brightness field and ordered-dithered with an 8 × 8 Bayer matrix into square dots.

```bash
node tools/make-video.mjs                    # 2160 × 2880, 60 fps → media/demo.mp4, cues.json, spectrum.json
node tools/make-video.mjs --scale 1 --fps 30 # faster, 1080 × 1440
```

Needs Node 22+, Python 3 with numpy, ffmpeg and Chrome or Chromium (set `CHROME=/path/to/chrome` if it is not found). To watch the demo live, serve the folder (`python3 -m http.server`) and open `/demo/`; add `?t=12.5` to see one frame.

## Prompt

To have an AI agent build the same thing for your own video:

> Make a score and click sounds for this demo video, all synthesised in code (Python + numpy), no samples. Write a WAV, then mux it into the video with ffmpeg.
>
> Style: warm, soft lo-fi electronic. 72 BPM, A minor, one chord a bar, looping Am7 → Fmaj7 → Cadd9 → G6. A pad underneath, a plucked arpeggio an octave up, bass on the off-beats, a kick on beats 1 and 3 with sidechain, light off-beat hats, a 1.8 s reverb, a 10 kHz low-pass, and loudnorm to −16 LUFS when muxing.
>
> Click sounds: record when each press happens in the demo and put each sound at its exact time, not on the beat. click 1.9 kHz 50 ms, tap 1.2 kHz, tick 3.2 kHz 20 ms, toggle 880 → 1320 Hz, pop 900 → 350 Hz, whoosh 350 ms band-passed noise, thud 150 → 70 Hz, chime two plucks a fifth apart, error two low taps. Dip the music 2 dB under each sound.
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
