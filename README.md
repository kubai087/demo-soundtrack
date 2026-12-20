# Demo Soundtrack

**English** · [简体中文](README.zh-CN.md)

**Background music and interaction sounds for UI demo videos, synthesised entirely in code.**

This project adds sound to interface demo videos. An AI agent first identifies the time of every click and UI change in the video and selects a sound for each according to the type of interaction. A synthesis script then renders music in the chosen mood and places each sound on its exact frame. There are eight moods, from still ambient music to four-on-the-floor electronic. No audio samples are used, and the only dependency is numpy.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3-3776ab.svg)](#quick-start)
[![numpy only](https://img.shields.io/badge/deps-numpy-013243.svg)](#quick-start)

[![The demo: a task app playing seven of the moods in turn](media/poster.jpg)](media/demo.mp4)

▶ **[Watch the demo video (with sound)](media/demo.mp4)**

The demo shows a task management app in which each kind of interaction has its own sound, while the music moves through seven of the moods (all but `soul`). The background is a dithered audio visualisation driven by the actual spectrum of the music, with a ripple spreading from every sound. The panel below shows the current mood, key, tempo, chords and beat, and the most recent sounds.

## Contents

- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [Command-line options](#command-line-options)
- [Moods](#moods)
- [Interaction sounds](#interaction-sounds)
- [Finding click times](#finding-click-times)
- [A prompt that does not need this repository](#a-prompt-that-does-not-need-this-repository)
- [How the demo video is made](#how-the-demo-video-is-made)
- [Project structure](#project-structure)
- [License](#license)

## How it works

1. **Find the moments.** Identify the time of every click and UI change in the video, to the frame, choose a sound for each, and save the result as `cues.json`.
2. **Render the audio.** `score.py` synthesises the music and the sounds from the video's length, the chosen mood and `cues.json`, and writes a WAV file.
3. **Mux the video.** ffmpeg combines the audio with the video and normalises the loudness.

Step 1 takes the most time and depends on understanding what happens on screen, so it is best left to an AI agent. Steps 2 and 3 are fixed commands.

## Quick start

### Option 1: let an AI agent do it (recommended)

In Claude Code, Cursor or any other agent that can run commands, send the following, replacing the path with your own video:

> Use https://github.com/kubai087/demo-soundtrack to score ./demo.mp4 with music and click sounds. First find the time of every click and UI change in the video, to the frame: if the demo's source is available, read the times from its timeline; if there is only a recording, pull frames with ffmpeg and look at them. Pick a sound for each moment from the README's sound table and write cues.json. Choose a mood that suits the video's pace and feel (python3 score.py --list shows them all), run score.py, then mux the music into the video with ffmpeg at −16 LUFS.

The agent chooses each sound from the interaction at that moment: `swoosh-up` for a panel opening, `chime` for a successful copy, `thud` for a drop. See [Finding click times](#finding-click-times) for the method.

### Option 2: run it yourself

If you already have a `cues.json`:

```bash
pip install numpy
python3 score.py --seconds 12.8 --mood soft --cues examples/cues.example.json --loop --out music.wav
ffmpeg -i demo.mp4 -i music.wav -map 0:v -map 1:a -c:v copy \
  -af loudnorm=I=-16:TP=-1.5:LRA=11 -c:a aac -b:a 256k -shortest demo-sound.mp4
```

Rendering usually takes less than a second.

## Command-line options

| Option | Description |
| --- | --- |
| `--seconds` | Length of the video in seconds. Required when rendering. |
| `--mood` | The mood. Defaults to `soft`; see [Moods](#moods) for all of them. |
| `--list` | Prints every mood's tempo, key and chords, with the notes each chord actually plays |
| `--bpm` | Overrides the mood's default tempo |
| `--key` | Transposition in semitones; for example, `-7` moves A minor to D minor |
| `--drums` | Drum pattern: `none`, `soft` (kick on beats 1 and 3), `full` (kick on every beat, clap on 2 and 4) `half` (kick on beat 1 and the second half of beat 3, clap on 3, hats on every sixteenth except the beat) or `soul` (kick on beat 1 and the second half of beat 3, a soft kick before beat 3 every second bar, snare on 2 and 4, a ghost snare, swung sixteenth hats). Without it, each mood uses its own pattern. |
| `--cues` | File of sound cues; see [Interaction sounds](#interaction-sounds) for the format |
| `--loop` | Renders one extra bar and folds it onto the start, so the end flows seamlessly into the beginning, for videos that loop. Without it, the end fades out. |
| `--out` | Path of the output WAV file. Defaults to `music.wav`. |
| `--spectrum` | Also writes per-frame spectrum data (24 bands, 0–100) and loudness as JSON, for driving a visualisation in sync with the music |
| `--fps` | Frame rate of the `--spectrum` data. Defaults to 60. |

## Moods

| Mood | Tempo | Key | Chord loop | Arrangement |
| --- | --- | --- | --- | --- |
| `soft` (default) | 72 BPM | A minor | Am7 → Fmaj7 → Cadd9 → G6 | Eighth-note arpeggio, off-beat bass, kick on 1 and 3 |
| `dream` | 84 BPM | C major | Cmaj9 → Am9 → Fmaj9 → G6/9, two bars each | Eighth-note arpeggio, long bass notes on 1 and 3, kick on 1 and 3 |
| `bright` | 96 BPM | D major | Dmaj7 → Bm7 → Gmaj7 → A7 | Sixteenth-note arpeggio, off-beat bass, kick on 1 and 3 |
| `warm` | 112 BPM | C major | Cmaj7 → Am7 → Fmaj7 → G | Sixteenth-note arpeggio, off-beat bass, kick on 1 and 3 |
| `night` | 100 BPM | D minor | Dm7 → B♭maj7 → Gm7 → Am7 | Eighth-note arpeggio, off-beat bass, half-time drums (`half`), a low-pass set to 7 kHz for fewer highs |
| `drive` | 120 BPM | A minor | Am(add9) → Fmaj7 → C → G | Kick on every beat, clap on 2 and 4, open hats on the off-beats with sixteenth-note hats between, sixteenth-note arpeggio, rolling bass, deeper sidechain. In 4-bar phrases: a noise swell over the last bar, no kick for the last two beats, and a crash on the next phrase's first beat. The first phrase is an intro: the music opens up from a low-pass, the hats come in on bar 2, the kick and bass on bar 3, and the claps and open hats on bar 5. In a piece of 8 bars or more, the last two bars wind down: a crash, then no drums or bass while the low-pass closes again |
| `soul` | 86 BPM | D minor | B♭maj9 → Am9 → Dm9 → Cadd9 | A half-time neo-soul groove: a lead melody over the chord loop, electric piano chords held on beat 1 and pushed on the second half of beat 3, an eighth-note arpeggio, a walking bass (root, a passing fifth, root, octave), soft kick and snare (`soul`), swung sixteenth-note hats, light sidechain, an 8 kHz low-pass |
| `ambient` | 66 BPM | D minor | Dm9 → B♭maj7 → Fmaj7 → Csus2, two bars each | No drums: a long pad, sparse plucks, one sustained bass note per chord, a 3.5 s reverb |

What all moods share:

- **Arrangement.** A sustained pad with a plucked arpeggio an octave higher (`ambient` has sparse plucks instead). Every mood with drums has off-beat hi-hats. The first bar has no kick or bass (apart from `ambient`'s sustained bass); they come in from the second bar. `soul` adds a lead melody and electric piano chords, which play from the first bar.
- **Sidechain.** The music dips briefly on every kick, by up to about 6 dB by default and about 8 dB in `drive`, so the level rises and falls with the beat.
- **Reverb and filtering.** A 1.8-second reverb by default, different on the left and right, and a gentle low-pass on the whole mix that softens the highest frequencies, set to 10 kHz by default (12 kHz in `drive`, 7 kHz in `night`).
- **Tone and width.** Each mood's harmonics, its lift above about 1.2 kHz, its hi-hat level and its stereo width were tuned against spectrum measurements of the soundtracks from the author's earlier demo videos. The pad's left and right sides are detuned in opposite directions, which widens it.
- **Loudness.** Normalised towards −16 LUFS when muxed.

Run `python3 score.py --list` to see the notes behind every chord name:

```
soft      72 BPM  A minor   Am7 (A C E G)  Fmaj7 (F A C E)  Cadd9 (C G D E)  G6 (G B D E)
```

## Interaction sounds

`cues.json` is an array in which each entry describes one sound and its time in seconds:

```json
[
  { "t": 0.9, "type": "click" },
  { "t": 1.4, "type": "whoosh", "pan": -0.3 },
  { "t": 4.5, "type": "toggle", "gain": 0.8 }
]
```

`pan` sets the stereo position (−1 is fully left, 1 fully right; 0.2, slightly right, when omitted) and `gain` scales the volume (1 when omitted).

| type | Sound | Use for |
| --- | --- | --- |
| `click` | A 1.9 kHz tone with a little noise, 50 ms | Buttons |
| `tap` | 1.2 kHz, softer, 60 ms | Cards, list rows, checkboxes |
| `tick` | 3.2 kHz, 20 ms | Slider steps, steppers, items appearing in sequence |
| `toggle` | Two short tones, 880 Hz then 1320 Hz | Switches, option changes |
| `pop` | Falling from 900 Hz to 350 Hz | New content, badges, bubbles |
| `whoosh` | 350 ms of band-passed noise | Panels or drawers closing |
| `swoosh-up` | Swelling noise with a rising sine, 400 ms | Opening, expanding |
| `thud` | Falling from 150 Hz to 70 Hz | Drops, items settling into place |
| `chime` | Two plucked notes a perfect fifth apart | Completion, copy, save |
| `error` | Two low tones (220 Hz, 196 Hz) | Failed actions, validation errors |

Each sound is placed at its exact time rather than quantised to the beat, so it stays in sync with the cursor. The sounds follow the music's level, so they sit in roughly the same balance in every mood, and while one plays the music is lowered by about 2 dB so it remains clear.

## Finding click times

### With an AI agent (recommended)

The agent's method depends on where the video comes from:

- **The demo's source is available** (a web page, Remotion, a scripted cursor and so on): the agent reads the time of each press and each animation directly from the code and chooses the sound from the interaction at that moment. [demo/demo.js](demo/demo.js) in this repository works this way: the page exports its own click times, so picture and sound share a single timeline.
- **Only a recording is available**: the agent extracts frames with ffmpeg and lists the times at which the picture changes as candidates, then inspects the frames around each candidate to find the one where the cursor presses and the UI begins to respond. Some candidates come from cursor movement or background animation and need to be discarded.

  ```bash
  mkdir -p frames && ffmpeg -i demo.mp4 -vf "fps=10,scale=480:-1" frames/%04d.jpg
  ffmpeg -i demo.mp4 -vf "select='gt(scene,0.005)',showinfo" -f null - 2>&1 | grep pts_time
  ```

The `cues.json` produced by the agent can be used as is. After listening, you can ask it to change the type or level of individual sounds, or to try another mood.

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

To have an AI agent implement the same result from scratch, send it the full specification (shown here for the `soft` mood):

> Make a score and click sounds for this demo video, all synthesised in code (Python + numpy), no samples. Write a WAV, then mux it into the video with ffmpeg.
>
> Style: soft lo-fi electronic. 72 BPM, A minor, one chord a bar, looping Am7 → Fmaj7 → Cadd9 → G6. A pad underneath, a plucked arpeggio an octave up, bass on the off-beats, a kick on beats 1 and 3 with sidechain, off-beat hats, a 1.8 s reverb, a 10 kHz low-pass, and loudnorm to −16 LUFS when muxing.
>
> Click sounds: first find the time of every click and UI change in the video, to the frame. If the source is available, read the times from its timeline; if there is only a recording, pull frames with ffmpeg and look at them. Put each sound at its exact time, not on the beat, and pick it from what happens at that moment: buttons get click (1.9 kHz, 50 ms), cards and checkboxes tap (1.2 kHz), slider steps tick (3.2 kHz, 20 ms), switches toggle (two short tones, 880 Hz then 1320 Hz), new content pop (900 → 350 Hz), a panel opening swoosh-up (swelling noise and a rising sine), closing whoosh (350 ms band-passed noise), a drop thud (150 → 70 Hz), done or copied chime (two plucks a fifth apart), errors error (two low taps). Dip the music 2 dB under each sound.
>
> The video loops: render one extra bar and fold it onto the start, so the end flows into the beginning.

## How the demo video is made

Every frame of the demo page is computed from time alone, so it can be recorded frame by frame. The page also exports its own click times, which guarantees that picture and sound come from the same timeline.

The process:

1. `tools/reel.py` plans the music: seven of the moods (all but `soul`) play in turn for 2–3 bars each (7 for `drive`, to include its intro and wind-down), with a 0.4-second crossfade between neighbours, about 55 seconds in all. The plan is written to `segments.json`.
2. The page reads the plan, repeats one run of the task app's interactions (about 27 seconds) twice to fill it, and exports every click time.
3. `tools/reel.py` renders each mood's section, adds the click sounds and writes per-frame spectrum data.
4. The spectrum data is passed to the page, which draws the background: spectrum columns (low frequencies at the outer edges, high frequencies toward the centre), two glows that follow the loudness, and a ripple for every sound. These are combined into a single brightness map and converted into square dots with an 8 × 8 Bayer ordered dither.
5. Chrome captures each frame, the frames are encoded into a video, and the audio is muxed in.

```bash
node tools/make-video.mjs                    # 2160 × 2880, 60 fps → media/demo.mp4, segments.json, cues.json, spectrum.json
node tools/make-video.mjs --scale 1 --fps 30 # faster, 1080 × 1440
```

Requirements: Node 22 or later, Python 3 with numpy, ffmpeg, and Chrome or Chromium (set `CHROME=/path/to/chrome` if it is not found automatically).

To preview the animation in a browser, run `python3 -m http.server` in the repository and open `/demo/`. Append `?t=12.5` to the address to view the frame at a given time.

## Project structure

| Path | Description |
| --- | --- |
| `score.py` | The synthesiser: moods, interaction sounds and mix |
| `examples/cues.example.json` | An example with one of each sound, for a quick listen |
| `demo/` | The demo page: a task management app operated by a scripted cursor |
| `tools/reel.py` | Renders the demo video's music, which plays every mood in turn |
| `tools/make-video.mjs` | Records the demo page, renders the music and muxes the video |
| `media/` | The demo video, its poster, the mood plan, the click times and the music's spectrum data |

## License

[MIT](LICENSE) © Kubai087
