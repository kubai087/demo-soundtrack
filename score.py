#!/usr/bin/env python3
"""
Demo soundtrack: a score in one of eight moods plus UI sound effects that
land on the exact moments the cursor clicks. Everything is synthesised; no samples.

    python3 score.py --list
    python3 score.py --seconds 12.8 --out music.wav
    python3 score.py --seconds 30 --mood drive --cues cues.json --loop
    ffmpeg -i demo.mp4 -i music.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest demo-sound.mp4

cues.json is a list of {"t": seconds, "type": "click", "pan": -1..1, "gain": 1}.
Types: click, tap, toggle, pop, whoosh, swoosh-up, thud, chime, error, tick.

Needs only numpy.
"""
import argparse, functools, json, wave
import numpy as np

SR = 44100
rng = np.random.default_rng(7)

# ------------------------------------------------------------------ harmony
# Each mood: tempo, key, a four-chord loop (names, and the MIDI notes actually
# played, voiced around middle C), and how it is arranged. Run
# `python3 score.py --list` to print every chord's notes next to its name.
# Arrangement keys (all optional):
#   bars        bars per chord (default 1)
#   drums       default for --drums: 'none' or a pattern in DRUMS (default 'soft')
#   arp         'steady' plucked arpeggio (default) or 'sparse' long plucks
#   arp_pattern, arp_rate   which chord notes the arpeggio plays, and notes per beat
#   bass        'offbeat' eighths (default), 'rolling' sixteenths, 'twice' (beats 1 and 3),
#               'sustain' (one sub-bass note per chord) or 'walk' (root on 1, a passing fifth,
#               root on the and of 3, a lift to the octave)
#   swing       how late every second sixteenth comes, as a fraction of a sixteenth (default 0)
#   keys        electric piano chords: held on beat 1, pushed on the and of 3
#   melody      a lead line over the chord loop: [chord, beat, MIDI note, beats long] for
#               each note, the chord counted from 0; it repeats with the loop
#   open_hats   open hats on the off-beats plus sixteenth ticks
#   riser       a noise swell over the last bar of every 4-bar phrase, a crash on the next one's first beat,
#               and no kick for the two beats before it
#   sections    an intro over the first 4-bar phrase (the music opens from a low-pass, hats from
#               bar 2, kick and bass from bar 3, claps and open hats from bar 5) and, when the
#               piece is 8 bars or longer, a wind-down over the last 2 bars (a crash, then no
#               drums or bass while the low-pass closes)
#   pump        how far the kick ducks the music (default 0.5, about 6 dB)
#   reverb, wet reverb length in seconds (default 1.8) and level (default 0.1)
#   pad_attack, pad_release, pad_send   the pad's envelope and reverb send
#   lp          low-pass on the mix, in Hz (default 10000)
#   tone        upper harmonics in the pad and plucks (default 0)
#   presence    lift above about 1.2 kHz on the music, in dB (default 0)
#   width       stereo width of the music: 1 as rendered, more is wider
#   spread      how far the plucks pan left and right (default 1)
#   hats        level of the hi-hats (default 1)
MOODS = {
    'soft': {
        'name': 'Soft', 'bpm': 72, 'key': 'A minor',
        'chords': ['Am7', 'Fmaj7', 'Cadd9', 'G6'],
        'prog': [[57, 60, 64, 67], [53, 57, 60, 64], [48, 55, 62, 64], [55, 59, 62, 64]],
        'tone': 0.8, 'hats': 6, 'width': 0.5,
    },
    'bright': {
        'name': 'Bright', 'bpm': 96, 'key': 'D major',
        'chords': ['Dmaj7', 'Bm7', 'Gmaj7', 'A7'],
        'prog': [[50, 54, 57, 61], [47, 50, 54, 57], [43, 50, 54, 59], [45, 52, 55, 61]],
        'tone': 1.2, 'hats': 10, 'width': 0.5,
    },
    'warm': {
        'name': 'Warm', 'bpm': 112, 'key': 'C major',
        'chords': ['Cmaj7', 'Am7', 'Fmaj7', 'G'],
        'prog': [[48, 55, 59, 64], [57, 60, 64, 67], [53, 57, 60, 64], [55, 59, 62, 67]],
        'tone': 0.8, 'presence': 15, 'hats': 2,
    },
    'drive': {
        'name': 'Drive', 'bpm': 120, 'key': 'A minor',
        'chords': ['Am(add9)', 'Fmaj7', 'C', 'G'],
        'prog': [[57, 60, 64, 71], [53, 57, 60, 64], [48, 55, 60, 64], [55, 59, 62, 67]],
        'presence': 6,
        'drums': 'full', 'bass': 'rolling', 'open_hats': True, 'riser': True, 'sections': True, 'pump': 0.62, 'lp': 12000,
    },
    'dream': {
        'name': 'Dream', 'bpm': 84, 'key': 'C major',
        'chords': ['Cmaj9', 'Am9', 'Fmaj9', 'G6/9'],
        'prog': [[48, 55, 59, 62, 64], [45, 52, 55, 59, 60], [41, 48, 52, 55, 57], [43, 50, 52, 57, 59]],
        'tone': 0.8, 'hats': 4, 'width': 2,
        'bars': 2, 'arp_pattern': [0, 2, 4, 1, 3, 2, 4, 3], 'bass': 'twice', 'pad_attack': 0.8, 'pad_release': 1.4,
    },
    'night': {
        'name': 'Night', 'bpm': 100, 'key': 'D minor',
        'chords': ['Dm7', 'Bbmaj7', 'Gm7', 'Am7'],
        'prog': [[50, 53, 57, 60], [46, 50, 53, 57], [43, 50, 53, 58], [45, 52, 55, 60]],
        'presence': 3, 'hats': 2, 'width': 4,
        'drums': 'half', 'arp_rate': 2, 'lp': 7000,
    },
    'soul': {
        'name': 'Soul', 'bpm': 86, 'key': 'D minor',
        'chords': ['Bbmaj9', 'Am9', 'Dm9', 'Cadd9'],
        'prog': [[46, 57, 60, 62, 65], [45, 55, 59, 60, 64], [50, 57, 60, 64, 65], [48, 55, 60, 62, 64]],
        'presence': 2, 'hats': 2.5, 'width': 3, 'lp': 8000, 'pump': 0.25,
        'drums': 'soul', 'arp_rate': 2, 'arp_pattern': [1, 3, 2, 4, 3, 4, 2, 3], 'bass': 'walk', 'swing': 0.32, 'keys': True,
        'melody': [
            [0, 0, 74, 1], [0, 1, 77, 0.5], [0, 1.5, 76, 0.5], [0, 2, 72, 1], [0, 3, 69, 1],
            [1, 0.5, 67, 0.5], [1, 1, 69, 0.5], [1, 1.5, 72, 0.5], [1, 2, 76, 1.5], [1, 3.5, 74, 0.5],
            [2, 0, 77, 1], [2, 1, 76, 0.5], [2, 1.5, 74, 0.5], [2, 2, 69, 1], [2, 3, 72, 0.5], [2, 3.5, 74, 0.5],
            [3, 0, 76, 1.5], [3, 1.5, 74, 0.5], [3, 2, 72, 0.5], [3, 2.5, 67, 1], [3, 3.5, 69, 0.5],
        ],
    },
    'ambient': {
        'name': 'Ambient', 'bpm': 66, 'key': 'D minor',
        'chords': ['Dm9', 'Bbmaj7', 'Fmaj7', 'Csus2'],
        'prog': [[50, 53, 57, 60, 64], [46, 53, 57, 62], [53, 57, 60, 64], [48, 55, 60, 62]],
        'presence': 12, 'width': 6.5,
        'bars': 2, 'drums': 'none', 'arp': 'sparse', 'bass': 'sustain', 'reverb': 3.5, 'wet': 0.14,
        'pad_attack': 1.4, 'pad_release': 2.0, 'pad_send': 0.6,
    },
}
# Drum patterns: kick and clap positions in beats from the start of each bar.
DRUMS = {
    'soft': {'kick': [0, 2], 'clap': []},                         # kick on 1 and 3
    'full': {'kick': [0, 1, 2, 3], 'clap': [1, 3]},               # kick every beat, clap on 2 and 4
    'half': {'kick': [0, 2.5], 'clap': [2], 'ticks': True},       # half-time: clap on 3, sixteenth ticks
    # Soul: kick on 1 and the and of 3 (plus a soft one before 3 every second bar), snare on
    # 2 and 4, a ghost snare that moves between bars, sixteenth ticks.
    'soul': {'kick': [0, 2.5], 'clap': [], 'snare': [1, 3], 'ghost': [2.25, 3.75], 'soft_kick': 1.75, 'ticks': True},
}
NOTE_NAMES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def tline(dur):
    return np.arange(int(dur * SR)) / SR


