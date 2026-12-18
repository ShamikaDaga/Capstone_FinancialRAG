/**
 * DotSphere: a rotating globe of particles (the circular dot graphic), drawn on a canvas.
 *  - idle:     slow rotation, brighter at the poles and rim, follows the pointer slightly
 *  - thinking: faster spin, radial ripple, cooler blue tint (used as the processing indicator)
 * Scales with its container (ResizeObserver + devicePixelRatio), pauses off-screen or in a hidden tab,
 * and renders a still frame for prefers-reduced-motion.
 */
const BUCKETS = 6;

// The rotating ball of dots. It is only for the look and spins faster while an answer loads.
export class DotSphere {
  /**
   * @param {HTMLElement} host   element the canvas fills
   * @param {{points?:number, radius?:number, dotScale?:number, interactive?:boolean, mode?:"idle"|"thinking"}} opts
   */
  constructor(host, { points = 2600, radius = 0.42, dotScale = 1, interactive = true, mode = "idle" } = {}) {
    this.host = host;
    this.n = points;
    this.radius = radius;
    this.dotScale = dotScale;
    this.mode = mode;
    this.k = mode === "thinking" ? 1 : 0; // eased 0..1 blend between idle and thinking
    this.angle = Math.random() * Math.PI * 2;
    this.tiltTarget = 0.38;
    this.tilt = 0.38;
    this.yawNudge = 0;
    this.visible = true;
    this.reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    this.canvas = document.createElement("canvas");
    this.canvas.className = "dot-sphere";
    this.canvas.setAttribute("aria-hidden", "true");
    host.append(this.canvas);
    this.ctx = this.canvas.getContext("2d");

    // Fibonacci lattice gives an even spread; a little jitter keeps it organic like the reference.
    this.pts = new Float32Array(this.n * 3);
    this.rnd = new Float32Array(this.n);
    this.bucket = new Uint8Array(this.n);
    this.sx = new Float32Array(this.n); this.sy = new Float32Array(this.n); this.sz = new Float32Array(this.n);
    const golden = Math.PI * (3 - Math.sqrt(5));
    for (let i = 0; i < this.n; i++) {
      const y = 1 - (i / (this.n - 1)) * 2;
      const r = Math.sqrt(Math.max(0, 1 - y * y));
      const th = golden * i + (Math.random() - 0.5) * 0.35;
      this.pts[i * 3] = Math.cos(th) * r;
      this.pts[i * 3 + 1] = y + (Math.random() - 0.5) * 0.015;
      this.pts[i * 3 + 2] = Math.sin(th) * r;
      this.rnd[i] = Math.random();
    }

    this.ro = new ResizeObserver(() => this.resize());
    this.ro.observe(host);
    this.io = new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; this.kick(); });
    this.io.observe(host);
    this.onVis = () => this.kick();
    document.addEventListener("visibilitychange", this.onVis);

    if (interactive) {
      this.onMove = (e) => {
        const r = host.getBoundingClientRect();
        const nx = ((e.clientX - r.left) / Math.max(1, r.width) - 0.5) * 2;
        const ny = ((e.clientY - r.top) / Math.max(1, r.height) - 0.5) * 2;
        this.tiltTarget = 0.38 + Math.max(-1, Math.min(1, ny)) * 0.22;
        this.yawNudge = Math.max(-1, Math.min(1, nx)) * 0.6;
      };
      window.addEventListener("pointermove", this.onMove, { passive: true });
    }

    this.resize();
    this.last = performance.now();
    this.raf = 0;
    this.kick();
  }

  setMode(mode) { this.mode = mode; this.kick(); }

  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(1, this.host.clientWidth), h = Math.max(1, this.host.clientHeight);
    this.canvas.width = Math.round(w * dpr);
    this.canvas.height = Math.round(h * dpr);
    this.dpr = dpr; this.w = w; this.h = h;
    if (this.reduced || !this.raf) this.draw(0);
  }

  kick() {
    if (this.raf || this.destroyed) return;
    if (this.reduced) { this.draw(0); return; }
    this.last = performance.now();
    this.raf = requestAnimationFrame((t) => this.frame(t));
  }

  frame(now) {
    this.raf = 0;
    if (this.destroyed) return;
    if (!this.visible || document.hidden) return; // kick() restarts it
    const dt = Math.min(0.05, (now - this.last) / 1000);
    this.last = now;
    this.draw(dt);
    this.raf = requestAnimationFrame((t) => this.frame(t));
  }

  draw(dt) {
    const { ctx, dpr } = this;
    const target = this.mode === "thinking" ? 1 : 0;
    this.k += (target - this.k) * Math.min(1, dt * 3.5);
    const k = this.k;
    this.angle += dt * (0.22 + k * 1.15) + this.yawNudge * dt * 0.12;
    this.tilt += (this.tiltTarget - this.tilt) * Math.min(1, dt * 3);
    this.time = (this.time || 0) + dt;

    const cx = (this.w / 2) * dpr, cy = (this.h / 2) * dpr;
    const R = Math.min(this.w, this.h) * this.radius * dpr * (1 + k * 0.05 * Math.sin(this.time * 4));
    const cosA = Math.cos(this.angle), sinA = Math.sin(this.angle);
    const cosT = Math.cos(this.tilt), sinT = Math.sin(this.tilt);
    const base = Math.max(0.6, Math.min(this.w, this.h) / 380) * this.dotScale * dpr;

    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);

    // Cool the white dots toward blue when thinking.
    const r = Math.round(236 - 70 * k), g = Math.round(244 - 36 * k);
    const { pts, sx, sy, sz, bucket: bk } = this;

    for (let i = 0; i < this.n; i++) {
      let x = pts[i * 3], y = pts[i * 3 + 1], z = pts[i * 3 + 2];
      if (k > 0.01) { // ripple travelling along latitude while thinking
        const wave = 1 + k * 0.07 * Math.sin(y * 7 - this.time * 5 + this.rnd[i] * 1.2);
        x *= wave; y *= wave; z *= wave;
      }
      const x2 = x * cosA + z * sinA;
      const z2 = -x * sinA + z * cosA;
      const y3 = y * cosT - z2 * sinT;
      const z3 = y * sinT + z2 * cosT;
      const depth = (z3 + 1) / 2; // 0 back .. 1 front
      const persp = 1 / (1.35 - depth * 0.35);
      sx[i] = cx + x2 * R * persp;
      sy[i] = cy + y3 * R * persp;
      const pole = Math.pow(Math.abs(y), 3);
      const twinkle = 0.85 + 0.15 * Math.sin(this.time * 2 + this.rnd[i] * 40);
      const a = Math.min(1, (0.12 + 0.88 * Math.pow(depth, 1.6) + pole * 0.35) * twinkle);
      bk[i] = Math.min(BUCKETS - 1, Math.floor(a * BUCKETS));
      sz[i] = base * (0.55 + depth * 0.95 + pole * 0.35 + this.rnd[i] * 0.3);
    }

    for (let b = 0; b < BUCKETS; b++) {
      ctx.globalAlpha = (b + 0.7) / BUCKETS;
      ctx.fillStyle = `rgb(${r},${g},${b === BUCKETS - 1 ? 255 : 246})`;
      for (let i = 0; i < this.n; i++) {
        if (bk[i] !== b) continue;
        const s = sz[i];
        ctx.fillRect(sx[i] - s / 2, sy[i] - s / 2, s, s);
      }
    }
    ctx.globalAlpha = 1;
  }

  destroy() {
    this.destroyed = true;
    cancelAnimationFrame(this.raf);
    this.ro.disconnect(); this.io.disconnect();
    document.removeEventListener("visibilitychange", this.onVis);
    if (this.onMove) window.removeEventListener("pointermove", this.onMove);
    this.canvas.remove();
  }
}
