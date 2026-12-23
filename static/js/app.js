/* ============================================================
   AIRECRUIT ??? HIGH MOTION LAYER
   cursor glow ?? aurora parallax ?? particles ?? scroll reveals
   counters ?? rings ?? magnetic buttons ?? tilt ?? toasts ?? confetti
   ============================================================ */
(function () {
  "use strict";

  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- 1. Cursor glow (smooth lerp) ---------- */
  const glow = document.querySelector(".cursor-glow");
  if (glow && !reduce) {
    let tx = innerWidth / 2, ty = innerHeight / 2, x = tx, y = ty;
    window.addEventListener("mousemove", (e) => { tx = e.clientX; ty = e.clientY; });
    (function loop() {
      x += (tx - x) * 0.12;
      y += (ty - y) * 0.12;
      glow.style.left = x + "px";
      glow.style.top = y + "px";
      requestAnimationFrame(loop);
    })();
  }

  /* ---------- 2. Aurora parallax ---------- */
  const blobs = [...document.querySelectorAll(".aurora .blob")];
  if (blobs.length && !reduce) {
    window.addEventListener("mousemove", (e) => {
      const nx = e.clientX / innerWidth - 0.5;
      const ny = e.clientY / innerHeight - 0.5;
      blobs.forEach((b, i) => {
        const d = (i + 1) * 16;
        b.style.translate = nx * d + "px " + ny * d + "px";
      });
    });
  }

  /* ---------- 3. Particle field ---------- */
  const canvas = document.getElementById("particles");
  if (canvas && !reduce) {
    const ctx = canvas.getContext("2d");
    let W, H, parts = [];
    const resize = () => { W = canvas.width = innerWidth; H = canvas.height = innerHeight; };
    resize();
    window.addEventListener("resize", resize);
    const N = Math.min(70, Math.max(24, Math.floor(innerWidth / 24)));
    const colors = ["139,92,246", "34,211,238", "244,114,182"];
    for (let i = 0; i < N; i++) {
      parts.push({
        x: Math.random() * W, y: Math.random() * H,
        r: Math.random() * 2 + 0.6,
        s: Math.random() * 0.35 + 0.08,
        o: Math.random() * 0.5 + 0.15,
        c: colors[i % colors.length],
        ph: Math.random() * Math.PI * 2
      });
    }
    (function tick() {
      ctx.clearRect(0, 0, W, H);
      for (const p of parts) {
        p.y -= p.s;
        p.ph += 0.02;
        if (p.y < -10) { p.y = H + 10; p.x = Math.random() * W; }
        const tw = 0.5 + 0.5 * Math.sin(p.ph);
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(" + p.c + "," + (p.o * tw).toFixed(3) + ")";
        ctx.fill();
      }
      requestAnimationFrame(tick);
    })();
  }

  /* ---------- 4. Reveal ?? counters ?? bars ?? rings ---------- */
  const easeOut = (t) => 1 - Math.pow(1 - t, 3);

  function animateCount(el) {
    const raw = parseFloat(el.dataset.count);
    if (isNaN(raw)) return;
    const decimals = parseInt(el.dataset.decimals || "0", 10);
    const dur = 1300;
    const start = performance.now();
    (function step(now) {
      const t = Math.min(1, (now - start) / dur);
      el.textContent = (raw * easeOut(t)).toFixed(decimals);
      if (t < 1) requestAnimationFrame(step);
    })(start);
  }

  function fillBar(el) {
    const v = parseFloat(el.dataset.fill);
    if (!isNaN(v)) el.style.width = v + "%";
  }

  function drawRing(el) {
    const fg = el.querySelector(".ring-fg");
    if (!fg) return;
    const v = Math.max(0, Math.min(100, parseFloat(el.dataset.ring) || 0));
    const circ = el.classList.contains("mini-ring") ? 138.2 : 439.82;
    const dur = 1500;
    const start = performance.now();
    (function step(now) {
      const t = Math.min(1, (now - start) / dur);
      fg.style.strokeDashoffset = circ * (1 - (v / 100) * easeOut(t));
      if (t < 1) requestAnimationFrame(step);
    })(start);
  }

  function reveal(el) {
    if (el.classList.contains("reveal")) el.classList.add("in");
    if (el.dataset.count !== undefined) animateCount(el);
    if (el.dataset.fill !== undefined) fillBar(el);
    if (el.dataset.ring !== undefined) drawRing(el);
  }

  const targets = document.querySelectorAll(".reveal, [data-count], [data-fill], [data-ring]");
  if ("IntersectionObserver" in window && !reduce) {
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) {
        if (!e.isIntersecting) continue;
        reveal(e.target);
        io.unobserve(e.target);
      }
    }, { threshold: 0.18, rootMargin: "0px 0px -6% 0px" });
    targets.forEach((t) => io.observe(t));
  } else {
    targets.forEach(reveal);
  }

  /* ---------- 5. Magnetic buttons ---------- */
  if (!reduce) {
    [...document.querySelectorAll(".magnetic")].forEach((m) => {
      m.addEventListener("mousemove", (e) => {
        const r = m.getBoundingClientRect();
        const dx = e.clientX - (r.left + r.width / 2);
        const dy = e.clientY - (r.top + r.height / 2);
        m.style.transform = "translate(" + dx * 0.16 + "px," + dy * 0.24 + "px)";
      });
      m.addEventListener("mouseleave", () => { m.style.transform = ""; });
    });
  }

  /* ---------- 6. Tilt cards ---------- */
  if (!reduce) {
    [...document.querySelectorAll(".tilt")].forEach((t) => {
      t.addEventListener("mousemove", (e) => {
        const r = t.getBoundingClientRect();
        const rx = (e.clientY - r.top) / r.height - 0.5;
        const ry = (e.clientX - r.left) / r.width - 0.5;
        t.style.transform =
          "perspective(900px) rotateX(" + (-rx * 5).toFixed(2) + "deg) rotateY(" +
          (ry * 5).toFixed(2) + "deg) translateY(-4px)";
      });
      t.addEventListener("mouseleave", () => { t.style.transform = ""; });
    });
  }

  /* ---------- 7. Flash toasts ---------- */
  [...document.querySelectorAll(".toast")].forEach((t) => {
    requestAnimationFrame(() => t.classList.add("show"));
    const close = () => {
      t.classList.add("hide");
      setTimeout(() => t.remove(), 520);
    };
    const btn = t.querySelector(".toast-close");
    if (btn) btn.addEventListener("click", close);
    setTimeout(close, 4600);
  });

  /* ---------- 8. Nav shrink on scroll ---------- */
  const nav = document.querySelector(".glass-nav");
  if (nav) {
    const onScroll = () => nav.classList.toggle("nav-scrolled", scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  /* ---------- 9. Rotating hero words ---------- */
  const rot = document.querySelector("[data-words]");
  if (rot && !reduce) {
    const words = rot.dataset.words.split("|");
    let i = 0;
    setInterval(() => {
      rot.style.opacity = 0;
      setTimeout(() => {
        i = (i + 1) % words.length;
        rot.textContent = words[i];
        rot.style.opacity = 1;
      }, 320);
    }, 2500);
  }

  /* ---------- 10. Confetti ---------- */
  function confetti(duration) {
    if (reduce) return;
    const colors = ["#8b5cf6", "#a78bfa", "#4ade80", "#fbbf24", "#7c3aed"];
    const N = 90;
    for (let i = 0; i < N; i++) {
      const c = document.createElement("span");
      c.className = "confetti-piece";
      const size = 6 + Math.random() * 8;
      c.style.cssText =
        "left:" + Math.random() * 100 + "vw;width:" + size + "px;height:" +
        (size * (0.5 + Math.random())).toFixed(1) + "px;background:" +
        colors[i % colors.length] + ";animation-duration:" +
        (1.6 + Math.random() * 1.6).toFixed(2) + "s;animation-delay:" +
        (Math.random() * 0.5).toFixed(2) + "s;opacity:" + (0.7 + Math.random() * 0.3).toFixed(2);
      document.body.appendChild(c);
      setTimeout(() => c.remove(), duration + 900);
    }
  }
  if (document.querySelector(".verdict.qualified")) setTimeout(() => confetti(2600), 700);

  /* ---------- 11. Landing section nav (scrollspy) ---------- */
  const secNav = document.querySelector(".sec-nav");
  if (secNav) {
    const links = [...secNav.querySelectorAll("a")];
    const anchors = [];
    links.forEach((a) => {
      const id = (a.getAttribute("href") || "").replace("#", "");
      const sec = document.getElementById(id);
      if (sec) anchors.push({ id, link: a, sec });
    });
    const spy = () => {
      if (!anchors.length) return;
      const probe = scrollY + 150;
      let current = anchors[0].id;
      for (const a of anchors) {
        const top = a.sec.getBoundingClientRect().top + scrollY;
        if (top <= probe) current = a.id;
      }
      links.forEach((l) => l.classList.toggle("active", l.getAttribute("href") === "#" + current));
    };
    spy();
    window.addEventListener("scroll", spy, { passive: true });
  }

  /* ---------- 12. Back to top ---------- */
  const backTop = document.getElementById("backTop");
  if (backTop) {
    const onScroll = () => backTop.classList.toggle("show", scrollY > 640);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    backTop.addEventListener("click", () => window.scrollTo({ top: 0, behavior: reduce ? "auto" : "smooth" }));
  }
})();