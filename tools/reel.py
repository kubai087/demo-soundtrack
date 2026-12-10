#!/usr/bin/env python3
"""
One soundtrack that moves through every mood, for the demo video.

Each mood plays a few whole bars of its own groove; neighbours crossfade, the
UI sounds land on their cues on top, and the music dips under each one as it
does in score.py.

    python3 tools/reel.py --segments media/segments.json
    python3 tools/reel.py --cues media/cues.json --out music.wav --spectrum media/spectrum.json

The first form only writes the plan (each mood's start, length, tempo, key and
chords), which the demo page needs before it can list its own cues.
"""
import argparse, json, os, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import score  # noqa: E402

SR = score.SR
XFADE = 0.4       # seconds of equal-power crossfade between moods
SFX_LEVEL = 3.0   # brings the UI sounds to the same level against the music as in score.py

# (mood, first bar, bars): which bars of each mood's own render to play, in order.
# The first bar of most moods is an intro, so they start at bar 1. Drive plays
# bars 1 to 7: the hats of its intro, the kick and bass from bar 2, the build in
# bar 3, the drop on bar 4 and the two-bar wind-down. Ambient starts from silence.
# The bars add up to just over two runs of the demo's interactions (2 × 26.67 s).
PLAN = [
    ('soft', 1, 2),
    ('dream', 1, 3),
    ('bright', 1, 3),
    ('warm', 1, 3),
    ('night', 1, 2),
    ('drive', 1, 7),
    ('ambient', 0, 2),
]


def plan():
    out, t = [], 0.0
    for mood, first, bars in PLAN:
        m = score.MOODS[mood]
        bar = 4 * 60.0 / m['bpm']
        out.append({'mood': mood, 'name': m['name'], 'key': m['key'], 'bpm': m['bpm'], 'chords': m['chords'],
                    'bars_per_chord': m.get('bars', 1), 'start': round(t, 4), 'length': round(bars * bar, 4),
                    'from': round(first * bar, 4)})
        t += bars * bar
    return out


def loudness(x):
    """Rough loudness: RMS above 100 Hz, so a sub bass doesn't count for more than it sounds."""
    hp = x - score.onepole_lp(x, 100)
    return np.sqrt(np.mean(hp ** 2) + 1e-12)


def build(segments, cues):
    total = segments[-1]['start'] + segments[-1]['length']
    N = int(round(total * SR))
    music = np.zeros((N, 2))
    xf = int(XFADE * SR)
    ref = None
    for i, s in enumerate(segments):
        m = score.MOODS[s['mood']]
        bar = 4 * 60.0 / m['bpm']
        # A mood with sections winds down over its last two whole bars, so end its render
        # just short of the bar after the segment: the wind-down then fills the segment's end.
        extra = 0.95 * bar if m.get('sections') else 3
        audio = score.render(s['from'] + s['length'] + extra, s['mood'], m['bpm'], 0, m.get('drums', 'soft'), [], False)
        a0 = int(round(s['from'] * SR)) - xf // 2
        piece = audio[max(a0, 0):a0 + int(round(s['length'] * SR)) + xf]
        if a0 < 0:   # the first bars of a mood: pad the crossfade lead-in with silence
            piece = np.concatenate([np.zeros((-a0, 2)), piece])
        lvl = loudness(piece.mean(1))
        ref = ref or lvl
        piece = piece * (ref / lvl)
        n = len(piece)
        ramp = np.sin(np.linspace(0, np.pi / 2, xf)) ** 2
        env = np.ones(n)
        env[:xf] = ramp
        env[-xf:] = ramp[::-1]
        piece = piece * env[:, None]
        # Segment i starts at s['start']; its lead-in sits half a crossfade earlier, wrapping for the loop.
        start = int(round(s['start'] * SR)) - xf // 2
        idx = (np.arange(n) + start) % N
        np.add.at(music, idx, piece)

    # UI sounds on top, exactly on their cues; the music dips about 2 dB under each.
    fx = np.zeros((N, 2))
    duck = np.ones(N)
    dip = 1 - 0.2 * np.exp(-score.tline(0.25) / 0.08)
    for c in cues:
        kind = c.get('type', 'click')
        s = score.sfx(kind) * score.SFX_GAIN[kind] * float(c.get('gain', 1)) * SFX_LEVEL
        pan = float(c.get('pan', 0.2))
        gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        i0 = int(round(float(c['t']) * SR))
        idx = (np.arange(len(s)) + i0) % N
        fx[idx, 0] += s * gl
        fx[idx, 1] += s * gr
        seg = (np.arange(len(dip)) + i0) % N
        duck[seg] = np.minimum(duck[seg], dip)
    out = music * duck[:, None] + fx
    out = np.tanh(out * 1.4) / 1.4
    return out * (10 ** (-1.5 / 20) / np.abs(out).max())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--segments', help='write the plan as JSON')
    ap.add_argument('--cues', help='JSON list of {t, type, pan, gain}')
    ap.add_argument('--out', help='WAV to write')
    ap.add_argument('--spectrum', help='also write per-frame band levels as JSON')
    ap.add_argument('--fps', type=float, default=60)
    a = ap.parse_args()
    segments = plan()
    if a.segments:
        with open(a.segments, 'w') as fh:
            json.dump(segments, fh, indent=1)
        print(f'wrote {a.segments}: {len(segments)} moods, {segments[-1]["start"] + segments[-1]["length"]:.2f}s')
    if a.out:
        cues = json.load(open(a.cues)) if a.cues else []
        audio = build(segments, cues)
        score.write_wav(a.out, audio)
        print(f'wrote {a.out}: {len(audio) / SR:.2f}s, {len(cues)} cues')
        if a.spectrum:
            with open(a.spectrum, 'w') as fh:
                json.dump(score.analyze(audio, a.fps), fh, separators=(',', ':'))
            print(f'wrote {a.spectrum}')


if __name__ == '__main__':
    main()
