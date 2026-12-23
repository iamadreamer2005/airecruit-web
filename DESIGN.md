# AIRecruit ??? Design System

Single source of truth for the interface. Any design pass must inherit this system, not invent a new one. Derived from emil-design-eng, taste, and impeccable.

## Positioning

- **Product:** AI-assisted hiring ??? job matching + a gated 3-round interview + transparent scoring.
- **Audience:** candidates and recruiters; professional, calm, trustworthy.
- **Register:** dark-first product. Brand surfaces (landing page) and product surfaces (dashboards, interview, report) share the same tokens; the landing may be slightly more expressive, never louder.
- **Theme:** warm graphite dark theme with a single violet accent. Light theme was retired; all colors flow from the tokens in `static/css/app.css`.
- **Landing 2.0:** the landing page is the expressive brand surface ??? a Three.js WebGL hero (wireframe orb + particle shell, mouse/scroll reactive), GSAP ScrollTrigger choreography (masked line reveals, sticky-stack journey with progress rail, parallax media, velocity-reactive ticker), duotone picsum imagery, and spotlight-hover feature cards. All of it lives in `static/js/landing.js` and is landing-only; product pages stay motion-light. Everything degrades to static content when CDNs fail, JS is off, or `prefers-reduced-motion` is set.
- **Voice:** concrete verbs, no filler ("elevate", "seamless", "unleash"). One accent color, used consistently.

## Palette

| Token | Value | Usage |
| --- | --- | --- |
| `--bg` | `#17171b` | page background |
| `--surface` | `#212127` | cards, nav, forms |
| `--surface-2` | `#2a2a31` | subtle fills, hover |
| `--line` | `#35353d` | borders |
| `--line-strong` | `#454550` | strong borders |
| `--text` | `#f4f4f6` | headings |
| `--text-2` | `#c3c3cc` | body |
| `--muted` | `#9494a1` | secondary |
| `--muted-2` | `#6e6e7a` | captions |
| `--accent` | `#8b5cf6` (violet-500) | **the only accent** |
| `--accent-strong` | `#7c3aed` (violet-600) | hover/pressed |
| `--accent-soft` | `rgba(139,92,246,.14)` | tinted fills |
| `--accent-line` | `rgba(167,139,250,.38)` | tinted borders |
| `--green / --amber / --red` | `#4ade80 / #fbbf24 / #f87171` | semantic only (soft/line variants are low-alpha tints) |

`:root` sets `color-scheme:dark` so form controls, scrollbars and the file picker render natively dark. Never hardcode neutrals in component rules ??? use the tokens.

Bans: no pure black pages, no neon glows, no gradient text, no glassmorphism defaults, no second accent color.

## Typography

- Display + body: **Geist** (fallback Outfit, system-ui). Headings `tracking-tight`, weights 600-700.
- Numeric data: **Geist Mono** (`--font-mono`) ??? scores, match percentages, stats.
- Scale: display clamp(2.2rem, 4.5vw, 3.4rem) / h2 ~1.6rem / body 0.95rem / caption 0.78rem.
- Measure: body copy max ~65ch. No serif anywhere in product UI.

## Shape & Elevation

- Radius: cards 20px (`--radius`), buttons/inputs 12px, chips pill, rings/avatars full.
- Shadows: diffused black, never glowing ??? `0 24px 48px -24px rgba(0,0,0,.55)`; hover lifts 1px-2px with a slightly deeper diffusion. On dark, elevation reads through surface lightness + borders more than shadow.
- Cards only where elevation communicates grouping; otherwise use `divide-y` / borders / negative space.

## Components

- **Buttons:** solid accent primary (hover `accent-strong`, `:active` `scale(.97)`); ghost = surface + 1px border. Press feedback 100-160ms.
- **Forms:** label above input, 1px `--line` border, focus ring `0 0 0 4px rgba(139,92,246,.18)` + accent border.
- **Chips:** `--surface-2` default; `.violet`/`.cyan` map to violet tints; green/amber/red reserved for semantics.
- **Tables:** no tinted rows; `--line` row borders, uppercase caption headers, `--surface-2` row hover.
- **Status:** success green / warn amber / danger red, each with soft bg + tinted border.

## Motion

- Easings: `--ease-out: cubic-bezier(.23,1,.32,1)`; `--ease-in-out: cubic-bezier(.77,0,.175,1)`. Never `ease-in`, never `transition: all`.
- Durations: interface motion < 300ms; press feedback 120-160ms; enters 220-320ms; stagger 30-80ms.
- Only animate `transform` + `opacity`. Entrances start from `scale(.97)`/translateY(14px) + opacity, never `scale(0)`.
- Decorative hovers gated to `@media (hover:hover) and (pointer:fine)`; `prefers-reduced-motion` respected.
- No custom mouse cursors; WebGL/scroll choreography lives on the landing page only (`static/js/landing.js`), never on product pages.
- Landing motion rules: entrance/scroll animations use the shared easings; scrub effects (journey rail, media parallax, hero exit) use `ease:none` tied to ScrollTrigger; reveals fire `once`; ticker drifts linearly and only speeds up briefly with scroll velocity. GSAP `from()` targets must never permanently hide content ??? always verify the page is fully readable with JS disabled.

## Anti-patterns to refuse

Centered hero + 3 equal feature cards ?? glassmorphism everywhere ?? gradient headlines ?? side-stripe card borders ?? neon box-shadows ?? pure-black pages with no surface hierarchy ?? reverting to the old light theme or blue accent piecemeal ?? emoji in UI copy (use inline SVGs).