def env_ar(t, attack, release, dur):
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    r = np.clip((dur - t) / max(release, 1e-4), 0, 1)
    return a * r


# ------------------------------------------------------------------ voices
def pad(f, dur, gain, attack=0.35, release=0.8, tone=0.0, detune=1.005, phase=1.3):
    """A soft pad note: a sine, a slightly detuned second sine and an octave.
    tone adds upper harmonics (3rd to 10th, falling off with their number) for a brighter pad."""
    return _pad(f, dur, attack, release, tone, detune, phase) * gain


# Chords repeat, so the same notes come back many times: keep each one once it is made.
@functools.lru_cache(maxsize=None)
def _pad(f, dur, attack, release, tone, detune, phase):
    t = tline(dur)
    v = np.sin(2 * np.pi * f * t) + 0.55 * np.sin(2 * np.pi * f * detune * t + phase) + 0.18 * np.sin(4 * np.pi * f * t)
    for k in range(3, 11):
        if tone and k * f < 9000:
            v += tone * np.sin(2 * np.pi * k * f * detune ** (k % 2) * t + k * phase) / k ** 1.25
    v = v * env_ar(t, attack, release, dur)
    v.flags.writeable = False
    return v


def sub(f, dur, gain):
    """A sustained sine an octave under the chord, for moods without a bass line."""
    t = tline(dur)
    return (np.sin(2 * np.pi * f * t) + 0.12 * np.sin(4 * np.pi * f * t)) * env_ar(t, 0.6, 1.2, dur) * gain


