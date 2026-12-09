#!/usr/bin/env python3
"""
Demo soundtrack: a warm, soft score plus UI sound effects that land on the
exact moments the cursor clicks. Everything is synthesised; no samples.

    python3 score.py --seconds 12.8 --out music.wav
    python3 score.py --seconds 30 --mood soft --bpm 72 --cues cues.json --loop
    ffmpeg -i demo.mp4 -i music.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest demo-sound.mp4

cues.json is a list of {"t": seconds, "type": "click", "pan": -1..1, "gain": 1}.
Types: click, tap, toggle, pop, whoosh, swoosh-up, thud, chime, error, tick.

Needs only numpy.
"""
import argparse, json, wave
import numpy as np

SR = 44100
rng = np.random.default_rng(7)

# ------------------------------------------------------------------ harmony
# Chords as MIDI notes, voiced around middle C. One chord per bar.
MOODS = {
    # warm major, bouncy: the launch film's feel
    'warm':  {'bpm': 112, 'prog': [[53, 57, 60, 64], [55, 59, 62, 67], [52, 55, 59, 64], [57, 60, 64, 67]]},  # Fmaj7 G Em7 Am7
    # soft minor, slow: most tips (A minor / D minor around 72 BPM)
    'soft':  {'bpm': 72,  'prog': [[57, 60, 64, 67], [53, 57, 60, 64], [48, 55, 60, 64], [55, 59, 62, 69]]},  # Am7 Fmaj7 Cadd9 G6
    # bright major, airy: D major tips
    'bright': {'bpm': 96, 'prog': [[50, 54, 57, 61], [47, 50, 54, 57], [43, 50, 54, 59], [45, 52, 55, 61]]},  # Dmaj7 Bm7 Gmaj7 A6
}


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def tline(dur):
    return np.arange(int(dur * SR)) / SR


def env_ar(t, attack, release, dur):
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    r = np.clip((dur - t) / max(release, 1e-4), 0, 1)
    return a * r


# ------------------------------------------------------------------ voices
def pad(f, dur, gain):
    t = tline(dur)
    v = np.sin(2 * np.pi * f * t) + 0.55 * np.sin(2 * np.pi * f * 1.005 * t + 1.3) + 0.18 * np.sin(4 * np.pi * f * t)
    return v * env_ar(t, 0.35, 0.8, dur) * gain


def pluck(f, gain, dur=0.5, bright=0.3, decay=10.0):
    t = tline(dur)
    v = (np.sin(2 * np.pi * f * t)
         + bright * np.sin(4 * np.pi * f * t) * np.exp(-t * 14)
         + bright * 0.5 * np.sin(6 * np.pi * f * t) * np.exp(-t * 20))
    return v * np.exp(-t * decay) * np.clip(t / 0.003, 0, 1) * gain


def bass(f, dur, gain):
    t = tline(dur)
    v = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) + 0.08 * np.sin(6 * np.pi * f * t)
    return v * np.clip(t / 0.006, 0, 1) * np.exp(-t * 4) * np.clip((dur - t) / 0.02, 0, 1) * gain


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


SFX_GAIN = {'click': 0.12, 'tap': 0.1, 'tick': 0.06, 'toggle': 0.08, 'pop': 0.1, 'whoosh': 0.06,
            'swoosh-up': 0.07, 'thud': 0.14, 'chime': 0.08, 'error': 0.09}


