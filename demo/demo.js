// A task app that a scripted cursor works through, one interaction per UI
// sound. Everything on screen is a pure function of time: render(t) draws the
// frame at t seconds, so a recorder can step it frame by frame, and CUES lists
// every sound at the moment its click lands, for tools/reel.py.
(() => {
  'use strict';

  // The soundtrack moves through several moods (tools/reel.py writes the plan
  // to media/segments.json). The app's own run of interactions lasts PERIOD
  // seconds and repeats as many whole times as fit in the soundtrack.
  const RUN = 26.667;                       // one run of the app: 8 bars at 72 BPM
  let SEGMENTS = [{ mood: 'soft', name: 'Soft', key: 'A minor', bpm: 72, chords: ['Am7', 'Fmaj7', 'Cadd9', 'G6'], bars_per_chord: 1, start: 0, length: RUN, from: 0 }];
  let DURATION = RUN;
  let PERIOD = RUN;

  const SOUND = {
    click: '1.9 kHz tick · 50 ms',
    pop: '900 → 350 Hz · 90 ms',
    toggle: '880 Hz, then 1320 Hz',
    error: 'two low taps',
    tick: '3.2 kHz · 20 ms',
    tap: '1.2 kHz · 60 ms',
    thud: '150 → 70 Hz',
    'swoosh-up': 'noise + rising sine · 400 ms',
    chime: 'two plucks a fifth apart',
    whoosh: 'band noise · 350 ms',
  };

  // ------------------------------------------------------------ timeline (s)
  const T = {
    newTask: 1.2, pop: 1.45,
    remind: 2.9,
    saveEmpty: 4.4,
    slideFrom: 6.0, slideTo: 7.3,
    save: 8.6,
    checkWrite: 10.4,
    dragFrom: 12.0, dragTo: 12.85, drop: 12.95,
    share: 14.6,
    copy: 16.3,
    done: 18.0,
    checkRecord: 19.6,
    rest: 22.2,
    fadeOut: 23.4, reset: 24.0, fadeIn: 24.6,   // moved to the end of each run by setSegments
  };

  // ------------------------------------------------------------ helpers
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, p) => a + (b - a) * p;
  const prog = (t, a, b) => clamp((t - a) / (b - a));
  const easeInOut = (p) => (p < 0.5 ? 4 * p * p * p : 1 - (-2 * p + 2) ** 3 / 2);
  const easeOut = (p) => 1 - (1 - p) ** 3;
  const easeIn = (p) => p * p * p;
  const back = (p, s = 1.7) => 1 + (s + 1) * (p - 1) ** 3 + s * (p - 1) ** 2;
  const sine = (p) => -(Math.cos(Math.PI * p) - 1) / 2;
  const press = (t, at, len = 0.16) => (t >= at && t < at + len ? Math.sin(Math.PI * (t - at) / len) : 0);
  const $ = (id) => document.getElementById(id);

  // ------------------------------------------------------------ DOM
  const stage = $('stage');
  const exporting = new URLSearchParams(location.search).has('export');
  if (exporting) document.body.dataset.export = '';

  const ROWS = [
    { id: 'new', name: 'Add click sounds', when: 'Now' },
    { id: 'write', name: 'Write the post', when: '9:30' },
    { id: 'record', name: 'Record the demo', when: '11:00' },
    { id: 'mix', name: 'Mix the score', when: '14:00' },
  ];
  const CHECK = '<svg viewBox="0 0 17 17"><path d="M3.5 8.8 7 12.2 13.6 5" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  for (const row of ROWS) {
    const el = document.createElement('div');
    el.className = 'row';
    el.innerHTML = `<span class="check"><b></b>${CHECK}</span><span class="name">${row.name}<s></s></span><span class="when">${row.when}</span><span class="grip">⋮⋮</span>`;
    $('list').append(el);
    row.el = el;
    row.fill = el.querySelector('.check b');
    row.tick = el.querySelector('.check svg');
    row.text = el.querySelector('.name');
    row.strike = el.querySelector('s');
  }
  const PRIORITIES = ['None', 'Low', 'Medium', 'High', 'Urgent'];
  for (let k = 0; k < PRIORITIES.length; k++) {
    const dot = document.createElement('i');
    dot.style.left = `${(k / 4) * 100}%`;
    document.querySelector('.slider .steps').append(dot);
  }
  for (let k = 0; k < 4; k++) {
    const el = document.createElement('div');
    el.className = 'chord';
    el.innerHTML = '<span></span><u></u>';
    $('chords').append(el);
  }
  function setSegments(list) {
    SEGMENTS = list;
    const last = list[list.length - 1];
    DURATION = last.start + last.length;
    PERIOD = DURATION / Math.max(1, Math.floor(DURATION / 26.6));   // a run needs at least 26.6 s
    T.fadeOut = PERIOD - 3.27; T.reset = PERIOD - 2.67; T.fadeIn = PERIOD - 2.07;
    $('moods').innerHTML = list.map((s) => `<span>${s.name}</span>`).join('');
    if (P.rest) build();
    window.DURATION = DURATION;
    window.CUES = cues();
  }
  window.setSegments = setSegments;
  const segmentAt = (t) => SEGMENTS.find((s) => t < s.start + s.length) || SEGMENTS[SEGMENTS.length - 1];

  // ------------------------------------------------------------ geometry (stage px)
  const WIN = { x: 120, y: 92 };
  const ROW_TOP = WIN.y + 84;
  const ROW_STEP = 76;
  const rowY = (i) => ROW_TOP + i * ROW_STEP;          // top of row i, stage px
  let P = {};                                          // measured target points

  function measure() {
    const s = stage.getBoundingClientRect();
    const k = s.width / stage.offsetWidth;
    const at = (el, fx = 0.55, fy = 0.6) => {
      const r = el.getBoundingClientRect();
      return { x: (r.left - s.left + r.width * fx) / k, y: (r.top - s.top + r.height * fy) / k };
    };
    const sheet = $('sheet');
    sheet.style.transform = 'none';
    const slider = $('slider').getBoundingClientRect();
    P = {
      rest: { x: 850, y: 862 },
      newTask: at($('btn-new')),
      toggle: at($('toggle'), 0.3, 0.55),
      save: at($('btn-save')),
      share: at($('btn-share')),
      copy: at($('btn-copy')),
      done: at($('btn-done'), 0.5, 0.55),
      sliderX: (slider.left - s.left) / k,
      sliderW: slider.width / k,
      sliderY: (slider.top - s.top + slider.height / 2) / k,
      checkX: WIN.x + 16 + 18 + 17,
      rowX: WIN.x + 520,
    };
    sheet.style.transform = '';
  }

  // ------------------------------------------------------------ the slider drag
  const knobAt = (t) => 3 * sine(prog(t, T.slideFrom + 0.12, T.slideTo));
  function tickTimes() {
    const out = [];
    let last = 0;
    for (let t = T.slideFrom; t <= T.slideTo + 0.05; t += 0.001) {
      const step = Math.round(knobAt(t));
      if (step !== last) { out.push(+t.toFixed(3)); last = step; }
    }
    return out;
  }

  // ------------------------------------------------------------ the row order
  // Before the pop: write, record, mix. After it the new row sits on top.
  // The drag moves mix from the bottom to the top.
  function dragY(t) {
    return lerp(rowY(3), rowY(0), easeInOut(prog(t, T.dragFrom + 0.15, T.dragTo)));
  }
  function rowTop(id, t) {
    if (t >= T.reset) t = 0;
    const base = { new: 0, write: 1, record: 2, mix: 3 }[id];
    if (t < T.pop) {
      if (id === 'new') return rowY(0);
      return rowY(base - 1);
    }
    if (t < T.dragFrom) {
      if (id === 'new') return rowY(0);
      return lerp(rowY(base - 1), rowY(base), easeOut(prog(t, T.newTask + 0.1, T.pop + 0.15)));
    }
    if (id === 'mix') return dragY(t);
    // The others slide down as the dragged row passes their middle.
    const c = dragY(t) + 36;
    const mid = rowY(base) + 36;
    const s = sine(prog(c, mid + 40, mid - 30) );
    return lerp(rowY(base), rowY(base + 1), t >= T.dragTo ? 1 : s);
  }

  // ------------------------------------------------------------ events and cursor path
  const EVENTS = [];
  const MOVES = [];
  const PRESSES = [];
  let cursor = null;

  function build() {
    EVENTS.length = MOVES.length = PRESSES.length = 0;
    cursor = { ...P.rest };
    const event = (t, type, at) => EVENTS.push({ t, type, x: at.x, y: at.y });
    const goTo = (t, to, lead = 0.62) => {
      MOVES.push({ t0: t - lead, t1: t - 0.06, from: { ...cursor }, to: { ...to } });
      cursor = { ...to };
    };
    const click = (t, to, type, len) => {
      goTo(t, to);
      PRESSES.push([t, t + (len || 0.16)]);
      event(t, type, to);
    };

    click(T.newTask, P.newTask, 'click');
    event(T.pop, 'pop', { x: WIN.x + 290, y: rowY(0) + 100 });
    click(T.remind, P.toggle, 'toggle');
    click(T.saveEmpty, P.save, 'error');

    const knob = (t) => ({ x: P.sliderX + (knobAt(t) / 4) * P.sliderW + 4, y: P.sliderY + 6 });
    goTo(T.slideFrom, knob(T.slideFrom));
    PRESSES.push([T.slideFrom, T.slideTo + 0.08]);
    MOVES.push({ t0: T.slideFrom, t1: T.slideTo, path: knob });
    for (const t of tickTimes()) event(t, 'tick', knob(t));
    cursor = knob(T.slideTo);

    click(T.save, P.save, 'click');
    click(T.checkWrite, { x: P.checkX, y: rowY(1) + 38 }, 'tap');

    const grab = (t) => ({ x: P.rowX, y: dragY(t) + 40 });
    goTo(T.dragFrom, grab(T.dragFrom));
    PRESSES.push([T.dragFrom, T.drop]);
    MOVES.push({ t0: T.dragFrom, t1: T.dragTo, path: grab });
    event(T.drop, 'thud', grab(T.dragTo));
    cursor = grab(T.dragTo);

    click(T.share, P.share, 'swoosh-up');
    click(T.copy, P.copy, 'chime');
    click(T.done, P.done, 'whoosh');
    click(T.checkRecord, { x: P.checkX, y: rowY(3) + 38 }, 'tap');
    goTo(T.rest + 0.8, P.rest, 0.8);
    EVENTS.sort((a, b) => a.t - b.t);
  }

  function pointerAt(t) {
    let at = { ...P.rest };
    for (const m of MOVES) {
      if (t < m.t0) break;
      if (m.path) at = m.path(clamp(t, m.t0, m.t1));
      else at = { x: lerp(m.from.x, m.to.x, easeInOut(prog(t, m.t0, m.t1))), y: lerp(m.from.y, m.to.y, easeInOut(prog(t, m.t0, m.t1))) };
    }
    const down = PRESSES.some(([a, b]) => t >= a && t < b);
    return { ...at, down };
  }

  // ------------------------------------------------------------ dithered visualiser
  // A brightness field built from the score's spectrum (lows at the outer
  // edges, highs toward the middle, rising from the bottom and, shorter, from
  // the top), two glows that swell with loudness and a ripple from every
  // sound, ordered-dithered with an 8 × 8 Bayer matrix into square dots.
  const CELL = 6;
  const VCOLS = 1080 / CELL;
  const VROWS = Math.ceil(940 / CELL);
  const BAYER = [
    [0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26],
    [12, 44, 4, 36, 14, 46, 6, 38], [60, 28, 52, 20, 62, 30, 54, 22],
    [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
    [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21],
  ].map((row) => row.map((v) => (v + 0.5) / 64));
  const RAMP = ['#17204a', '#1f3c94', '#0b72d6', '#2ea6ff', '#a8dcff'];
  let SPEC = null;
  window.setSpectrum = (data) => { SPEC = data; };

  function spectrum(t) {
    if (SPEC) {
      const k = clamp(Math.round(t * SPEC.fps), 0, SPEC.frames.length - 1);
      return { bands: SPEC.frames[k].map((v) => v / 100), level: SPEC.level[k] / 100 };
    }
    // No spectrum file: a gentle pulse on the beat, so the page still moves.
    const BEAT = 60 / segmentAt(t).bpm;
    const pulse = Math.exp(-((t % BEAT) / BEAT) * 4);
    return {
      bands: Array.from({ length: 24 }, (_, i) => clamp(0.35 + 0.15 * Math.sin(t * 1.3 + i * 0.7) + 0.35 * pulse * (1 - i / 24))),
      level: 0.35 + 0.4 * pulse,
    };
  }

  const viz = $('viz');
  const vctx = viz.getContext('2d');
  function drawViz(t) {
    const dpr = window.devicePixelRatio || 1;
    if (viz.width !== 1080 * dpr) { viz.width = 1080 * dpr; viz.height = 940 * dpr; }
    vctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    vctx.clearRect(0, 0, 1080, 940);

    const { bands, level } = spectrum(t);
    const nb = bands.length;
    const columns = new Float32Array(VCOLS * 2);
    for (let c = 0; c < VCOLS; c++) {
      const x = (c + 0.5) * CELL;
      const u = (Math.min(x, 1080 - x) / 540) * (nb - 1);
      const i = Math.floor(u);
      const v = lerp(bands[i], bands[Math.min(nb - 1, i + 1)], u - i);
      columns[c * 2] = 30 + 430 * v ** 1.35;          // from the bottom
      columns[c * 2 + 1] = 14 + 210 * v ** 1.5;       // from the top
    }
    const glows = [
      { x: 150 + 70 * Math.sin(t * 0.31), y: 170 + 50 * Math.cos(t * 0.27), r: 190, a: 0.05 + 0.22 * level },
      { x: 940 + 60 * Math.cos(t * 0.23), y: 790 + 50 * Math.sin(t * 0.29), r: 210, a: 0.05 + 0.22 * level },
    ];
    const ripples = [];
    const tl = t % PERIOD;
    for (const e of EVENTS) {
      const a = tl - e.t;
      if (a >= 0 && a < 1.5) ripples.push({ x: e.x, y: e.y, r: 40 + 720 * easeOut(a / 1.5), k: 0.6 * (1 - a / 1.5) });
    }

    const paths = RAMP.map(() => new Path2D());
    const L = RAMP.length;
    for (let r = 0; r < VROWS; r++) {
      const y = (r + 0.5) * CELL;
      const brow = BAYER[r % 8];
      for (let c = 0; c < VCOLS; c++) {
        const x = (c + 0.5) * CELL;
        let I = 0.02;
        const hb = columns[c * 2];
        const fromBottom = 940 - y;
        if (fromBottom < hb) I += 0.08 + 0.5 * (fromBottom / hb) ** 2.6;
        if (Math.abs(fromBottom - hb) < 5) I += 0.55;   // a bright line along the top of each column
        const ht = columns[c * 2 + 1];
        if (y < ht) I += 0.06 + 0.45 * (y / ht) ** 2.6;
        if (Math.abs(y - ht) < 5) I += 0.45;
        for (const g of glows) {
          const dx = x - g.x;
          const dy = y - g.y;
          I += g.a * Math.exp(-(dx * dx + dy * dy) / (2 * g.r * g.r));
        }
        for (const p of ripples) {
          const d = Math.hypot(x - p.x, y - p.y) - p.r;
          if (d > -80 && d < 80) I += p.k * Math.exp(-((d / 16) ** 2));
        }
        const q = Math.min(L, Math.floor(clamp(I) * L + brow[c % 8]));
        if (q > 0) paths[q - 1].rect(c * CELL + 0.75, r * CELL + 0.75, CELL - 1.5, CELL - 1.5);
      }
    }
    paths.forEach((path, i) => { vctx.fillStyle = RAMP[i]; vctx.fill(path); });
  }

  // ------------------------------------------------------------ chips and log
  const SPEAKER = '<svg viewBox="0 0 20 20"><path d="M3 7.5h3l4-3.5v12l-4-3.5H3z" fill="#fff"/><path d="M13 7a4 4 0 0 1 0 6M15.2 4.8a7 7 0 0 1 0 10.4" fill="none" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/></svg>';
  const chipEls = [];
  const logEls = [];
  function chip(i) {
    if (!chipEls[i]) {
      const el = document.createElement('div');
      el.className = 'chip';
      $('chips').append(el);
      chipEls[i] = el;
    }
    return chipEls[i];
  }
  function logEntry(i) {
    if (!logEls[i]) {
      const el = document.createElement('div');
      el.className = 'entry';
      el.innerHTML = '<time></time><span></span><em></em>';
      $('log').append(el);
      logEls[i] = el;
    }
    return logEls[i];
  }
  const stamp = (t) => `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, '0')}`;

  // ------------------------------------------------------------ render
  function render(time) {
    const song = ((time % DURATION) + DURATION) % DURATION;   // position in the soundtrack
    drawViz(song);
    const t = song % PERIOD;                                // position in this run of the app
    const live = t < T.reset ? t : -1;               // after the reset the app is back to its first state

    // Content fades out and back in around the reset.
    $('content').style.opacity = t < T.fadeOut ? 1 : t < T.reset ? 1 - easeIn(prog(t, T.fadeOut, T.reset)) : easeOut(prog(t, T.reset, T.fadeIn));

    // Rows
    for (const row of ROWS) {
      const el = row.el;
      let y = rowTop(row.id, t);
      let scale = 1;
      let opacity = 1;
      let shadow = 0;
      if (row.id === 'new') {
        if (live < T.pop) opacity = 0;
        else {
          const p = prog(live, T.pop, T.pop + 0.45);
          scale = lerp(0.6, 1, back(p, 2.2));
          opacity = easeOut(prog(live, T.pop, T.pop + 0.12));
        }
      }
      if (row.id === 'mix' && live >= T.dragFrom) {
        const lift = live < T.drop ? easeOut(prog(live, T.dragFrom, T.dragFrom + 0.15)) : 1 - easeOut(prog(live, T.drop, T.drop + 0.22));
        scale = 1 + 0.03 * lift;
        shadow = lift;
        el.style.zIndex = 2;
      } else el.style.zIndex = 1;
      el.style.top = `${y - ROW_TOP}px`;
      el.style.transform = `scale(${scale})`;
      el.style.opacity = opacity;
      el.style.boxShadow = shadow ? `0 ${14 * shadow}px ${34 * shadow}px rgba(20,22,27,${0.18 * shadow}), 0 0 0 1px rgba(20,22,27,${0.06 * shadow})` : 'none';

      const doneAt = row.id === 'write' ? T.checkWrite : row.id === 'record' ? T.checkRecord : Infinity;
      const d = live >= doneAt ? prog(live, doneAt, doneAt + 0.28) : 0;
      row.fill.style.transform = `scale(${d ? back(clamp(d * 1.4), 2) : 0})`;
      row.tick.style.opacity = clamp(d * 2 - 0.4);
      row.strike.style.width = `${easeOut(prog(d, 0.2, 1)) * 100}%`;
      row.text.style.color = d ? `rgba(20,22,27,${lerp(1, 0.4, d)})` : '';
    }

    // Toggle
    const on = live >= T.remind ? easeOut(prog(live, T.remind, T.remind + 0.24)) : 0;
    $('toggle').firstElementChild.style.transform = `translateX(${28 * on}px)`;
    $('toggle').style.background = on ? `rgb(${lerp(217, 13, on)},${lerp(219, 153, on)},${lerp(224, 255, on)})` : '';

    // Slider
    const k = live >= T.slideFrom ? knobAt(live) : 0;
    $('knob').style.left = `${(k / 4) * 100}%`;
    $('knob').style.transform = `scale(${live >= T.slideFrom && live < T.slideTo + 0.08 ? 1.12 : 1})`;
    $('slider-fill').style.width = `${(k / 4) * 100}%`;
    document.querySelectorAll('.slider .steps i').forEach((dot, i) => { dot.style.background = i <= k + 0.02 ? '#fff' : ''; });
    $('prio-label').textContent = PRIORITIES[Math.round(k)];
    const warn = live >= T.saveEmpty ? 1 - prog(live, T.saveEmpty + 0.6, T.saveEmpty + 1.4) : 0;
    $('slider').querySelector('.track').style.boxShadow = warn > 0 ? `0 0 0 ${3 * warn}px rgba(229,72,77,${warn})` : 'none';

    // Buttons
    const squash = (el, ats) => {
      const p = Math.max(0, ...ats.map((a) => press(live, a)));
      return `scale(${1 - 0.05 * p})`;
    };
    $('btn-new').style.transform = squash($('btn-new'), [T.newTask]);
    $('btn-share').style.transform = squash($('btn-share'), [T.share]);
    const se = live - T.saveEmpty;
    const shake = se >= 0 && se < 0.6 ? 9 * Math.sin(se * Math.PI * 2 * 9) * Math.exp(-se * 6) : 0;
    $('btn-save').style.transform = `translateX(${shake}px) ${squash($('btn-save'), [T.save])}`;

    // Footer hint
    const hint = $('hint');
    if (live >= T.saveEmpty && live < T.slideFrom + 0.4) {
      hint.className = 'hint err';
      hint.textContent = 'Choose a priority first';
      hint.style.opacity = prog(live, T.saveEmpty + 0.04, T.saveEmpty + 0.18) * (1 - prog(live, T.slideFrom + 0.1, T.slideFrom + 0.4));
    } else if (live >= T.save && live < T.save + 1.8) {
      hint.className = 'hint ok';
      hint.textContent = '✓ Saved';
      hint.style.opacity = prog(live, T.save + 0.04, T.save + 0.18) * (1 - prog(live, T.save + 1.5, T.save + 1.8));
    } else hint.style.opacity = 0;

    // Share sheet
    let o = 0;
    if (live >= T.share && live < T.done) o = back(prog(live, T.share + 0.04, T.share + 0.5), 0.9);
    else if (live >= T.done) o = 1 - easeIn(prog(live, T.done + 0.03, T.done + 0.36));
    $('sheet').style.transform = `translateY(${(1 - o) * 110}%)`;
    $('dim').style.opacity = clamp(o);
    const copied = live >= T.copy + 0.03;
    const copy = $('btn-copy');
    copy.textContent = copied ? 'Copied ✓' : 'Copy link';
    copy.style.transform = `scale(${1 - 0.05 * press(live, T.copy)})`;
    $('btn-done').style.transform = `scale(${1 - 0.04 * press(live, T.done)})`;

    // Pointer
    const ptr = pointerAt(t);
    $('pointer').style.transform = `translate(${ptr.x}px, ${ptr.y}px)`;
    $('pointer').firstElementChild.style.transform = `scale(${ptr.down ? 0.88 : 1})`;

    // Sound chips, rising from each event
    let c = 0;
    for (const e of EVENTS) {
      const a = t - e.t;
      if (a < 0 || a > 0.95) continue;
      const el = chip(c++);
      el.innerHTML = `${SPEAKER}${e.type}`;
      el.style.display = '';
      el.style.left = `${e.x + 26}px`;
      el.style.top = `${e.y - 74 - 30 * easeOut(clamp(a / 0.95))}px`;
      el.style.opacity = prog(a, 0, 0.08) * (1 - prog(a, 0.6, 0.95));
      el.style.transform = `scale(${lerp(0.85, 1, back(prog(a, 0, 0.25)))})`;
    }
    for (; c < chipEls.length; c++) chipEls[c].style.display = 'none';

    // Panel: the mood now playing, its chords and its beat
    const seg = segmentAt(song);
    const BEAT = 60 / seg.bpm;
    const SPAN = BEAT * 4 * seg.bars_per_chord;
    const local = song - seg.start + seg.from;            // position in this mood's own score
    $('mood').textContent = `${seg.name} · ${seg.key} · ${seg.bpm} BPM`;
    [...$('moods').children].forEach((el) => { el.className = el.textContent === seg.name ? 'on' : ''; });
    const chordNow = Math.floor(local / SPAN) % seg.chords.length;
    const inChord = (local % SPAN) / SPAN;
    [...$('chords').children].forEach((el, i) => {
      const active = chordNow === i;
      el.firstElementChild.textContent = seg.chords[i] || '';
      el.style.background = active ? '#1d2638' : '';
      el.style.color = active ? '#fff' : '';
      el.lastElementChild.style.width = active ? `${inChord * 100}%` : '0';
    });
    const beat = Math.floor(local / BEAT);
    const glow = Math.exp(-(local - beat * BEAT) * 4.5);
    [...$('beats').children].forEach((el, i) => {
      const g = beat % 4 === i ? glow : 0;
      el.style.background = `rgb(${lerp(42, 13, g)},${lerp(44, 153, g)},${lerp(51, 255, g)})`;
      el.style.transform = `scale(${1 + 0.25 * g})`;
    });

    // Panel: the last three sounds, newest on top
    const past = t >= T.reset ? [] : EVENTS.filter((e) => e.t <= t);
    const logFade = 1 - easeIn(prog(t, T.fadeOut, T.reset));
    const newest = past.length ? past[past.length - 1] : null;
    const slide = newest ? easeOut(clamp((t - newest.t) / 0.25)) : 1;
    for (let j = 0; j < 4; j++) {
      const el = logEntry(j);
      const e = past[past.length - 1 - j];
      if (!e) { el.style.display = 'none'; continue; }
      el.style.display = '';
      el.children[0].textContent = stamp(e.t + Math.floor(song / PERIOD) * PERIOD);
      el.children[1].textContent = SOUND[e.type];
      el.children[2].textContent = e.type;
      const y = j * 64 - (1 - slide) * 64;
      el.style.top = `${j === 0 ? -16 * (1 - slide) : y}px`;
      el.style.opacity = (j === 0 ? slide : j === 3 ? 1 - slide : 1) * logFade;
      const flash = j === 0 ? Math.exp(-(t - e.t) * 2.5) : 0;
      el.style.background = `rgb(${lerp(23, 16, flash)},${lerp(24, 50, flash)},${lerp(29, 90, flash)})`;
    }
  }

  // ------------------------------------------------------------ start
  function cues() {
    const out = [];
    for (let k = 0; k * PERIOD < DURATION - 1e-6; k++) {
      for (const e of EVENTS) out.push({ t: +(e.t + k * PERIOD).toFixed(3), type: e.type, pan: +clamp((e.x - 540) / 540 * 0.6, -0.6, 0.6).toFixed(2) });
    }
    return out;
  }

  function fit() {
    if (exporting) return;
    const k = Math.min(innerWidth / 1080, innerHeight / 1440);
    stage.style.transform = `translate(-50%, -50%) scale(${k})`;
  }

  window.demoReady = document.fonts.ready.then(() => {
    fit();
    measure();
    build();
    setSegments(SEGMENTS);
    window.render = render;
    if (exporting) return render(0);
    // The soundtrack's plan and spectrum, if they have been rendered (tools/make-video.mjs writes them).
    const load = (file, use) => fetch(`../media/${file}`).then((r) => r.json()).then(use).catch(() => {});
    return load('segments.json', setSegments).then(() => load('spectrum.json', window.setSpectrum)).then(play);
  });

  function play() {
    const fixed = new URLSearchParams(location.search).get('t');
    if (fixed !== null) return render(Number(fixed));
    const start = performance.now();
    const frame = (now) => { render((now - start) / 1000); requestAnimationFrame(frame); };
    requestAnimationFrame(frame);
  }
  addEventListener('resize', fit);
})();