def pluck(f, gain, dur=0.5, bright=0.3, decay=10.0, tone=0.0):
    """A plucked note. tone adds the 4th to 8th harmonics, each dying away faster than the last."""
    return _pluck(f, dur, bright, decay, tone) * gain


@functools.lru_cache(maxsize=None)
def _pluck(f, dur, bright, decay, tone):
    t = tline(dur)
    v = (np.sin(2 * np.pi * f * t)
         + bright * np.sin(4 * np.pi * f * t) * np.exp(-t * 14)
         + bright * 0.5 * np.sin(6 * np.pi * f * t) * np.exp(-t * 20))
    for k in range(4, 9):
        if tone and k * f < 12000:
            v += tone * np.sin(2 * np.pi * k * f * t) * np.exp(-t * (10 + 6 * k)) / k
    v = v * np.exp(-t * decay) * np.clip(t / 0.003, 0, 1)
    v.flags.writeable = False
    return v


def bass(f, dur, gain):
    t = tline(dur)
    v = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) + 0.08 * np.sin(6 * np.pi * f * t)
    return v * np.clip(t / 0.006, 0, 1) * np.exp(-t * 4) * np.clip((dur - t) / 0.02, 0, 1) * gain


def keys(f, dur, gain):
    """An electric piano note: two sine operators, the modulation fading fast, a slow tremolo."""
    return _keys(f, dur) * gain


@functools.lru_cache(maxsize=None)
def _keys(f, dur):
    t = tline(dur + 0.6)
    mod = np.sin(2 * np.pi * f * t) * 0.8 * np.exp(-t * 3)
    e = np.clip(t / 0.003, 0, 1) * np.exp(-t * 1.1) * np.where(t > dur, np.exp(-(t - dur) * 9), 1)
    v = np.sin(2 * np.pi * f * t + mod) * e * (0.9 + 0.1 * np.sin(2 * np.pi * 5 * t))
    v = onepole_lp(v, 3600)
    v.flags.writeable = False
    return v


def lead(f, dur, gain):
    """A soft lead: a triangle and a little of its octave, with a vibrato that comes in late."""
    t = tline(dur + 0.4)
    vib = 1 + 0.004 * np.clip(t / 0.4, 0, 1) * np.sin(2 * np.pi * 5.2 * t)
    ph = np.cumsum(f * vib) / SR
    ph -= np.floor(ph)
    v = (1 - 4 * np.abs(ph - 0.5)) + 0.25 * np.sin(4 * np.pi * ph)
    e = np.clip(t / 0.018, 0, 1) * np.where(t < dur, 1 - 0.3 * t / max(dur, 0.2), 0.7 * np.exp(-(t - dur) * 14))
    return onepole_lp(v * e, 3200) * gain


def snare(gain):
    """A soft snare: darkened noise and a short tone that drops in pitch."""
    t = tline(0.3)
    x = noise(0.3, 18, 900, 5500, 1.0)
    tone = np.sin(2 * np.pi * (185 * t + 60 / 60 * (1 - np.exp(-t * 60)))) * np.exp(-t * 28)
    return (x * 0.9 + tone * 0.55) * np.clip(t / 0.0008, 0, 1) * gain


def kick(gain):
    t = tline(0.35)
    ph = 2 * np.pi * np.cumsum(50 + 90 * np.exp(-t * 35)) / SR
    return (np.sin(ph) * np.exp(-t * 8) + 0.25 * np.exp(-t * 400) * np.sin(ph * 3)) * gain