# ------------------------------------------------------------------ render
def render(seconds, mood, bpm, key, drums, cues, loop):
    beat = 60.0 / bpm
    bar = beat * 4
    prog = [[n + key for n in ch] for ch in MOODS[mood]['prog']]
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
        L[i0:i0 + len(s)] += s * gl
        R[i0:i0 + len(s)] += s * gr
        if send:
            SEND[i0:i0 + len(s)] += s * send

    end = seconds + tail
    groove_in = bar  # the first bar is pad and arpeggio only
    chord = lambda t: prog[int(t // bar) % len(prog)]

    # Pad: one chord a bar, slightly louder once the groove is in.
    b = 0
    while b * bar < end:
        for n in prog[b % len(prog)]:
            put(b * bar, pad(midi(n), bar + 0.6, 0.03 if b == 0 else 0.034), pan=rng.uniform(-0.5, 0.5), send=0.45)
        b += 1

    # Arpeggio: eighths in the first bar, sixteenths after (eighths in slow moods).
    step_fast = beat / 4 if bpm >= 96 else beat / 2
    t, i = 0.0, 0
    while t < end:
        n = chord(t)[[0, 2, 1, 3, 2, 1, 3, 2][i % 8]] + 12
        g = t >= groove_in
        put(t, pluck(midi(n), 0.05 if g else 0.07, 0.4), pan=(-0.3 if i % 2 else 0.3), send=0.3)
        t += step_fast if g else beat / 2
        i += 1

    # Bass: off-beat eighths once the groove is in.
    t = groove_in
    while t < end:
        if round((t % beat) / (beat / 2)) == 1:
            put(t, bass(midi(chord(t)[0] - 12), min(0.3, beat * 0.45), 0.24))
        t += beat / 2

    kicks = []
    if drums != 'none':
        K = kick(0.3 if drums == 'soft' else 0.34)
        t = groove_in
        while t < end:
            put(t, K, bus='d')
            kicks.append(t)
            t += beat if drums == 'full' else bar / 2       # 'soft': kick on 1 and 3 only
        t = 0.0
        while t < end:                                      # off-beat hats
            if round((t % beat) / (beat / 2)) == 1:
                put(t, noise(0.1, 26, 7000, 12000, 0.035), pan=0.25, bus='d')
            t += beat / 2
        if drums == 'full':                                 # clap on 2 and 4
            t = groove_in
            while t < end:
                if round((t % bar) / beat) in (1, 3):
                    put(t, noise(0.2, 24, 1200, 4500, 0.1), pan=-0.1, send=0.25, bus='d')
                t += beat

    # UI sound effects, exactly on their cues (not quantised: they follow the cursor, not the beat).
    sfx_at = []
    for c in cues:
        kind = c.get('type', 'click')
        put(float(c['t']), sfx(kind), pan=float(c.get('pan', 0.2)), gain=SFX_GAIN[kind] * float(c.get('gain', 1)), send=0.12, bus='f')
        sfx_at.append(float(c['t']))

    # Sidechain: music ducks on each kick, and dips 2 dB under each effect so the click reads.
    duck = np.ones(N)
    dt = tline(0.45)
    pump = np.where(dt > 0.004, 1 - 0.5 * np.exp(-dt / 0.09), 0.5)
    for tk in kicks:
        i0 = int(tk * SR); seg = duck[i0:i0 + len(pump)]
        np.minimum(seg, pump[:len(seg)], out=seg)
    dip = 1 - 0.2 * np.exp(-tline(0.25) / 0.08)
    for ts in sfx_at:
        i0 = int(ts * SR); seg = duck[i0:i0 + len(dip)]
        np.minimum(seg, dip[:len(seg)], out=seg)

    # Reverb: convolve the send with 1.8 s of decaying, darkened noise.
    ir_t = tline(1.8)
    ir = onepole_lp(rng.uniform(-1, 1, len(ir_t)), 4000) * np.exp(-ir_t * 3.2)
    ir /= np.abs(ir).sum() / 40
    size = 1 << int(np.ceil(np.log2(N + len(ir))))
    rev = np.fft.irfft(np.fft.rfft(SEND, size) * np.fft.rfft(ir, size), size)[:N]
    revR = np.roll(rev, int(0.011 * SR))

    L = ML * duck + DL + FL + rev * 0.1 * duck
    R = MR * duck + DR + FR + revR * 0.1 * duck
    L, R = onepole_lp(L, 10000), onepole_lp(R, 10000)   # keep the top soft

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


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--seconds', type=float, required=True, help='length of the video')
    ap.add_argument('--mood', choices=MOODS, default='soft')
    ap.add_argument('--bpm', type=float, help='defaults to the mood\'s tempo')
    ap.add_argument('--key', type=int, default=0, help='transpose in semitones, e.g. -7 for A minor -> D minor')
    ap.add_argument('--drums', choices=['none', 'soft', 'full'], default='soft')
    ap.add_argument('--cues', help='JSON list of {t, type, pan, gain}')
    ap.add_argument('--loop', action='store_true', help='make the end flow into the start, for looping demos')
    ap.add_argument('--out', default='music.wav')
    ap.add_argument('--spectrum', help='also write per-frame band levels as JSON, for a visualiser')
    ap.add_argument('--fps', type=float, default=60, help='frame rate for --spectrum')
    a = ap.parse_args()
    cues = json.load(open(a.cues)) if a.cues else []
    audio = render(a.seconds, a.mood, a.bpm or MOODS[a.mood]['bpm'], a.key, a.drums, cues, a.loop)
    pcm = (np.clip(audio, -1, 1) * 32767).astype('<i2')
    with wave.open(a.out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    print(f'wrote {a.out}: {a.seconds}s, {a.mood}, {a.bpm or MOODS[a.mood]["bpm"]} BPM, {len(cues)} cues')
    if a.spectrum:
        with open(a.spectrum, 'w') as fh:
            json.dump(analyze(audio, a.fps), fh, separators=(',', ':'))
        print(f'wrote {a.spectrum}')


if __name__ == '__main__':
    main()
