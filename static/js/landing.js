/* ============================================================
   AIRECRUIT ??? LANDING MOTION ENGINE (landing page only)
   Three.js hero orb ?? GSAP ScrollTrigger reveals ?? ticker
   spotlight cards ?? parallax chips ?? journey progress rail
   All guarded: page degrades to static content if CDNs fail
   or prefers-reduced-motion is set.
   ============================================================ */
(function () {
  "use strict";

  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const hasThree = typeof window.THREE !== "undefined";
  const hasGsap = typeof window.gsap !== "undefined" && typeof window.ScrollTrigger !== "undefined";

  /* ---------- Spotlight feature cards (no library needed) ---------- */
  document.querySelectorAll("[data-spotlight]").forEach((card) => {
    card.addEventListener("pointermove", (e) => {
      const r = card.getBoundingClientRect();
      card.style.setProperty("--mx", (e.clientX - r.left) + "px");
      card.style.setProperty("--my", (e.clientY - r.top) + "px");
    });
  });

  /* ================================================================
     THREE.JS ??? hero orb: wireframe core + particle shell + scroll
     ================================================================ */
  const canvas = document.getElementById("orb-canvas");
  if (canvas && hasThree && !reduce) {
    const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
    camera.position.z = 7.4;

    const group = new THREE.Group();
    scene.add(group);

    const core = new THREE.Mesh(
      new THREE.IcosahedronGeometry(2.05, 1),
      new THREE.MeshBasicMaterial({ color: 0x8b5cf6, wireframe: true, transparent: true, opacity: 0.5 })
    );
    group.add(core);

    const inner = new THREE.Mesh(
      new THREE.IcosahedronGeometry(1.32, 0),
      new THREE.MeshBasicMaterial({ color: 0xa78bfa, wireframe: true, transparent: true, opacity: 0.16 })
    );
    group.add(inner);

    const shellN = 340, shellPos = new Float32Array(shellN * 3);
    for (let i = 0; i < shellN; i++) {
      const r = 2.75 * Math.cbrt(Math.random() * 0.35 + 0.65);
      const th = Math.random() * Math.PI * 2;
      const ph = Math.acos(2 * Math.random() - 1);
      shellPos[i * 3] = r * Math.sin(ph) * Math.cos(th);
      shellPos[i * 3 + 1] = r * Math.sin(ph) * Math.sin(th);
      shellPos[i * 3 + 2] = r * Math.cos(ph);
    }
    const shellGeo = new THREE.BufferGeometry();
    shellGeo.setAttribute("position", new THREE.BufferAttribute(shellPos, 3));
    const shell = new THREE.Points(shellGeo, new THREE.PointsMaterial({
      color: 0x8b5cf6, size: 0.05, transparent: true, opacity: 0.55,
      blending: THREE.AdditiveBlending, depthWrite: false
    }));
    group.add(shell);

    const mouse = { x: 0, y: 0 };
    window.addEventListener("pointermove", (e) => {
      mouse.x = (e.clientX / window.innerWidth) * 2 - 1;
      mouse.y = (e.clientY / window.innerHeight) * 2 - 1;
    }, { passive: true });

    let scrollN = 0;
    window.addEventListener("scroll", () => {
      scrollN = Math.min(1.6, window.scrollY / Math.max(1, window.innerHeight));
    }, { passive: true });

    const resize = () => {
      const w = canvas.clientWidth || canvas.parentElement.clientWidth;
      const h = canvas.clientHeight || w;
      renderer.setSize(w, h, false);
      camera.aspect = w / Math.max(1, h);
      camera.updateProjectionMatrix();
    };
    resize();
    window.addEventListener("resize", resize);

    const clock = new THREE.Clock();
    (function tick() {
      const t = clock.getElapsedTime();
      group.rotation.y = t * 0.12 + mouse.x * 0.35 + scrollN * 1.35;
      group.rotation.x = 0.22 + mouse.y * 0.22 + scrollN * 0.28;
      inner.rotation.y = -t * 0.2;
      inner.rotation.z = t * 0.1;
      shell.rotation.y = t * 0.05;
      camera.position.z = 7.4 + scrollN * 0.9;
      group.position.y = scrollN * 0.8;
      renderer.render(scene, camera);
      requestAnimationFrame(tick);
    })();
  }

  /* ================================================================
     GSAP + ScrollTrigger ??? scroll choreography
     ================================================================ */
  const tickerBand = document.getElementById("tickerBand");
  if (hasGsap && !reduce) {
    gsap.registerPlugin(ScrollTrigger);

    /* Hero entrance: masked lines rise, then copy */
    gsap.from(".hero-title .title-line > span", {
      yPercent: 112, duration: 1.05, ease: "power4.out", stagger: 0.09, delay: 0.15
    });
    gsap.from([".hero-badge", ".hero-sub", ".hero-cta", ".hero-stats"], {
      y: 26, opacity: 0, duration: 0.75, ease: "power3.out",
      stagger: 0.09, delay: 0.42, clearProps: "transform"
    });

    /* Orb stage + float chips parallax out on scroll */
    gsap.to(".hero-orb-stage", {
      yPercent: -9, opacity: 0.25, ease: "none",
      scrollTrigger: { trigger: ".hero-split", start: "top top", end: "bottom top", scrub: true }
    });
    document.querySelectorAll(".float-chip").forEach((chip) => {
      const depth = parseFloat(chip.dataset.depth || "0.5");
      gsap.to(chip, {
        y: () => -140 * depth, ease: "none",
        scrollTrigger: { trigger: ".hero-split", start: "top top", end: "bottom top", scrub: true }
      });
    });

    /* Section reveals */
    [".band-head", ".split-band .band-side", "#features .feature-card", "#how .section-title",
     "#how .journey-step", "#work .section-title", "#work .media-frame",
     ".role-band .section-title", ".role-card", "#faq .section-title", "#faq .faq",
     ".cta-band"].forEach((sel) => {
      document.querySelectorAll(sel).forEach((el) => {
        gsap.from(el, {
          y: 34, opacity: 0, duration: 0.8, ease: "power3.out",
          scrollTrigger: { trigger: el, start: "top 86%", once: true }
        });
      });
    });

    /* Journey progress rail fills as the stack scrolls */
    const rail = document.querySelector(".journey-rail i");
    if (rail) {
      gsap.fromTo(rail, { scaleY: 0 }, {
        scaleY: 1, ease: "none",
        scrollTrigger: { trigger: "#journeyStack", start: "top 72%", end: "bottom 60%", scrub: 0.4 }
      });
    }

    /* Media images drift inside their frames (parallax) */
    document.querySelectorAll(".media-frame img, .role-media img").forEach((img) => {
      const host = img.closest("figure") || img.closest(".role-card");
      if (!host) return;
      gsap.fromTo(img, { yPercent: -5 }, {
        yPercent: 5, ease: "none",
        scrollTrigger: { trigger: host, start: "top bottom", end: "bottom top", scrub: true }
      });
    });

    /* Kinetic ticker: seamless loop, speeds up with scroll velocity */
    if (tickerBand) {
      const ticker = document.getElementById("ticker");
      if (ticker) {
        ticker.innerHTML += ticker.innerHTML; /* duplicate chunks for seamless wrap */
        tickerBand.classList.add("on");
        const drift = gsap.to(ticker, { xPercent: -50, ease: "none", duration: 30, repeat: -1 });
        ScrollTrigger.create({
          onUpdate: (self) => {
            const v = Math.abs(self.getVelocity());
            if (v > 250) {
              drift.timeScale(Math.min(4.5, 1 + v / 800));
              gsap.to(drift, { timeScale: 1, duration: 1.6, overwrite: "auto", delay: 0.15 });
            }
          }
        });
      }
    }
  } else if (tickerBand) {
    /* No GSAP (or reduced motion): show ticker statically */
    tickerBand.classList.add("on");
  }
})();