def onepole_lp(x, fc):
    # Cheap FIR stand-in for a one-pole low-pass, fast in numpy.
    n = max(3, int(SR / fc))
    k = np.exp(-np.arange(n) * 2 * np.pi * fc / SR)
    return np.convolve(x, k / k.sum())[:len(x)]


def noise(dur, decay, hp, lp, gain, attack=0.0):
    t = tline(dur)
    x = rng.uniform(-1, 1, len(t))
    x = onepole_lp(x, lp) - onepole_lp(x, hp)
    e = np.exp(-t * decay)
    if attack:
        e *= np.clip(t / attack, 0, 1)
    return x * e * gain


# ------------------------------------------------------------------ UI sound effects
# Short, soft and pitched to sit inside the mix: no sample sounds louder than the music's peaks.
def sfx(kind):
    if kind == 'click':      # the default press: a 1.9 kHz tick with a little noise, 50 ms
        t = tline(0.05)
        return (np.sin(2 * np.pi * 1900 * t) * 0.6 + rng.uniform(-1, 1, len(t)) * 0.25) * np.exp(-t * 140)
    if kind == 'tap':        # softer and lower, for list rows and cards
        t = tline(0.06)
        return np.sin(2 * np.pi * 1200 * t) * np.exp(-t * 110) * 0.8
    if kind == 'tick':       # tiny, for sliders, steppers, every item in a stagger
        t = tline(0.02)
        return np.sin(2 * np.pi * 3200 * t) * np.exp(-t * 300) * 0.5
    if kind == 'toggle':     # two quick tones, low to high
        return np.concatenate([sfx_tone(880, 0.045), sfx_tone(1320, 0.07)]) * 0.7
    if kind == 'pop':        # a bubble: pitch falls from 900 to 350 Hz
        t = tline(0.09)
        ph = 2 * np.pi * np.cumsum(350 + 550 * np.exp(-t * 45)) / SR
        return np.sin(ph) * np.exp(-t * 38) * 0.9
    if kind == 'whoosh':     # a sheet or panel sliding across, 350 ms
        t = tline(0.35)
        n = noise(0.35, 0, 600, 5000, 1.0)
        return n * np.sin(np.pi * t / 0.35) ** 2 * 0.6
    if kind == 'swoosh-up':  # opening, expanding: noise plus a rising sine
        t = tline(0.4)
        f = 300 * 2 ** (t * 4)
        return (noise(0.4, 0, 1500, 8000, 0.5) + np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.2) * (t / 0.4) ** 1.5 * np.exp(-np.maximum(t - 0.3, 0) * 30)
    if kind == 'thud':       # something landing or falling into place
        t = tline(0.18)
        ph = 2 * np.pi * np.cumsum(70 + 80 * np.exp(-t * 50)) / SR
        return np.sin(ph) * np.exp(-t * 22)
    if kind == 'chime':      # success, done, copied: two plucks a fifth apart
        out = np.zeros(int(0.9 * SR))
        for k, n in enumerate([84, 91]):
            p = pluck(midi(n), 0.5, 0.8, bright=0.2, decay=6)
            i = int(k * 0.08 * SR)
            out[i:i + len(p)] += p[:len(out) - i]
        return out
    if kind == 'error':      # two low, flat taps
        return np.concatenate([sfx_tone(220, 0.07), np.zeros(int(0.04 * SR)), sfx_tone(196, 0.09)]) * 0.8
    raise ValueError(f'unknown sfx type: {kind}')


def sfx_tone(f, dur):
    t = tline(dur)
    return np.sin(2 * np.pi * f * t) * np.clip(t / 0.002, 0, 1) * np.exp(-t * (6 / dur))


# The music level (RMS before mastering) that SFX_GAIN was set against: soft's.
FX_REF_RMS = 0.071
LAST_MUSIC_RMS = None

SFX_GAIN = {'click': 0.12, 'tap': 0.1, 'tick': 0.06, 'toggle': 0.08, 'pop': 0.1, 'whoosh': 0.06,
            'swoosh-up': 0.07, 'thud': 0.14, 'chime': 0.08, 'error': 0.09}


