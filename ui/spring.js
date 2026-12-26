/* Closed-form damped spring for HyperFrames slots. Same maths as _kit/spring.py (tests/test_spring.py checks it).
   Every value is evaluated from t in closed form (no stepping), so any frame renders the same on its own.

   Rules (motion_lint.py enforces them): no CSS transition / animation / @keyframes / cubic-bezier, no GSAP named
   eases, no raw gsap.to/from/fromTo. All motion goes through Spring.to(), which reads its start time, spring preset
   and sound cue from the slot's <script type="application/json" id="motion"> block. Python reads the same block to
   place each synthesized sound on the spring's contact frame, so picture and sound cannot drift apart. */
(function () {
  const PRESETS = {           // stiffness, damping, mass
    snap:   [520, 34, 1],     // chips, labels: 3% overshoot
    pop:    [640, 26, 1],     // logos, nodes: 15% overshoot, 1 rebound
    panel:  [260, 26, 1],     // big panels: 1.4% overshoot
    settle: [180, 27, 1],     // lines, dims, colour: no overshoot
    heavy:  [140, 15, 1],     // full-screen arrivals: 7.6% overshoot
  };
  const EPS = 1e-3;

  function make(k, c, m, v0) {
    m = m || 1; v0 = v0 || 0;
    const w0 = Math.sqrt(k / m), zeta = c / (2 * Math.sqrt(k * m));
    let y, v, duration, contact;
    if (zeta < 1 - 1e-9) {
      const a = zeta * w0, wd = w0 * Math.sqrt(1 - zeta * zeta), B = (v0 - a) / wd;
      y = t => Math.exp(-a * t) * (-Math.cos(wd * t) + B * Math.sin(wd * t));
      v = t => Math.exp(-a * t) * ((a + B * wd) * Math.cos(wd * t) + (wd - a * B) * Math.sin(wd * t));
      duration = Math.log(Math.sqrt(1 + B * B) / EPS) / a;
      contact = Math.atan2(1, B) / wd;
    } else if (zeta <= 1 + 1e-9) {
      const q = v0 - w0;
      y = t => Math.exp(-w0 * t) * (-1 + q * t);
      v = t => Math.exp(-w0 * t) * (q + w0 - w0 * q * t);
    } else {
      const s = Math.sqrt(zeta * zeta - 1), r1 = -w0 * (zeta - s), r2 = -w0 * (zeta + s);
      const C2 = (v0 + r1) / (r2 - r1), C1 = -1 - C2;
      y = t => C1 * Math.exp(r1 * t) + C2 * Math.exp(r2 * t);
      v = t => C1 * r1 * Math.exp(r1 * t) + C2 * r2 * Math.exp(r2 * t);
    }
    if (duration === undefined) {
      let t = 0;
      while (t < 20 && !(Math.abs(y(t)) < EPS && Math.abs(v(t)) < EPS * w0)) t += 1e-3;
      duration = t;
    }
    if (contact === undefined) {
      let lo = 0, hi = duration;
      for (let i = 0; i < 60; i++) { const mid = (lo + hi) / 2; if (1 + y(mid) < 0.98) lo = mid; else hi = mid; }
      contact = hi;
    }
    const x = t => 1 + y(t);
    const ease = p => (p <= 0 ? 0 : p >= 1 ? 1 : x(p * duration));
    return { k, c, m, v0, w0, zeta, x, v, duration, contact, ease };
  }

  function preset(name, v0) {
    const p = PRESETS[name];
    if (!p) throw new Error("unknown spring preset " + name);
    return make(p[0], p[1], p[2], v0);
  }

  let CUES = null;
  function cues() {
    if (!CUES) {
      const el = document.getElementById("motion");
      if (!el) throw new Error('slot needs <script type="application/json" id="motion">');
      CUES = {};
      for (const c of JSON.parse(el.textContent).cues) {
        if (CUES[c.id]) throw new Error("duplicate cue id " + c.id);
        CUES[c.id] = c;
      }
    }
    return CUES;
  }

  /* Spring.to(tl, target, {prop: [from, to], ...}, cueId, opts)
     opts.delay   seconds after the cue time (secondary motion: same cue, later)
     opts.spring  override the cue's preset for this property group (e.g. scale on "pop", y on "panel")
     opts.v0      initial velocity in travels/s (a hand-off from an earlier motion)
     opts.mblur   {travel: px moved, k: blur px per px/s (0.0025), max: px}: motion blur that follows the spring's
                  velocity (closed form), so a fast whip blurs and the landing is sharp  */
  function to(tl, target, props, cueId, opts) {
    opts = opts || {};
    const c = cues()[cueId];
    if (!c) throw new Error("unknown cue " + cueId);
    const s = preset(opts.spring || c.spring, opts.v0);
    const from = {}, dest = {};
    for (const [k, val] of Object.entries(props)) {
      if (Array.isArray(val)) { from[k] = val[0]; dest[k] = val[1]; } else { dest[k] = val; }
    }
    dest.duration = s.duration; dest.ease = s.ease;
    if (opts.mblur) {          // motion blur from the spring's own velocity: blur = k * |speed in px/s|, capped
      const mb = opts.mblur, el = typeof target === "string" ? document.querySelector(target) : target;
      dest.onUpdate = function () {
        const px = Math.abs(s.v(this.time()) * mb.travel);
        el.style.filter = "blur(" + Math.min(mb.max || 22, (mb.k || 0.0025) * px).toFixed(2) + "px)";
      };
    }
    const at = c.t + (opts.delay || 0);
    if ("filter" in dest && !opts.mblur) {   // filters on their own tween with the overshoot clamped: blur 16 -> 0 on a
      const fd = { filter: dest.filter, duration: s.duration, ease: p => Math.max(0, Math.min(1, s.ease(p))) };
      const ff = "filter" in from ? { filter: from.filter } : null;   // bouncy spring passed blur(-0.4px), which the
      delete dest.filter; if (ff) delete from.filter;                  // browser drops: a frame kept blur(16px)
      if (ff) tl.fromTo(target, ff, fd, at); else tl.to(target, fd, at);
    }
    if (Object.keys(from).length) tl.fromTo(target, from, dest, at); else tl.to(target, dest, at);
    return { start: at, contact: at + s.contact, end: at + s.duration, spring: s };
  }

  window.Spring = { make, preset, cues, to, PRESETS };
})();