# ------------------------------------------------------------------ render
def render(seconds, mood, bpm, key, drums, cues, loop):
    beat = 60.0 / bpm
    bar = beat * 4
    M = MOODS[mood]
    prog = [[n + key for n in ch] for ch in M['prog']]
    span = bar * M.get('bars', 1)    # length of one chord
    tail = bar if loop else 0.0      # for a loop, render one extra bar and fold it onto the start
    N = int((seconds + tail) * SR)
    # Three buses: music (ducks), drums, and UI effects; plus a reverb send.
    ML, MR, DL, DR, FL, FR, SEND = (np.zeros(N) for _ in range(7))
    buses = {'m': (ML, MR), 'd': (DL, DR), 'f': (FL, FR)}

    def put(t0, s, pan=0.0, gain=1.0, send=0.0, bus='m'):
        i0 = int(round(t0 * SR))
        if i0 >= N:
            return
        s = s[:N - i0] * gain
        gl, gr = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        L, R = buses[bus]
        if s.ndim == 2:            # already stereo
            sl, sr = s[:, 0] * gl * np.sqrt(2), s[:, 1] * gr * np.sqrt(2)
        else:
            sl, sr = s * gl, s * gr
        L[i0:i0 + len(sl)] += sl
        R[i0:i0 + len(sr)] += sr
        if send:
            SEND[i0:i0 + len(sl)] += (sl + sr) * (send / np.sqrt(2))

    end = seconds + tail
    # Swing: every second sixteenth comes a little late.
    swing = M.get('swing', 0.0) * beat / 4
    sw = lambda t: t + (swing if round(t / (beat / 4)) % 2 == 1 else 0.0)
    groove_in = bar  # no kick, clap, ticks or bass line in the first bar (hats and a sustained bass still play)
    chord = lambda t: prog[int(t // span) % len(prog)]
    phrase = bar * 4
    riser = M.get('riser', False)
    # Sections (drive): the first phrase is an intro, and the last two bars wind down.
    sections = M.get('sections', False)
    whole_bars = int(seconds / bar + 1e-6)
    intro_end = phrase if sections else 0.0
    drums_in = 2 * bar if sections else groove_in     # in the intro, kick and bass come in on bar 3
    outro = (whole_bars - 2) * bar if sections and whole_bars >= 8 else None
    before_outro = lambda t: outro is None or t < outro - 1e-6
    full = lambda t: t >= intro_end - 1e-6 and before_outro(t)

    # Pad: one chord per span, slightly quieter for the first chord.
    b = 0
    overlap = M.get('pad_release', 0.8) * 0.75
    while b * span < end:
        for n in prog[b % len(prog)]:
            args = (midi(n), span + overlap, 0.03 if b == 0 else 0.034, M.get('pad_attack', 0.35), M.get('pad_release', 0.8), M.get('tone', 0.0))
            # Left and right detune in opposite directions, so the pad is wide rather than one point.
            note = np.stack([pad(*args, detune=1.005, phase=1.3), pad(*args, detune=0.995, phase=2.4)], 1)
            put(b * span, note, pan=rng.uniform(-0.5, 0.5) * 0.4, send=M.get('pad_send', 0.45))
        b += 1

    if M.get('arp', 'steady') == 'steady':
        # Arpeggio: eighths in the first bar, then sixteenths from 96 BPM up (eighths below,
        # or whatever the mood sets).
        step_fast = beat / M.get('arp_rate', 4 if bpm >= 96 else 2)
        pattern = M.get('arp_pattern', [0, 2, 1, 3, 2, 1, 3, 2])
        t, i = 0.0, 0
        while t < end:
            n = chord(t)[pattern[i % len(pattern)]] + 12
            g = t >= groove_in
            spread = 0.3 * M.get('spread', 1.0)
            put(t, pluck(midi(n), 0.05 if g else 0.07, 0.4, tone=M.get('tone', 0.0)), pan=(-spread if i % 2 else spread), send=0.3)
            t += step_fast if g else beat / 2
            i += 1
    else:
        # Sparse: on roughly one eighth in four, a long, soft pluck from the chord, one or two octaves up.
        t = 0.0
        while t < end:
            if rng.random() < 0.26:
                ch = chord(t)
                n = ch[rng.integers(len(ch))] + (24 if rng.random() < 0.3 else 12)
                put(t, pluck(midi(n), 0.055, 1.8, bright=0.15, decay=2.4, tone=M.get('tone', 0.0)), pan=rng.uniform(-0.5, 0.5) * M.get('spread', 1.0), send=0.6)
            t += beat / 2

    style = M.get('bass', 'offbeat')
    if style == 'offbeat':
        # Bass: off-beat eighths once the groove is in.
        t = drums_in
        while t < end and before_outro(t):
            if round((t % beat) / (beat / 2)) == 1:
                put(t, bass(midi(chord(t)[0] - 12), min(0.3, beat * 0.45), 0.24))
            t += beat / 2
    elif style == 'rolling':
        # Rolling bass: the three sixteenths after each beat, leaving the beat to the kick.
        t = drums_in
        while t < end and before_outro(t):
            if round((t % beat) / (beat / 4)) % 4 != 0:
                put(t, bass(midi(chord(t)[0] - 12), beat / 4 * 0.85, 0.2))
            t += beat / 4
    elif style == 'twice':
        # A long bass note on beats 1 and 3, kept at or above A1 so it stays audible.
        t = drums_in
        while t < end and before_outro(t):
            n = chord(t)[0] - 12
            while n < 33:
                n += 12
            put(t, bass(midi(n), beat * 1.7, 0.26))
            t += beat * 2
    elif style == 'walk':
        # Root on 1, a passing fifth on the and of 2, the root again on the and of 3 and a
        # lift to the octave on the and of 4.
        b = int(round(drums_in / bar))
        while b * bar < end and before_outro(b * bar):
            root = chord(b * bar)[0] - 12
            for at, n, length, g in [(0, root, 1.4, 0.26), (1.5, root + 7, 0.4, 0.17), (2.5, root, 0.9, 0.24), (3.5, root + 12, 0.3, 0.16)]:
                t = b * bar + at * beat
                if t < end:
                    put(t, bass(midi(n), beat * length, g))
            b += 1
    else:
        # Sustained sub bass, one long note per chord.
        b = 0
        while b * span < end:
            put(b * span, sub(midi(prog[b % len(prog)][0] - 12), span + 0.5, 0.16))
            b += 1

    if M.get('keys'):
        # Electric piano: the chord without its root, held on beat 1 and pushed on the and of 3.
        b = 0
        while b * bar < end:
            ch = chord(b * bar)
            for at, length, g in [(0, 2.0, 0.05), (2.5, 1.25, 0.04)]:
                for j, n in enumerate(ch[1:]):
                    put(b * bar + at * beat + j * 0.01, keys(midi(n), beat * length, g), pan=(j - 1.5) * 0.2, send=0.3)
            b += 1

    if M.get('melody'):
        # The lead line, repeating with the chord loop.
        loop_len = span * len(prog)
        b = 0
        while b * loop_len < end:
            for c, at, n, length in M['melody']:
                t = sw(b * loop_len + c * span + at * beat)
                if t < end:
                    put(t, lead(midi(n + key), beat * length - 0.02, 0.06), pan=0.08, send=0.35)
            b += 1

    kicks = []
    if drums != 'none':
        K = kick(0.3 if drums == 'soft' else 0.34)
        pat = DRUMS[drums]
        b = int(round(drums_in / bar))
        while b * bar < end:
            for k in pat['kick']:
                t = b * bar + k * beat
                # Before each new phrase, a build drops the kick for the last two beats.
                if t < end and before_outro(t) and not (riser and t % phrase >= phrase - 2 * beat - 1e-6):
                    put(t, K, bus='d')
                    kicks.append(t)
            if 'soft_kick' in pat and b % 2 == 1:
                t = sw(b * bar + pat['soft_kick'] * beat)
                if t < end and before_outro(t):
                    put(t, K, gain=0.5, bus='d')
            for k in pat.get('snare', []):
                t = b * bar + k * beat
                if t < end and before_outro(t):
                    put(t, snare(0.11), pan=0.05, send=0.15, bus='d')
            if pat.get('ghost'):
                t = sw(b * bar + pat['ghost'][b % len(pat['ghost'])] * beat)
                if t < end and before_outro(t):
                    put(t, snare(0.025), pan=-0.1, bus='d')
            b += 1
        ticks = M.get('open_hats') or pat.get('ticks')
        hats = M.get('hats', 1.0)
        t = bar if sections else 0.0
        while t < end and before_outro(t):                  # off-beat hats
            if round((t % beat) / (beat / 2)) == 1:
                if M.get('open_hats') and full(t):
                    put(t, noise(0.16, 16, 6500, 12000, 0.05), pan=0.25, gain=hats, bus='d')
                else:
                    put(t, noise(0.1, 26, 7000, 12000, 0.035), pan=0.25, gain=hats, bus='d')
            elif ticks and t >= groove_in and (full(t) or not sections) and round((t % beat) / (beat / 4)) % 2 == 1:
                put(sw(t), noise(0.03, 90, 8000, 12000, 0.016), pan=-0.2, gain=hats, bus='d')   # sixteenth ticks
            t += beat / 4 if ticks else beat / 2
        b = int(round(groove_in / bar))
        while b * bar < end:                                # claps
            for k in pat['clap']:
                tc = b * bar + k * beat
                if tc < end and (full(tc) or not sections):
                    put(tc, noise(0.2, 24, 1200, 4500, 0.1), pan=-0.1, send=0.25, bus='d')
            b += 1

    if riser:
        # A noise that swells over the last bar of each phrase, then a crash on the next downbeat.
        p = phrase
        while p < end and before_outro(p):
            rt = tline(bar)
            r = noise(bar, 0, 900, 9000, 1.0) * (rt / bar) ** 2.2 * 0.07
            put(p - bar, r, send=0.3, bus='d')
            put(p, noise(1.6, 2.6, 2500, 12000, 0.07), pan=0.1, send=0.3, bus='d')
            p += phrase
        if outro is not None:   # the wind-down starts on a crash
            put(outro, noise(1.6, 2.6, 2500, 12000, 0.07), pan=0.1, send=0.3, bus='d')

    # UI sound effects, exactly on their cues (not quantised: they follow the cursor, not the beat).
    sfx_at = []
    for c in cues:
        kind = c.get('type', 'click')
        put(float(c['t']), sfx(kind), pan=float(c.get('pan', 0.2)), gain=SFX_GAIN[kind] * float(c.get('gain', 1)), send=0.12, bus='f')
        sfx_at.append(float(c['t']))

    # Sidechain: music ducks on each kick, and dips 2 dB under each effect so the click reads.
    duck = np.ones(N)
    dt = tline(0.45)
    depth = M.get('pump', 0.5)
    pump = np.where(dt > 0.004, 1 - depth * np.exp(-dt / 0.09), 1 - depth)
    for tk in kicks:
        i0 = int(tk * SR); seg = duck[i0:i0 + len(pump)]
        np.minimum(seg, pump[:len(seg)], out=seg)
    dip = 1 - 0.2 * np.exp(-tline(0.25) / 0.08)
    for ts in sfx_at:
        i0 = int(ts * SR); seg = duck[i0:i0 + len(dip)]
        np.minimum(seg, dip[:len(seg)], out=seg)

    # Reverb: convolve the send with 1.8 s (or the mood's length) of decaying, darkened noise.
    rlen = M.get('reverb', 1.8)
    # A different noise for each side, so the reverb spreads the sound across the stereo field.
    ir_t = tline(rlen)
    size = 1 << int(np.ceil(np.log2(N + len(ir_t))))
    sendf = np.fft.rfft(SEND, size)
    revs = []
    for _ in range(2):
        ir = onepole_lp(rng.uniform(-1, 1, len(ir_t)), 4000) * np.exp(-ir_t * 3.2 * 1.8 / rlen)
        ir /= np.abs(ir).sum() / 40
        revs.append(np.fft.irfft(sendf * np.fft.rfft(ir, size), size)[:N])
    rev, revR = revs

    wet = M.get('wet', 0.1)
    mL, mR = ML * duck + rev * wet * duck, MR * duck + revR * wet * duck
    if sections:
        # The music opens from a 700 Hz low-pass to full over the intro, and closes again
        # to a quarter open over the wind-down.
        tt = np.arange(N) / SR
        r = np.clip(tt / intro_end, 0, 1) ** 1.5
        if outro is not None:
            r = np.where(tt >= outro, 1 - 0.75 * np.clip((tt - outro) / (seconds - outro), 0, 1), r)
        mL, mR = r * mL + (1 - r) * onepole_lp(mL, 700), r * mR + (1 - r) * onepole_lp(mR, 700)
    # Presence: lift everything above about 1.2 kHz in the music by the mood's amount (dB).
    pres = 10 ** (M.get('presence', 0.0) / 20) - 1
    if pres:
        mL, mR = mL + pres * (mL - onepole_lp(mL, 1200)), mR + pres * (mR - onepole_lp(mR, 1200))
    # Width: scale the difference between the sides (1 leaves it as it is).
    w = M.get('width', 1.0)
    mid, side = (mL + mR) / 2, (mL - mR) / 2 * w
    # The UI sounds follow the music's level, so they read the same in every mood.
    global LAST_MUSIC_RMS
    LAST_MUSIC_RMS = np.sqrt(np.mean((mid + (DL + DR) / 2) ** 2))
    fx = LAST_MUSIC_RMS / FX_REF_RMS if FX_REF_RMS else 1.0
    L = mid + side + DL + FL * fx
    R = mid - side + DR + FR * fx
    lp = M.get('lp', 10000)
    L, R = onepole_lp(L, lp), onepole_lp(R, lp)   # keep the top soft

    n = int(seconds * SR)
    if loop:   # fold the extra bar onto the start so the end flows into the beginning
        L[:N - n] += L[n:]; R[:N - n] += R[n:]
        L, R = L[:n], R[:n]
    else:
        f = np.minimum(1, tline(seconds) / 0.3) * np.clip((seconds - tline(seconds)) / 1.8, 0, 1)
        L, R = L[:n] * f, R[:n] * f

    L, R = np.tanh(L * 1.6) / 1.6, np.tanh(R * 1.6) / 1.6
    g = 10 ** (-1.5 / 20) / max(np.abs(L).max(), np.abs(R).max())
    return np.stack([L, R], 1) * g


def analyze(audio, fps, bands=24):
    """Per-frame band levels (0–100) and loudness, for driving a visualiser in sync with the video."""
    mono = audio.mean(1)
    n = 4096
    frames = int(round(len(mono) / SR * fps))
    edges = np.geomspace(60, 9000, bands + 1)
    f = np.fft.rfftfreq(n, 1 / SR)
    # Every band gets at least the bin nearest its centre.
    masks = [((f >= edges[i]) & (f < edges[i + 1])) | (np.arange(len(f)) == np.argmin(abs(f - np.sqrt(edges[i] * edges[i + 1])))) for i in range(bands)]
    win = np.hanning(n)
    pad = np.concatenate([np.zeros(n // 2), mono, np.zeros(n)])
    E, L = np.zeros((frames, bands)), np.zeros(frames)
    for k in range(frames):
        i = int(k * SR / fps)
        seg = pad[i:i + n]
        sp = np.abs(np.fft.rfft(seg * win)) ** 2
        E[k] = [sp[m].mean() for m in masks]
        L[k] = np.sqrt(np.mean(seg[n // 4:3 * n // 4] ** 2))
    # Each band against its own range, so quiet highs move as much as loud lows.
    db = 10 * np.log10(E + 1e-12)
    lo, hi = np.percentile(db, 8, axis=0), np.percentile(db, 99, axis=0)
    v = np.clip((db - lo) / (hi - lo + 1e-9), 0, 1)
    ldb = 20 * np.log10(L + 1e-9)
    lv = np.clip((ldb - np.percentile(ldb, 5)) / (np.percentile(ldb, 99.5) - np.percentile(ldb, 5) + 1e-9), 0, 1)
    # Fast attack, slow release, like a meter.
    out, cur = np.zeros_like(v), np.zeros(bands)
    lout, lcur = np.zeros(frames), 0.0
    for k in range(frames):
        cur = np.where(v[k] > cur, cur + (v[k] - cur) * 0.7, cur + (v[k] - cur) * 0.16)
        lcur = lcur + (lv[k] - lcur) * (0.6 if lv[k] > lcur else 0.12)
        out[k], lout[k] = cur, lcur
    return {'fps': fps, 'bands': bands,
            'frames': (out * 100).round().astype(int).tolist(),
            'level': (lout * 100).round().astype(int).tolist()}


def write_wav(path, audio):
    pcm = (np.clip(audio, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--seconds', type=float, help='length of the video')
    ap.add_argument('--list', action='store_true', help='print every mood: tempo, key, chords and their notes')
    ap.add_argument('--mood', choices=MOODS, default='soft')
    ap.add_argument('--bpm', type=float, help='defaults to the mood\'s tempo')
    ap.add_argument('--key', type=int, default=0, help='transpose in semitones, e.g. -7 for A minor -> D minor')
    ap.add_argument('--drums', choices=['none', *DRUMS], help='defaults to the mood\'s pattern (soft for most)')
    ap.add_argument('--cues', help='JSON list of {t, type, pan, gain}')
    ap.add_argument('--loop', action='store_true', help='make the end flow into the start, for looping demos')
    ap.add_argument('--out', default='music.wav')
    ap.add_argument('--spectrum', help='also write per-frame band levels as JSON, for a visualiser')
    ap.add_argument('--fps', type=float, default=60, help='frame rate for --spectrum')
    a = ap.parse_args()
    if a.list:
        for k, m in MOODS.items():
            print(f"{k:8} {m['bpm']:>3} BPM  {m['key']:8}  " + '  '.join(
                f"{name} ({' '.join(NOTE_NAMES[n % 12] for n in notes)})" for name, notes in zip(m['chords'], m['prog'])))
        return
    if a.seconds is None:
        ap.error('--seconds is required')
    cues = json.load(open(a.cues)) if a.cues else []
    drums = a.drums or MOODS[a.mood].get('drums', 'soft')
    audio = render(a.seconds, a.mood, a.bpm or MOODS[a.mood]['bpm'], a.key, drums, cues, a.loop)
    write_wav(a.out, audio)
    print(f'wrote {a.out}: {a.seconds}s, {a.mood}, {a.bpm or MOODS[a.mood]["bpm"]} BPM, {len(cues)} cues')
    if a.spectrum:
        with open(a.spectrum, 'w') as fh:
            json.dump(analyze(audio, a.fps), fh, separators=(',', ':'))
        print(f'wrote {a.spectrum}')


if __name__ == '__main__':
    main()
